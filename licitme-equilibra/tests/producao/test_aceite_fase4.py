"""Critério de aceite da Fase 4, exercitado pelas telas, do upload ao zip:

    "caso completo de repactuação gera os 4 arquivos; adulterar um número no texto faz a
     auditoria reprovar."

É também o teste de integração pedido na seção 7 do roteiro: documentos fictícios de
tests/fixtures e a API de IA simulada, devolvendo JSON fixo. As normas cadastradas aqui são
de mentira (endereço exemplo.invalid): servem para exercitar o fluxo, não como base jurídica.
O teste prova o caminho inteiro; ele NÃO mede a qualidade de um modelo de verdade."""

from __future__ import annotations

import hashlib
import io
import re
import zipfile
from decimal import Decimal

import pytest
from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader
from sqlalchemy import select

from app.db.models import Aprovacao, Auditoria, Calculo, Caso, Documento, Entrega, Evento, Norma, Texto
from app.dominio.enums import DecisaoAprovacao, Produto, ResultadoAuditoria, StatusCaso, StatusDocumento, TipoAuditoria
from app.entregaveis import pacote
from app.motor import VERSAO_MOTOR
from app.servicos import calculo as servico_calculo
from app.servicos.casos import abrir_caso
from tests.conftest import FIXTURES, SENHA
from tests.producao import apoio

S = StatusCaso
CPF = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}")
VALIDACOES = (  # o que a IA simulada deixa pendente nos três documentos, e o que o analista decide
    ("contrato.pdf", "data_orcamento_estimado", "10/11/2025", "salvar"),
    ("contrato.pdf", "matriz_riscos", "", "nao_consta"),
    ("contrato.pdf", "clausula_prorrogacao", "Cláusula Terceira, parágrafo único", "salvar"),
    ("planilha_proposta.pdf", "postos[0].rubricas[5].percentual", "-6,00", "salvar"),
    ("cct.pdf", "plano_saude", "95,00", "salvar"),
    ("cct.pdf", "clausula_escala", "Cláusula Vigésima Primeira — escala 12x36 autorizada", "salvar"),
)


@pytest.fixture
def caso(db, cliente, novo_orgao, usuarios) -> Caso:
    analista = usuarios["analista"]
    contrato = apoio.criar_contrato(db, cliente, novo_orgao)
    return abrir_caso(db, cliente=cliente, contrato=contrato, produto=Produto.P2, analista=analista, usuario=analista, hoje=apoio.HOJE)


def _ate_o_calculo(n, db, caso) -> None:
    """Fase 3, pela tela: termo, upload, validação do que ficou pendente e conclusão."""
    n.post(f"/casos/{caso.id}/termo", {"referencia": "Termo assinado por João Lima em 01/12/2026, pasta 12", "assinado_em": apoio.HOJE.isoformat()})
    arquivos = [("arquivos", (nome, (FIXTURES / nome).read_bytes(), "application/pdf")) for nome in apoio.DOCUMENTOS]
    assert n.post(f"/casos/{caso.id}/documentos", {"tipo": ""}, files=arquivos).status_code == 303
    docs = {d.nome_arquivo: d for d in db.scalars(select(Documento))}
    assert set(docs) == set(apoio.DOCUMENTOS)
    for arquivo, caminho, valor, acao in VALIDACOES:
        campo = next(c for c in docs[arquivo].campos if c.campo == caminho)
        assert n.post(f"/campos/{campo.id}", {"valor": valor, "acao": acao}, headers={"HX-Request": "true"}).status_code == 200
    assert n.post(f"/casos/{caso.id}/concluir-validacao").status_code == 303
    db.expire_all()
    assert caso.status is S.CALCULANDO and all(d.status is StatusDocumento.VALIDADO for d in caso.documentos)


def _cadastrar_normas_pela_tela(n, db) -> None:
    """A base começa vazia: uma pessoa cadastra e, depois, declara que conferiu na fonte."""
    for codigo, dispositivo in apoio.NORMAS_DE_TESTE:
        dados = {
            "codigo": codigo, "dispositivo": dispositivo, "texto_resumo": "Resumo fictício para teste.",
            "url_oficial": "https://exemplo.invalid/norma", "vigente_desde": "2021-04-01", "vigente_ate": "",
        }  # fmt: skip
        assert n.post("/normas/nova", dados).status_code == 303
    for norma in db.scalars(select(Norma)):
        assert n.post(f"/normas/{norma.id}/conferir").status_code == 303


def _calcular_e_redigir(n, db, caso) -> None:
    form = apoio.formulario_do_exemplo(servico_calculo.ler_documentos(caso))
    assert n.post(f"/casos/{caso.id}/calculo", form).status_code == 303
    assert n.post(f"/casos/{caso.id}/calculo/concluir").headers["location"] == f"/casos/{caso.id}/dossie"
    db.expire_all()
    assert caso.status is S.REDIGINDO and caso.tarefa is None and caso.tarefa_erro is None


def _texto_do_pdf(conteudo: bytes) -> list[str]:
    return [" ".join((p.extract_text() or "").split()) for p in PdfReader(io.BytesIO(conteudo)).pages]


def test_aceite_fase4_do_upload_ao_zip(navegador, db, caso, config, usuarios):
    analista = usuarios["analista"]
    n = navegador("analista")

    # 1. documentos enviados, lidos pela IA simulada e validados por uma pessoa
    _ate_o_calculo(n, db, caso)

    # 2. base curada: sem norma conferida, nada de redação
    assert db.scalars(select(Norma)).all() == []
    _cadastrar_normas_pela_tela(n, db)
    assert all(norma.conferido_em == apoio.HOJE and norma.conferido_por_id == analista.id for norma in db.scalars(select(Norma)))

    # 3. cálculo: o analista diz como a planilha é calculada; quem faz a conta é o motor
    _calcular_e_redigir(n, db, caso)
    calculo = db.scalar(select(Calculo))
    assert calculo.versao_motor == VERSAO_MOTOR and Decimal(calculo.saida_json["resumo"]["acrescimo_mensal"]) == Decimal("3043.20")
    assert caso.valor_pedido_mensal == Decimal("3043.20") and caso.data_limite_protocolo.isoformat() == "2027-02-27"

    # 4. redação automática ao concluir o cálculo: três textos, só com marcadores
    textos = db.scalars(select(Texto).order_by(Texto.id)).all()
    assert [t.tipo.value for t in textos] == ["nota_tecnica", "requerimento", "resumo"]
    assert all("{{acrescimo_mensal}}" in t.conteudo_md and not re.search(r"\d", re.sub(r"\{\{.*?\}\}", "", t.conteudo_md)) for t in textos)
    tela = n.get(f"/casos/{caso.id}/dossie").text
    assert "R$ 3.043,20" in tela and "Lei nº 14.133/2021, art. 131, parágrafo único" in tela and "27/02/2027" in tela

    # 5. auditoria: determinística (código) e IA; sem bloqueante, o caso chega à revisão humana
    assert n.post(f"/casos/{caso.id}/auditoria").status_code == 303
    db.expire_all()
    assert caso.status is S.REVISAO_HUMANA
    auditorias = {a.tipo: a for a in db.scalars(select(Auditoria))}
    assert auditorias[TipoAuditoria.DETERMINISTICA].resultado is ResultadoAuditoria.APROVADO
    assert auditorias[TipoAuditoria.DETERMINISTICA].achados_json == []
    assert auditorias[TipoAuditoria.IA].resultado is ResultadoAuditoria.APROVADO

    # 6. minuta para conferência, com a marca d'água; ainda não há entrega
    minuta = n.get(f"/casos/{caso.id}/minuta/{pacote.NOME_DOSSIE}")
    assert minuta.status_code == 200 and all("MINUTA" in p for p in _texto_do_pdf(minuta.content))
    assert db.scalars(select(Entrega)).all() == []

    # 7. revisão humana (regra 3): aprovação com nome, registro profissional, data e hora
    resposta = n.post(f"/casos/{caso.id}/aprovar", {"senha": SENHA, "chance": "alta", "observacao": "Conferido com a planilha da proposta."})
    assert resposta.headers["location"] == f"/casos/{caso.id}/dossie#entrega"
    db.expire_all()
    assert caso.status is S.ENTREGUE
    aprovacao = db.scalar(select(Aprovacao))
    assert aprovacao.decisao is DecisaoAprovacao.APROVADO and aprovacao.analista_id == analista.id
    assert aprovacao.registro_profissional == "CRC-AP 001234/O" and aprovacao.data_hora is not None

    # 8. O CRITÉRIO: o pacote tem os 4 arquivos
    entrega = db.scalar(select(Entrega))
    baixado = n.get(f"/entregas/{entrega.id}/pacote.zip")
    assert baixado.status_code == 200
    with zipfile.ZipFile(io.BytesIO(baixado.content)) as z:
        assert z.testzip() is None
        assert z.namelist() == ["01_Dossie_Protocolo.pdf", "02_Planilha_Custos.xlsx", "03_Requerimento.docx", "04_Resumo_Diretoria.pdf", "LEIA-ME.txt"]
        arquivos = {nome: z.read(nome) for nome in z.namelist()}
    for item in entrega.arquivos_json:  # o inventário gravado confere com o que foi baixado
        assert hashlib.sha256(arquivos[item["nome"]]).hexdigest() == item["sha256"]

    # 8a. PDF do protocolo: paginado, sem marca de minuta, com responsável técnico e anexos
    paginas = _texto_do_pdf(arquivos["01_Dossie_Protocolo.pdf"])
    total = len(paginas)
    assert all(f"Página {i} de {total}" in p and "MINUTA" not in p for i, p in enumerate(paginas, start=1))
    tudo = " ".join(paginas)
    for trecho in (
        "R$ 3.043,20", "R$ 36.518,40", "R$ 45.758,20", "Lei nº 14.133/2021, art. 135", "Analista Teste", "CRC-AP 001234/O",
        "Anexo I —", "Anexo II —", "Anexo III —", "Memória de cálculo", "planilha_proposta.pdf, p. 1",
    ):  # fmt: skip
        assert trecho in tudo, trecho
    assert "{{" not in tudo and not CPF.search(tudo)

    # 8b. planilha: fórmulas vivas, e os valores de entrada são os do documento
    wb = load_workbook(io.BytesIO(arquivos["02_Planilha_Custos.xlsx"]))
    assert wb.sheetnames == ["Resumo", "P01 Servente de limpeza", "Comparativo", "Memória de Cálculo"]
    assert str(wb["Resumo"]["B7"].value).startswith("=") and str(wb["Resumo"]["B13"].value).startswith("=ROUND(")
    assert sum(str(c.value).startswith("=") for linha in wb["P01 Servente de limpeza"].iter_rows() for c in linha) > 40

    # 8c. requerimento editável e 8d. resumo de uma página, com prazo e chance
    requerimento = "\n".join(p.text for p in Document(io.BytesIO(arquivos["03_Requerimento.docx"])).paragraphs)
    assert "acréscimo mensal de R$ 3.043,20" in requerimento and "antes da prorrogação" in requerimento and "{{" not in requerimento
    resumo = _texto_do_pdf(arquivos["04_Resumo_Diretoria.pdf"])
    assert len(resumo) == 1 and "R$ 3.043,20" in resumo[0] and "27/02/2027" in resumo[0] and "Alta" in resumo[0]
    assert "Protocole até 27/02/2027" in arquivos["LEIA-ME.txt"].decode("utf-8")

    # 9. em repouso o pacote está cifrado; o log conta a história, com autor, e sem dado pessoal
    assert not entrega.pacote_cifrado.startswith(b"PK")
    eventos = db.scalars(select(Evento).order_by(Evento.id)).all()
    acoes = [e.acao for e in eventos]
    ordem = ["CALCULO_REALIZADO", "REDACAO_INICIADA", "TEXTO_REDIGIDO", "AUDITORIA_INICIADA", "AUDITORIA_DETERMINISTICA",
             "AUDITORIA_IA", "MINUTA_BAIXADA", "DOSSIE_APROVADO", "ENTREGA_GERADA", "ENTREGA_BAIXADA"]  # fmt: skip
    posicoes = [acoes.index(a) for a in ordem]
    assert posicoes == sorted(posicoes)
    assert acoes.count("NORMA_CADASTRADA") == acoes.count("NORMA_CONFERIDA") == 6
    for acao in ("CALCULO_REALIZADO", "DOSSIE_APROVADO", "ENTREGA_BAIXADA"):
        assert next(e for e in eventos if e.acao == acao).usuario_id == analista.id
    assert not CPF.search(" ".join(str(e.detalhes_json) for e in eventos))


def test_aceite_fase4_numero_adulterado_no_texto_reprova_a_auditoria(navegador, db, caso):
    n = navegador("analista")
    _ate_o_calculo(n, db, caso)
    _cadastrar_normas_pela_tela(n, db)
    _calcular_e_redigir(n, db, caso)

    # o analista troca um marcador por um número digitado — e erra o número
    requerimento = db.scalar(select(Texto).where(Texto.tipo == "requerimento"))
    adulterado = requerimento.conteudo_md.replace("que soma {{retroativo}}", "que soma R$ 3.403,20")
    assert adulterado != requerimento.conteudo_md
    assert n.post(f"/casos/{caso.id}/textos/requerimento", {"conteudo": adulterado}).status_code == 303
    # o texto é salvo (é um rascunho) e a tela já avisa
    assert "Número escrito fora de marcador" in n.get(f"/casos/{caso.id}/dossie").text

    # O CRITÉRIO: a auditoria reprova, o caso volta para a redação e não há como aprovar
    assert n.post(f"/casos/{caso.id}/auditoria").status_code == 303
    db.expire_all()
    assert caso.status is S.REDIGINDO
    auditorias = db.scalars(select(Auditoria)).all()
    assert [(a.tipo, a.resultado) for a in auditorias] == [(TipoAuditoria.DETERMINISTICA, ResultadoAuditoria.REPROVADO)]
    achados = [a for a in auditorias[0].achados_json if a["gravidade"] == "bloqueante"]
    assert len(achados) == 1 and "Requerimento (versão 2): Número escrito fora de marcador" in achados[0]["titulo"]
    assert "3.403,20" in achados[0]["titulo"]
    tela = n.get(f"/casos/{caso.id}/dossie").text
    assert "Reprovado" in tela and "3.403,20" in tela and f'action="/casos/{caso.id}/aprovar"' not in tela
    n.post(f"/casos/{caso.id}/aprovar", {"senha": SENHA, "chance": "alta"})
    db.expire_all()
    assert caso.status is S.REDIGINDO and db.scalars(select(Aprovacao)).all() == [] and db.scalars(select(Entrega)).all() == []
    assert "AUDITORIA_IA" not in db.scalars(select(Evento.acao)).all()  # a IA nem chega a ser chamada

    # mesmo o número CERTO, digitado, reprova: número só entra por marcador
    certo = requerimento.conteudo_md.replace("que soma {{retroativo}}", "que soma R$ 3.043,20")
    n.post(f"/casos/{caso.id}/textos/requerimento", {"conteudo": certo})
    n.post(f"/casos/{caso.id}/auditoria")
    db.expire_all()
    assert caso.status is S.REDIGINDO

    # devolvido o marcador, a auditoria passa e o caso chega à revisão humana
    n.post(f"/casos/{caso.id}/textos/requerimento", {"conteudo": requerimento.conteudo_md})
    n.post(f"/casos/{caso.id}/auditoria")
    db.expire_all()
    assert caso.status is S.REVISAO_HUMANA
