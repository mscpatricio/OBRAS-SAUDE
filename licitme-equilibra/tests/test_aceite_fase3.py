"""Critério de aceite da Fase 3, exercitado pelas telas:

    "com os documentos de exemplo, 90% dos campos extraídos com confiança ≥ 0,85 e os
     demais corrigíveis na tela."

Os documentos são os fictícios de tests/fixtures e a IA é a simulada (respostas fixas, com
imperfeições propositais). O teste prova o caminho inteiro — upload cifrado, leitura,
classificação, extração validada, conferência do trecho, validação lado a lado, mascaramento
da folha e passagem para o cálculo. Ele NÃO mede a qualidade de um modelo de verdade.
"""

from __future__ import annotations

import re
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.db.models import LIMIAR_CONFIANCA, Caso, Documento, Evento
from app.dominio.enums import Produto, StatusCaso, StatusDocumento, TipoDocumento
from app.ingestao import ocr, pipeline
from app.ingestao.texto import trecho_esta_na_pagina
from app.servicos import documentos as servico
from app.servicos.casos import abrir_caso
from app.servicos.cofre import Cofre
from tests.conftest import FIXTURES

S, SD, T = StatusCaso, StatusDocumento, TipoDocumento
CPF = re.compile(r"\d{3}\.?\d{3}\.?\d{3}-\d{2}")
TEXTUAIS = ["contrato.pdf", "planilha_proposta.pdf", "cct.pdf", "folha.pdf"]


@pytest.fixture
def caso(db, cliente, novo_contrato, usuarios, hoje) -> Caso:
    analista = usuarios["analista"]
    return abrir_caso(db, cliente=cliente, contrato=novo_contrato(), produto=Produto.P2, analista=analista, usuario=analista, hoje=hoje)


def _enviar(n, caso, *nomes):
    arquivos = [("arquivos", (nome, (FIXTURES / nome).read_bytes(), "application/pdf")) for nome in nomes]
    resposta = n.post(f"/casos/{caso.id}/documentos", {"tipo": ""}, files=arquivos)
    assert resposta.status_code == 303
    return resposta


def _campo(doc: Documento, caminho: str):
    return next(c for c in doc.campos if c.campo == caminho)


def test_aceite_fase3_dos_documentos_ao_calculo(navegador, db, caso, config, hoje, usuarios):
    n = navegador("analista")

    # 1. termo de confidencialidade e upload dos quatro documentos, de uma vez
    n.post(f"/casos/{caso.id}/termo", {"referencia": "Termo assinado por João Lima em 01/12/2026, pasta 12", "assinado_em": hoje.isoformat()})
    _enviar(n, caso, *TEXTUAIS)
    db.refresh(caso)
    docs = {d.nome_arquivo: d for d in db.scalars(select(Documento))}
    assert set(docs) == set(TEXTUAIS)
    assert caso.status is S.VALIDACAO_CAMPOS  # a fila esvaziou: o caso espera o analista

    # 2. tudo cifrado em repouso; classificação certa; nenhum CPF guardado
    cofre = Cofre.da_config(config)
    esperado = {"contrato.pdf": T.CONTRATO, "planilha_proposta.pdf": T.PLANILHA_PROPOSTA, "cct.pdf": T.CCT, "folha.pdf": T.FOLHA}
    for nome, doc in docs.items():
        assert doc.tipo is esperado[nome] and doc.tipo_confianca >= LIMIAR_CONFIANCA and doc.status is SD.EXTRAIDO
        assert b"%PDF" not in doc.arquivo_cifrado and cofre.decifrar(doc.arquivo_cifrado) == (FIXTURES / nome).read_bytes()
        texto = "\n".join(pipeline.paginas_do_documento(doc, cofre))
        assert not CPF.search(texto) and not CPF.search(str(doc.extraido_json))
    assert "[CPF]" in "\n".join(pipeline.paginas_do_documento(docs["folha.pdf"], cofre))

    # 3. O CRITÉRIO: ≥ 90% dos campos com confiança ≥ 0,85
    campos = [c for d in docs.values() for c in d.campos]
    assert len(campos) == 100
    confiantes = [c for c in campos if c.confianca >= LIMIAR_CONFIANCA]
    assert len(confiantes) == 93  # medida literal do roteiro: 93%
    indicadores = servico.indicadores(list(docs.values()))
    # medida mais exigente, usada pelo sistema: além da confiança, valor presente e trecho localizado
    assert indicadores.aceitos == 92 and indicadores.percentual_aceito == Decimal("92.0")
    assert indicadores.percentual_aceito >= 90
    assert indicadores.pendentes == 8 and indicadores.validados == 0

    # 4. rastreabilidade (regra 4): todo campo aceito aponta documento + página + trecho que existe lá
    for doc in docs.values():
        paginas = pipeline.paginas_do_documento(doc, cofre)
        for c in doc.campos:
            if c.aceito_automaticamente:
                assert c.pagina and c.trecho_origem and trecho_esta_na_pagina(c.trecho_origem, c.pagina, paginas), (doc.nome_arquivo, c.campo)

    # 5. as pendências são exatamente as imperfeições da IA — inclusive a que ela declarou com 95%
    pendentes = {(d.nome_arquivo, c.campo) for d in docs.values() for c in d.campos if c.pendente}
    assert pendentes == {
        ("contrato.pdf", "data_orcamento_estimado"),  # confiança 0,62
        ("contrato.pdf", "matriz_riscos"),  # não consta no contrato
        ("contrato.pdf", "clausula_prorrogacao"),  # confiança 0,80
        ("planilha_proposta.pdf", "postos[0].rubricas[5].percentual"),  # confiança 0,70
        ("cct.pdf", "plano_saude"),  # valor errado, confiança 0,78
        ("cct.pdf", "clausula_escala"),  # confiança 0,95, mas citou a página errada
        ("folha.pdf", "empregados[2].horas_extras"),  # valor errado, confiança 0,70
        ("folha.pdf", "empregados[3].posto"),  # confiança 0,60
    }
    escala = _campo(docs["cct.pdf"], "clausula_escala")
    assert escala.confianca == 0.95 and escala.trecho_conferido is False

    pagina = n.get(f"/casos/{caso.id}").text
    assert "100</span> campos extraídos" in pagina and "92%</span> aceitos automaticamente" in pagina
    assert "8 campo(s) aguardando validação." in pagina and "Concluir validação" not in pagina

    # 6. "os demais corrigíveis na tela": confirmar, corrigir ou declarar ausente, campo a campo
    def validar(arquivo, caminho, valor="", acao="salvar"):
        campo = _campo(docs[arquivo], caminho)
        tela = n.get(f"/documentos/{campo.documento_id}").text
        assert f'id="campo-{campo.id}"' in tela  # o campo está na tela de validação, com o PDF ao lado
        assert f'src="/documentos/{campo.documento_id}/pagina/1.png"' in tela
        resposta = n.post(f"/campos/{campo.id}", {"valor": valor, "acao": acao}, headers={"HX-Request": "true"})
        assert resposta.status_code == 200, resposta.text
        db.refresh(campo)
        return campo

    assert validar("contrato.pdf", "data_orcamento_estimado", "10/11/2025").valor == "2025-11-10"
    assert validar("contrato.pdf", "matriz_riscos", acao="nao_consta").valor is None
    assert not validar("contrato.pdf", "clausula_prorrogacao", "Cláusula Terceira, parágrafo único").corrigido
    assert validar("planilha_proposta.pdf", "postos[0].rubricas[5].percentual", "-6,00").valor == "-6.00"
    plano = validar("cct.pdf", "plano_saude", "95,00")
    assert plano.valor == "95.00" and plano.valor_original == "60.00" and plano.corrigido
    validar("cct.pdf", "clausula_escala", "Cláusula Vigésima Primeira — escala 12x36 autorizada")
    assert validar("folha.pdf", "empregados[2].horas_extras", "130,00").valor == "130.00"
    assert validar("folha.pdf", "empregados[3].posto", "Sede administrativa da SESA").corrigido

    db.expire_all()
    assert all(d.status is SD.VALIDADO for d in docs.values())
    assert servico.indicadores(list(docs.values())) == servico.Indicadores(campos=100, aceitos=92, pendentes=0, validados=8)

    # 7. LGPD: sem mascarar a folha o caso não segue
    pagina = n.get(f"/casos/{caso.id}").text
    assert "1 folha(s) de pagamento com dados pessoais ainda não mascarados." in pagina
    folha = docs["folha.pdf"]
    assert "Concluir vínculo e mascarar dados pessoais" in n.get(f"/documentos/{folha.id}").text
    assert n.post(f"/documentos/{folha.id}/mascarar").status_code == 303
    tela = n.get(f"/documentos/{folha.id}").text
    assert "dados pessoais de 5 empregado(s) mascarados" in tela and "A. B. M. L." in tela
    for nome in ("Monteiro", "Pantoja", "MONTEIRO", "PANTOJA"):
        assert nome not in tela
    assert "disabled" in tela and "Refazer a extração" not in tela  # folha mascarada não é mais editada
    # a imagem da página (que mostra nomes e CPF) deixa de ser exibida
    assert "/pagina/1.png" not in tela and "a imagem da página, que traz nomes e CPF, não é mais exibida" in tela
    assert n.get(f"/documentos/{folha.id}/pagina/1.png").status_code == 404

    # 8. concluir a validação: o caso segue para o cálculo, pelas mãos de uma pessoa identificada
    pagina = n.get(f"/casos/{caso.id}").text
    assert "Concluir validação" in pagina and "Todos os campos estão validados" in pagina
    assert n.post(f"/casos/{caso.id}/concluir-validacao").headers["location"] == f"/casos/{caso.id}"
    db.refresh(caso)
    assert caso.status is S.CALCULANDO
    mudanca = db.scalars(select(Evento).where(Evento.acao == "CASO_STATUS_ALTERADO").order_by(Evento.id.desc())).first()
    assert mudanca.usuario_id == usuarios["analista"].id and mudanca.detalhes_json["para"] == "CALCULANDO"
    pagina = n.get(f"/casos/{caso.id}").text
    assert "Validação concluída. O caso seguiu para o cálculo." in pagina and 'name="arquivos"' not in pagina

    # 9. o log conta a história inteira, e nenhum dado pessoal ficou nele
    acoes = [e.acao for e in db.scalars(select(Evento).order_by(Evento.id))]
    for acao, vezes in {
        "TERMO_CONFIDENCIALIDADE_REGISTRADO": 1, "DOCUMENTO_ENVIADO": 4, "DOCUMENTO_CLASSIFICADO": 4,
        "DOCUMENTO_EXTRAIDO": 4, "CAMPO_VALIDADO": 8, "FOLHA_MASCARADA": 1,
    }.items():  # fmt: skip
        assert acoes.count(acao) == vezes, acao
    assert acoes.count("DOCUMENTO_VISUALIZADO") >= 9
    log = " ".join(str(e.detalhes_json) for e in db.scalars(select(Evento)))
    assert not CPF.search(log) and "Monteiro" not in log and "Pantoja" not in log


@pytest.mark.skipif(not ocr.ocr_disponivel(), reason="Tesseract não instalado")
def test_aceite_fase3_documento_digitalizado_passa_por_ocr_e_pela_confirmacao_do_tipo(navegador, db, caso, config, hoje):
    """Nota fiscal sem camada de texto: OCR de verdade; a classificação incerta (72%) espera o analista."""
    n = navegador("analista")
    n.post(f"/casos/{caso.id}/termo", {"referencia": "Termo assinado por João Lima, pasta 12", "assinado_em": hoje.isoformat()})
    _enviar(n, caso, "nota_fiscal_digitalizada.pdf")
    doc = db.scalars(select(Documento)).one()
    assert doc.ocr is True and doc.paginas == 1
    assert doc.status is SD.AGUARDANDO_TIPO and doc.tipo is T.NOTA_FISCAL and doc.tipo_confianca == 0.72
    tela = n.get(f"/documentos/{doc.id}").text
    assert "Confirme o tipo do documento." in tela and "confiança de 72%" in tela and "com OCR" in tela
    assert "1 documento(s) aguardando a confirmação do tipo." in n.get(f"/casos/{caso.id}").text

    assert n.post(f"/documentos/{doc.id}/tipo", {"tipo": "nota_fiscal"}).status_code == 303
    db.refresh(doc)
    assert doc.status is SD.VALIDADO and doc.tipo_confianca is None
    assert len(doc.campos) == 8 and all(c.aceito_automaticamente for c in doc.campos)  # trechos conferidos no texto do OCR
    assert _campo(doc, "valor_bruto").valor == "42715.00" and _campo(doc, "numero").valor == "000458"
    assert "definido por pessoa" in n.get(f"/documentos/{doc.id}").text
    db.refresh(caso)
    assert servico.pendencias_do_caso(caso) == []
    assert n.post(f"/casos/{caso.id}/concluir-validacao").status_code == 303
    db.refresh(caso)
    assert caso.status is S.CALCULANDO
