"""Critério de aceite da Fase 6, exercitado pelas telas, do upload ao zip:

    "dossiês de exemplo de P3 e P4 aprovados pelo analista responsável."

Dois casos de exemplo — revisão 6x1 (P3) e revisão tributária (P4) — percorrem o caminho
inteiro: documentos, base curada cadastrada por uma pessoa e conferida por outra, cálculo do
motor, redação e auditoria com a IA simulada, aprovação do analista (nome, registro
profissional, data e hora) e pacote com os quatro arquivos.

O QUE ESTE TESTE NÃO PROVA: a jornada, os prazos, as alíquotas e as normas cadastrados aqui são
FICTÍCIOS (fonte "exemplo.invalid"); servem para exercitar o fluxo, não descrevem a EC nº
141/2026 nem a LC nº 214/2025. A conferência da base curada na fonte oficial e a aprovação de
dossiês reais pelo analista responsável são atos de pessoas da LICITME, não de um teste."""

from __future__ import annotations

import hashlib
import io
import re
import zipfile
from datetime import date
from decimal import Decimal

import pytest
from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader
from sqlalchemy import select

from app.db.models import (
    AliquotaTributaria,
    Aprovacao,
    Auditoria,
    Calculo,
    Caso,
    Documento,
    Entrega,
    Evento,
    FaixaJornada,
    Norma,
    ParametroLegal,
    Texto,
)
from app.dominio.enums import DecisaoAprovacao, Produto, ResultadoAuditoria, StatusCaso, StatusDocumento, TipoAuditoria
from app.entregaveis import pacote
from app.motor import VERSAO_MOTOR
from app.servicos import calculo as servico_calculo
from app.servicos.casos import abrir_caso
from tests.conftest import FIXTURES, SENHA
from tests.producao import apoio

S = StatusCaso
D = Decimal
CPF = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}")
FONTE = "https://exemplo.invalid/fonte-ficticia — consultada em 11/12/2026"
NORMAS = apoio.NORMAS_DE_TESTE + apoio.NORMAS_DA_FASE6
VALIDACOES = (  # o que a IA simulada deixa pendente nos dois documentos, e o que o analista decide
    ("contrato.pdf", "data_orcamento_estimado", "10/11/2025", "salvar"),
    ("contrato.pdf", "matriz_riscos", "", "nao_consta"),
    ("contrato.pdf", "clausula_prorrogacao", "Cláusula Terceira, parágrafo único", "salvar"),
    ("planilha_proposta.pdf", "postos[0].rubricas[5].percentual", "-6,00", "salvar"),
)
ARQUIVOS = ["01_Dossie_Protocolo.pdf", "02_Planilha_Custos.xlsx", "03_Requerimento.docx", "04_Resumo_Diretoria.pdf", "LEIA-ME.txt"]


def _abrir(db, cliente, novo_orgao, usuarios, produto: Produto) -> Caso:
    analista = usuarios["analista"]
    contrato = apoio.criar_contrato(db, cliente, novo_orgao)
    return abrir_caso(db, cliente=cliente, contrato=contrato, produto=produto, analista=analista, usuario=analista, hoje=apoio.HOJE)


def _ate_o_calculo(n, db, caso) -> None:
    """Termo de confidencialidade, upload, validação do que ficou pendente e conclusão."""
    n.post(f"/casos/{caso.id}/termo", {"referencia": "Termo assinado por João Lima em 01/12/2026, pasta 12", "assinado_em": apoio.HOJE.isoformat()})
    arquivos = [("arquivos", (nome, (FIXTURES / nome).read_bytes(), "application/pdf")) for nome in apoio.DOCUMENTOS_SEM_CCT]
    assert n.post(f"/casos/{caso.id}/documentos", {"tipo": ""}, files=arquivos).status_code == 303
    docs = {d.nome_arquivo: d for d in db.scalars(select(Documento))}
    assert set(docs) == set(apoio.DOCUMENTOS_SEM_CCT)
    for arquivo, caminho, valor, acao in VALIDACOES:
        campo = next(c for c in docs[arquivo].campos if c.campo == caminho)
        assert n.post(f"/campos/{campo.id}", {"valor": valor, "acao": acao}, headers={"HX-Request": "true"}).status_code == 200
    assert n.post(f"/casos/{caso.id}/concluir-validacao").status_code == 303
    db.expire_all()
    assert caso.status is S.CALCULANDO and all(d.status is StatusDocumento.VALIDADO for d in caso.documentos)


def _cadastrar_normas(n, admin, db) -> None:
    """Uma pessoa cadastra; outra declara que conferiu na fonte."""
    for codigo, dispositivo in NORMAS:
        dados = {
            "codigo": codigo, "dispositivo": dispositivo, "texto_resumo": "Resumo fictício para teste.",
            "url_oficial": "https://exemplo.invalid/norma", "vigente_desde": "2021-04-01", "vigente_ate": "",
        }  # fmt: skip
        assert n.post("/normas/nova", dados).status_code == 303
    for norma in db.scalars(select(Norma)):
        assert admin.post(f"/normas/{norma.id}/conferir").status_code == 303


def _redigir_auditar_e_aprovar(n, db, caso, usuarios, *, chance: str) -> dict[str, bytes]:
    """Do cálculo concluído ao pacote baixado. Devolve os arquivos do zip."""
    analista = usuarios["analista"]
    assert n.post(f"/casos/{caso.id}/calculo/concluir").headers["location"] == f"/casos/{caso.id}/dossie"
    db.expire_all()
    assert caso.status is S.REDIGINDO and caso.tarefa is None and caso.tarefa_erro is None

    # redação automática: três textos, só com marcadores — nenhum algarismo escrito pela IA
    textos = db.scalars(select(Texto).order_by(Texto.id)).all()
    assert [t.tipo.value for t in textos] == ["nota_tecnica", "requerimento", "resumo"]
    assert all("{{acrescimo_mensal}}" in t.conteudo_md and not re.search(r"\d", re.sub(r"\{\{.*?\}\}", "", t.conteudo_md)) for t in textos)

    # auditoria determinística (código) e de IA; sem bloqueante, chega à revisão humana
    assert n.post(f"/casos/{caso.id}/auditoria").status_code == 303
    db.expire_all()
    assert caso.status is S.REVISAO_HUMANA, caso.tarefa_erro
    auditorias = {a.tipo: a for a in db.scalars(select(Auditoria))}
    assert auditorias[TipoAuditoria.DETERMINISTICA].resultado is ResultadoAuditoria.APROVADO
    assert auditorias[TipoAuditoria.DETERMINISTICA].achados_json == []
    assert auditorias[TipoAuditoria.IA].resultado is ResultadoAuditoria.APROVADO

    # antes da aprovação só existe minuta, com a marca; ninguém fora do perfil aprova
    minuta = n.get(f"/casos/{caso.id}/minuta/{pacote.NOME_DOSSIE}")
    assert minuta.status_code == 200 and all("MINUTA" in p for p in _texto_do_pdf(minuta.content))
    assert db.scalars(select(Entrega)).all() == []
    # senha errada não aprova: a aprovação é um ato pessoal do analista
    n.post(f"/casos/{caso.id}/aprovar", {"senha": "senha-errada", "chance": chance})
    db.expire_all()
    assert caso.status is S.REVISAO_HUMANA and db.scalars(select(Aprovacao)).all() == []

    # O CRITÉRIO: o analista responsável aprova, com nome, registro profissional, data e hora
    resposta = n.post(f"/casos/{caso.id}/aprovar", {"senha": SENHA, "chance": chance, "observacao": "Exemplo conferido com a planilha da proposta."})
    assert resposta.headers["location"] == f"/casos/{caso.id}/dossie#entrega"
    db.expire_all()
    assert caso.status is S.ENTREGUE
    aprovacao = db.scalar(select(Aprovacao))
    assert aprovacao.decisao is DecisaoAprovacao.APROVADO and aprovacao.analista_id == analista.id == caso.analista_id
    assert aprovacao.registro_profissional == "CRC-AP 001234/O" and aprovacao.data_hora is not None

    entrega = db.scalar(select(Entrega))
    baixado = n.get(f"/entregas/{entrega.id}/pacote.zip")
    assert baixado.status_code == 200
    with zipfile.ZipFile(io.BytesIO(baixado.content)) as z:
        assert z.testzip() is None and z.namelist() == ARQUIVOS
        arquivos = {nome: z.read(nome) for nome in z.namelist()}
    for item in entrega.arquivos_json:  # o inventário gravado confere com o que foi baixado
        assert hashlib.sha256(arquivos[item["nome"]]).hexdigest() == item["sha256"]
    assert not entrega.pacote_cifrado.startswith(b"PK")  # em repouso, cifrado
    return arquivos


def _texto_do_pdf(conteudo: bytes) -> list[str]:
    return [" ".join((p.extract_text() or "").split()) for p in PdfReader(io.BytesIO(conteudo)).pages]


def _conferir_o_pdf_final(arquivos, *trechos: str) -> str:
    paginas = _texto_do_pdf(arquivos["01_Dossie_Protocolo.pdf"])
    total = len(paginas)
    assert all(f"Página {i} de {total}" in p and "MINUTA" not in p for i, p in enumerate(paginas, start=1))
    tudo = " ".join(paginas)
    for trecho in (*trechos, "Analista Teste", "CRC-AP 001234/O", "Anexo I —", "Anexo II —", "Memória de cálculo", "planilha_proposta.pdf, p. 1", "27/02/2027"):
        assert trecho in tudo, trecho
    assert "{{" not in tudo and not CPF.search(tudo) and "Anexo III" not in tudo
    return tudo


def _conferir_o_log(db, analista, *, cadastros: dict[str, int]) -> None:
    eventos = db.scalars(select(Evento).order_by(Evento.id)).all()
    acoes = [e.acao for e in eventos]
    ordem = ["CALCULO_REALIZADO", "REDACAO_INICIADA", "TEXTO_REDIGIDO", "AUDITORIA_INICIADA", "AUDITORIA_DETERMINISTICA",
             "AUDITORIA_IA", "MINUTA_BAIXADA", "DOSSIE_APROVADO", "ENTREGA_GERADA", "ENTREGA_BAIXADA"]  # fmt: skip
    posicoes = [acoes.index(a) for a in ordem]
    assert posicoes == sorted(posicoes)
    for acao, quantidade in cadastros.items():
        assert acoes.count(acao) == quantidade, acao
    for acao in ("CALCULO_REALIZADO", "DOSSIE_APROVADO", "ENTREGA_BAIXADA"):
        assert next(e for e in eventos if e.acao == acao).usuario_id == analista.id
    assert not CPF.search(" ".join(str(e.detalhes_json) for e in eventos))


# ================================================================== P3 — Dossiê de Revisão 6x1


def test_aceite_fase6_dossie_de_revisao_6x1_do_upload_ao_zip(navegador, db, cliente, novo_orgao, usuarios):
    analista, admin_usuario = usuarios["analista"], usuarios["admin"]
    caso = _abrir(db, cliente, novo_orgao, usuarios, Produto.P3)
    n, admin = navegador("analista"), navegador("admin")

    # 1. documentos: contrato e planilha da proposta; a CCT não é exigida neste produto
    _ate_o_calculo(n, db, caso)

    # 2. sem jornada conferida na base curada, o cálculo nem é montado
    tela = n.get(f"/casos/{caso.id}/calculo").text
    assert "O cálculo ainda não pode ser montado." in tela and "Não há faixa de jornada conferida na base curada" in tela

    # 3. base curada: o analista cadastra jornada e parâmetros com a fonte...
    for desde, jornada, dias in apoio.FAIXAS_DE_TESTE:
        assert n.post("/jornada/faixas", {"vigente_desde": desde.isoformat(), "jornada": jornada, "dias": dias, "fonte": FONTE}).status_code == 303
    for chave, valor in (
        ("promulgacao_jornada", apoio.PROMULGACAO_DE_TESTE.isoformat()),
        ("carencia_terceirizados_meses", apoio.CARENCIA_DE_TESTE),
        ("limite_horas_extras_semana", apoio.LIMITE_HE_DE_TESTE),
    ):
        assert n.post(f"/jornada/parametros/{chave}", {"valor": valor, "fonte": FONTE}).status_code == 303
    # ...e, enquanto ninguém conferir, o cálculo continua barrado
    assert "ainda não conferido na base curada" in n.get(f"/casos/{caso.id}/calculo").text
    # ...o admin confere na fonte, um por um
    for faixa in db.scalars(select(FaixaJornada)):
        assert admin.post(f"/jornada/faixas/{faixa.id}/conferir").status_code == 303
    for parametro in db.scalars(select(ParametroLegal)):
        assert admin.post(f"/jornada/parametros/{parametro.id}/conferir").status_code == 303
    db.expire_all()
    conferidos = [*db.scalars(select(FaixaJornada)), *db.scalars(select(ParametroLegal))]
    assert len(conferidos) == 5 and all(x.conferido_em == apoio.HOJE and x.conferido_por_id == admin_usuario.id for x in conferidos)
    _cadastrar_normas(n, admin, db)
    assert all(norma.conferido_em == apoio.HOJE and norma.conferido_por_id == admin_usuario.id for norma in db.scalars(select(Norma)))

    # 4. cálculo: o analista informa como os postos são cobertos; quem faz a conta é o motor
    tela = n.get(f"/casos/{caso.id}/calculo").text
    assert "Jornada na base curada" in tela and FONTE in tela and "Servente de limpeza" in tela
    assert n.post(f"/casos/{caso.id}/calculo", apoio.formulario_6x1(servico_calculo.ler_documentos(caso))).status_code == 303
    calculo = db.scalar(select(Calculo))
    assert (calculo.modulo, calculo.versao_motor) == ("dimensionamento_6x1", VERSAO_MOTOR)
    assert D(calculo.saida_json["resumo"]["acrescimo_mensal"]) == D("8543.00")
    db.expire_all()
    assert caso.valor_pedido_mensal == D("8543.00") and caso.data_limite_protocolo == date(2027, 2, 27)

    # 5 a 8. redação, auditoria, aprovação do analista responsável e pacote
    arquivos = _redigir_auditar_e_aprovar(n, db, caso, usuarios, chance="media")

    # 8a. PDF do protocolo
    tudo = _conferir_o_pdf_final(
        arquivos, "R$ 8.543,00", "R$ 102.516,00", "R$ 51.258,00", "Trabalhadores necessários com a nova jornada 12",
        "Emenda Constitucional nº 141/2026", "Lei nº 14.133/2021, art. 124, II, d", "Lei nº 14.133/2021, art. 131, parágrafo único",
        "Dimensionamento dos postos — antes × depois", "6x1 → 5x2", "exemplo.invalid/fonte-ficticia",
    )  # fmt: skip
    assert "DOSSIÊ DE REVISÃO 6X1" in tudo and "nova jornada máxima de trabalho, com dimensionamento dos postos na data de 01/01/2027" in tudo

    # 8b. planilha: fórmulas vivas sobre as entradas do documento e da base curada
    wb = load_workbook(io.BytesIO(arquivos["02_Planilha_Custos.xlsx"]))
    assert wb.sheetnames == ["Resumo", "Dimensionamento", "Memória de Cálculo"]
    assert str(wb["Resumo"]["B7"].value).startswith("=") and "MAX(F12/$B$6,G12/$B$7)" in wb["Dimensionamento"]["K12"].value
    assert float(wb["Dimensionamento"]["H12"].value) == 4271.50 and "MINUTA" not in wb["Resumo"]["A2"].value

    # 8c. requerimento editável; 8d. resumo de uma página, com prazo e chance
    requerimento = "\n".join(p.text for p in Document(io.BytesIO(arquivos["03_Requerimento.docx"])).paragraphs)
    assert "acréscimo mensal de R$ 8.543,00" in requerimento and "antes da prorrogação" in requerimento and "{{" not in requerimento
    resumo = _texto_do_pdf(arquivos["04_Resumo_Diretoria.pdf"])
    assert len(resumo) == 1 and "R$ 8.543,00" in resumo[0] and "PROTOCOLAR ATÉ 27/02/2027" in resumo[0] and "Média" in resumo[0]
    leia_me = arquivos["LEIA-ME.txt"].decode("utf-8")
    assert "Protocole até 27/02/2027" in leia_me and "Dimensionamento dos postos com fórmulas" in leia_me

    # 9. o log conta a história, com autor, e sem dado pessoal
    _conferir_o_log(
        db, analista,
        cadastros={"NORMA_CADASTRADA": len(NORMAS), "NORMA_CONFERIDA": len(NORMAS), "FAIXA_JORNADA_CONFERIDA": 2, "PARAMETRO_LEGAL_CONFERIDO": 3},
    )  # fmt: skip


# ================================================================== P4 — Dossiê de Revisão Tributária


def test_aceite_fase6_dossie_de_revisao_tributaria_do_upload_ao_zip(navegador, db, cliente, novo_orgao, usuarios):
    analista, admin_usuario = usuarios["analista"], usuarios["admin"]
    caso = _abrir(db, cliente, novo_orgao, usuarios, Produto.P4)
    n, admin = navegador("analista"), navegador("admin")

    # 1. documentos
    _ate_o_calculo(n, db, caso)

    # 2. sem alíquota conferida, não há ano de referência a escolher
    tela = n.get(f"/casos/{caso.id}/calculo").text
    assert "Não há alíquota conferida na base curada" in tela and 'name="ano_referencia"' not in tela

    # 3. base curada: o analista cadastra as alíquotas do ano com a fonte; o admin confere
    for tributo, valor in apoio.ALIQUOTAS_DE_TESTE:
        form = {"tributo": tributo.value, "ano": str(apoio.ANO_TRIBUTARIO), "aliquota": valor, "municipio": "", "fonte": FONTE, "observacao": ""}
        assert n.post("/aliquotas", form).status_code == 303
    assert "5 aguardando conferência" in n.get(f"/casos/{caso.id}/calculo").text
    resposta = n.post(f"/casos/{caso.id}/calculo", apoio.formulario_tributario(servico_calculo.ler_documentos(caso)))
    assert resposta.status_code == 422 and "Há alíquota cadastrada aguardando conferência." in resposta.text
    for aliquota in db.scalars(select(AliquotaTributaria)):
        assert admin.post(f"/aliquotas/{aliquota.id}/conferir").status_code == 303
    db.expire_all()
    aliquotas = db.scalars(select(AliquotaTributaria)).all()
    assert len(aliquotas) == 5 and all(a.conferido_em == apoio.HOJE and a.conferido_por_id == admin_usuario.id for a in aliquotas)
    _cadastrar_normas(n, admin, db)

    # 4. cálculo: o analista escolhe o ano e confirma a natureza das rubricas; a conta é do motor
    tela = n.get(f"/casos/{caso.id}/calculo").text
    assert '<option value="2027"' in tela and "Uniformes e materiais" in tela
    assert n.post(f"/casos/{caso.id}/calculo", apoio.formulario_tributario(servico_calculo.ler_documentos(caso))).status_code == 303
    calculo = db.scalar(select(Calculo))
    assert (calculo.modulo, calculo.versao_motor) == ("tributario", VERSAO_MOTOR)
    assert D(calculo.saida_json["resumo"]["ajuste_mensal"]) == D("2632.40")
    db.expire_all()
    assert caso.valor_pedido_mensal == D("2632.40") and caso.data_limite_protocolo == date(2027, 2, 27)

    # 5 a 8. redação, auditoria, aprovação do analista responsável e pacote
    arquivos = _redigir_auditar_e_aprovar(n, db, caso, usuarios, chance="alta")

    # 8a. PDF do protocolo
    tudo = _conferir_o_pdf_final(
        arquivos, "R$ 2.632,40", "R$ 31.588,80", "R$ 45.347,40", "Carga tributária efetiva da proposta 8,65%", "Carga tributária efetiva em 2027 14,81%",
        "Lei Complementar nº 214/2025, arts. 373 a 377", "Lei nº 14.133/2021, art. 131, parágrafo único", "Carga tributária — antes × depois",
        "Uniformes e materiais", "exemplo.invalid/fonte-ficticia",
    )  # fmt: skip
    assert "DOSSIÊ DE REVISÃO TRIBUTÁRIA" in tudo and "mudança da carga tributária sobre o preço, com as alíquotas de 2027" in tudo

    # 8b. planilha; 8c. requerimento; 8d. resumo
    wb = load_workbook(io.BytesIO(arquivos["02_Planilha_Custos.xlsx"]))
    assert wb.sheetnames == ["Resumo", "Carga tributária", "Memória de Cálculo"]
    assert str(wb["Resumo"]["B7"].value).startswith("=") and float(wb["Carga tributária"]["B5"].value) == 42715.00
    assert sum(str(c.value).startswith("=") for linha in wb["Carga tributária"].iter_rows() for c in linha) > 20
    requerimento = "\n".join(p.text for p in Document(io.BytesIO(arquivos["03_Requerimento.docx"])).paragraphs)
    assert "acréscimo mensal de R$ 2.632,40" in requerimento and "antes da prorrogação" in requerimento and "{{" not in requerimento
    resumo = _texto_do_pdf(arquivos["04_Resumo_Diretoria.pdf"])
    assert len(resumo) == 1 and "R$ 2.632,40" in resumo[0] and "PROTOCOLAR ATÉ 27/02/2027" in resumo[0] and "Alta" in resumo[0]
    assert "Carga tributária antes e depois, com fórmulas." in arquivos["LEIA-ME.txt"].decode("utf-8")

    # 9. log
    _conferir_o_log(
        db, analista, cadastros={"NORMA_CADASTRADA": len(NORMAS), "NORMA_CONFERIDA": len(NORMAS), "ALIQUOTA_CADASTRADA": 5, "ALIQUOTA_CONFERIDA": 5}
    )

    # 10. depois do protocolo, o prazo de decisão do órgão só aparece com o parâmetro conferido na base curada
    entrega = db.scalar(select(Entrega))
    assert n.post(f"/entregas/{entrega.id}/envio", {"canal": "e-mail"}).status_code == 303
    assert n.post(f"/casos/{caso.id}/protocolo", {"data": apoio.HOJE.isoformat(), "numero": "SEI 0001.000123/2026"}).status_code == 303
    db.expire_all()
    assert caso.status is S.PROTOCOLADO
    detalhe = n.get(f"/casos/{caso.id}").text
    assert "O prazo de decisão do órgão para pedidos tributários não está conferido na base curada" in detalhe
    assert n.post("/jornada/parametros/prazo_decisao_tributaria_dias", {"valor": "90", "fonte": FONTE}).status_code == 303
    assert "não está conferido na base curada" in n.get(f"/casos/{caso.id}").text  # cadastrado, ainda não conferido
    prazo = db.scalar(select(ParametroLegal))
    assert admin.post(f"/jornada/parametros/{prazo.id}/conferir").status_code == 303
    detalhe = " ".join(n.get(f"/casos/{caso.id}").text.split())
    assert "O órgão tem até" in detalhe and "11/03/2027" in detalhe and "90 dias contados do protocolo" in detalhe and "exemplo.invalid/fonte-ficticia" in detalhe


@pytest.mark.parametrize("produto", [Produto.P3, Produto.P4])
def test_aceite_fase6_ninguem_alem_do_analista_ou_admin_aprova(navegador, db, request, ate_a_revisao, produto):
    """Regra 3: sem aprovação registrada de quem tem registro profissional, não há entrega."""
    caso = ate_a_revisao(request.getfixturevalue("caso_6x1_calculado" if produto is Produto.P3 else "caso_tributario_calculado"))
    for perfil in ("comercial", "financeiro"):
        assert navegador(perfil).post(f"/casos/{caso.id}/aprovar", {"senha": SENHA, "chance": "alta"}).status_code == 403
    db.expire_all()
    assert caso.status is S.REVISAO_HUMANA and db.scalars(select(Aprovacao)).all() == [] and db.scalars(select(Entrega)).all() == []
