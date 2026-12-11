"""Critério de aceite da Fase 5, exercitado pelas telas:

    "para um CNPJ de teste, o radar lista contratos e gera o one-pager; aditivo publicado
     gera a cobrança do êxito com parcelas."

O PNCP responde com as respostas gravadas de tests/fixtures/pncp (DADOS FICTÍCIOS no formato
real da API). As premissas do Raio-X e as normas usadas aqui são de mentira: exercitam o
fluxo, não são base técnica nem jurídica. Os valores conferidos foram calculados à mão e
batem com os testes do motor (tests/motor/test_estimativa_raiox.py e test_honorarios.py)."""

from __future__ import annotations

import io
from datetime import date
from decimal import Decimal

from pypdf import PdfReader
from sqlalchemy import select

from app.db.models import Cliente, Cobranca, Contrato, ContratoPncp, Estimativa, Evento, Orgao, Prospect
from app.dominio.enums import EtapaFunil, StatusCaso, StatusCobranca, TipoCobranca
from app.servicos import calculo as servico_calculo
from app.servicos import financeiro, producao
from tests.conftest import SENHA
from tests.fase5.conftest import CNPJ_ORGAO_A, CNPJ_ORGAO_B, HOJE, PREMISSAS
from tests.producao import apoio

D = Decimal
S = StatusCaso
CNPJ_DE_TESTE = "11.222.333/0001-81"


def _texto_do_pdf(conteudo: bytes) -> list[str]:
    return [" ".join((p.extract_text() or "").split()) for p in PdfReader(io.BytesIO(conteudo)).pages]


def test_aceite_fase5_radar_lista_os_contratos_do_cnpj_e_gera_o_one_pager(navegador, db, usuarios):
    comercial, analista = navegador("comercial"), navegador("analista")

    # 1. dois órgãos entram no radar e são sincronizados (respostas gravadas do PNCP)
    orgaos = [
        Orgao(nome="Secretaria de Estado de Exemplo do Amapá (fictícia)", cnpj=CNPJ_ORGAO_A),
        Orgao(nome="Município de Exemplo do Norte (fictício)", cnpj=CNPJ_ORGAO_B),
    ]
    db.add_all(orgaos)
    db.commit()
    for orgao in orgaos:
        assert comercial.post(f"/radar/orgaos/{orgao.id}/monitorar").status_code == 303
        assert comercial.post(f"/radar/orgaos/{orgao.id}/sincronizar").status_code == 303

    # 2. O CRITÉRIO (a): para o CNPJ de teste, o radar lista os contratos publicados e vigentes,
    #    de órgãos diferentes, cada um com a data-limite do protocolo (véspera do fim da vigência)
    lista = comercial.get(f"/radar?cnpj={CNPJ_DE_TESTE}")
    assert lista.status_code == 200
    for numero, limite in (("004/2026", "27/02/2027"), ("012/2026", "29/06/2027"), ("007/2026", "30/10/2027")):
        assert numero in lista.text and limite in lista.text, numero
    assert "031/2025" not in lista.text  # encerrado em 2025: fora da lista de vigentes
    assert "FORNECEDORA DE EXEMPLO" not in lista.text  # contrato de outro fornecedor

    # 3. o fornecedor vira prospect a partir de um contrato da lista
    publicado = db.scalar(select(ContratoPncp).where(ContratoPncp.numero == "012/2026"))
    assert comercial.post(f"/radar/contratos/{publicado.id}/prospectar").status_code == 303
    prospect = db.scalar(select(Prospect))
    assert prospect.cnpj == "11222333000181" and prospect.etapa is EtapaFunil.PROSPECTADO

    # 4. sem premissa definida por quem responde pela técnica, não há Raio-X
    url = f"/comercial/prospects/{prospect.id}/raio-x?contrato={publicado.id}"
    postos = {
        "valor_mensal": "42.715,00",
        "funcao_1": "Porteiro", "escala_1": "6x1", "postos_1": "4", "trab_1": "1", "dias_1": "6", "horas_1": "44",
        "funcao_2": "Vigilante", "escala_2": "12x36", "postos_2": "2", "trab_2": "4", "dias_2": "7", "horas_2": "168",
    }  # fmt: skip
    assert comercial.post(url, postos).status_code == 422 and db.scalar(select(Estimativa)) is None
    for chave, (minimo, provavel, maximo) in PREMISSAS.items():
        dados = {"minimo": minimo, "provavel": provavel.replace(".", ","), "maximo": maximo, "justificativa": "Premissa fictícia usada apenas nos testes automatizados."}
        assert comercial.post(f"/comercial/premissas/{chave}", dados).status_code == 403  # o comercial não define premissa
        assert analista.post(f"/comercial/premissas/{chave}", dados).status_code == 303

    # 5. O CRITÉRIO (b): o Raio-X do contrato e o one-pager
    assert comercial.post(url, postos).status_code == 303
    estimativa = db.scalar(select(Estimativa))
    pdf = comercial.get(f"/comercial/estimativas/{estimativa.id}/one-pager.pdf")
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    paginas = _texto_do_pdf(pdf.content)
    assert len(paginas) == 1  # one-pager: uma página
    t = paginas[0]
    assert "ESTIMATIVA" in t and "Isto é uma estimativa" in t  # regra 2.8: sempre rotulado como estimativa
    assert "11.222.333/0001-81" in t and "012/2026" in t and "29/06/2027" in t
    # 6x1, CCT e reajuste (cenário provável), o total mensal e o de 12 meses — números do motor
    for valor in ("42.715,00", "1.794,03", "1.993,37", "1.922,18", "5.709,58", "68.514,96"):
        assert valor in t, valor
    assert "Lei" not in t  # regra 2: a base curada está vazia, então nenhuma norma é citada
    assert db.scalar(select(Evento).where(Evento.acao == "RAIO_X_BAIXADO")).usuario_id == usuarios["comercial"].id

    # 6. com a norma cadastrada e conferida, ela passa a ser citada — e só ela
    apoio.cadastrar_normas(db)
    t = _texto_do_pdf(comercial.get(f"/comercial/estimativas/{estimativa.id}/one-pager.pdf").content)[0]
    assert "Lei nº 14.133/2021, art. 135" in t and "art. 131, parágrafo único" in t and "art. 124" not in t

    # 7. funil até o fechamento; o cliente nasce do prospect e o contrato publicado entra na carteira
    for etapa in ("raio_x_enviado", "proposta_enviada", "fechado"):
        assert comercial.post(f"/comercial/prospects/{prospect.id}/etapa", {"etapa": etapa}).status_code == 303
    db.expire_all()
    cliente = db.scalar(select(Cliente))
    assert prospect.etapa is EtapaFunil.FECHADO and prospect.cliente_id == cliente.id and prospect.raio_x_enviado_em == HOJE
    dados = {"numero": "012/2026", "categoria": "mao_obra_dedicada", "esfera": "estadual", "inicio_vigencia": "2026-07-01",
             "fim_vigencia": "2027-06-30", "valor_mensal": "42.715,00"}  # fmt: skip
    assert comercial.post(f"/radar/contratos/{publicado.id}/importar", dados).status_code == 303
    contrato = db.scalar(select(Contrato))
    assert contrato.cliente_id == cliente.id and contrato.id_pncp == publicado.numero_controle
    carteira = comercial.get(f"/clientes/{cliente.id}").text
    assert "012/2026" in carteira and "29/06/2027" in carteira  # prazo em destaque (regra 6)


def test_aceite_fase5_aditivo_publicado_gera_a_cobranca_do_exito_com_parcelas(navegador, db, aplicacao, config, cliente, novo_orgao, usuarios):
    analista, financeiro_ = navegador("analista"), navegador("financeiro")

    # 1. um caso de repactuação de verdade, levado até a revisão humana pelo pipeline da Fase 4
    usuario = usuarios["analista"]
    caso = apoio.caso_em_calculo(db, config, cliente, novo_orgao, usuario)
    apoio.calcular_exemplo(db, caso, usuario)
    apoio.cadastrar_normas(db)
    servico_calculo.concluir_calculo(db, caso, usuario, HOJE)
    producao.iniciar_redacao(db, caso, usuario, HOJE)
    producao.executar_redacao(aplicacao.state.fabrica, config, caso.id, None)
    db.expire_all()
    producao.iniciar_auditoria(db, caso, usuario, HOJE)
    producao.executar_auditoria(aplicacao.state.fabrica, config, caso.id, None)
    db.expire_all()
    assert caso.status is S.REVISAO_HUMANA and caso.valor_pedido_mensal == D("3043.20")
    base = f"/casos/{caso.id}"

    # 2. o financeiro registra o que foi contratado: fixo na entrega, 8% de êxito em 3 parcelas,
    #    5% de comissão ao comercial e 15% do êxito ao advogado parceiro
    honorarios = {"valor_fixo": "2.500,00", "percentual_exito": "8", "parcelas_exito": "3", "comercial_id": str(usuarios["comercial"].id),
                  "comissao_comercial_pct": "5", "advogado_parceiro": "Dra. Parceira de Exemplo", "comissao_advogado_pct": "15"}  # fmt: skip
    assert financeiro_.post(f"{base}/honorarios", honorarios).status_code == 303

    # 3. a aprovação do analista (regra 3) entrega o dossiê — e a entrega gera a cobrança da parte fixa
    assert db.scalars(select(Cobranca)).all() == []
    assert analista.post(f"{base}/aprovar", {"senha": SENHA, "chance": "alta", "observacao": "Conferido com a planilha da proposta."}).status_code == 303
    db.expire_all()
    assert caso.status is S.ENTREGUE
    fixa = db.scalar(select(Cobranca))
    assert fixa.tipo is TipoCobranca.FIXO and fixa.valor == D("2500.00")
    assert financeiro.parcelas_de(fixa)[0].vencimento == date(2026, 12, 21)

    # 4. protocolo dentro do prazo, decisão do órgão e — só então — o aditivo
    assert analista.post(f"{base}/aditivo", {"data_aditivo": HOJE.isoformat(), "valor_concedido_mensal": "3.043,20"}).status_code == 303
    db.expire_all()
    assert caso.status is S.ENTREGUE and db.scalar(select(Cobranca).where(Cobranca.tipo == TipoCobranca.EXITO)) is None  # sem deferimento não há êxito
    assert analista.post(f"{base}/protocolo", {"data": HOJE.isoformat(), "numero": "PROT-2026/000123"}).status_code == 303
    assert analista.post(f"{base}/decisao", {"resultado": "DEFERIDO", "data": HOJE.isoformat(), "valor_concedido_mensal": "3.043,20", "retroativo_concedido": "1.521,60"}).status_code == 303
    db.expire_all()
    assert caso.status is S.DEFERIDO and db.scalar(select(Cobranca).where(Cobranca.tipo == TipoCobranca.EXITO)) is None

    # 5. O CRITÉRIO: aditivo publicado gera a cobrança do êxito, com parcelas
    assert analista.post(f"{base}/aditivo", {"data_aditivo": HOJE.isoformat(), "valor_concedido_mensal": "3.043,20", "retroativo_concedido": "1.521,60"}).status_code == 303
    db.expire_all()
    assert caso.status is S.ADITIVO_PUBLICADO
    exito = db.scalar(select(Cobranca).where(Cobranca.tipo == TipoCobranca.EXITO))
    # 8% × 3.043,20 × 12 = 2.921,47; 8% × 1.521,60 (retroativo) = 121,73; total 3.043,20
    assert exito.valor == D("3043.20") and exito.parcelas == 3 and exito.percentual == D("8") and exito.base_calculo == D("36518.40")
    parcelas = financeiro.parcelas_de(exito)
    # o anual em 3 parcelas (os centavos da divisão na primeira) e o êxito do retroativo junto com a primeira
    assert [(p.numero, p.vencimento, p.valor) for p in parcelas] == [
        (1, date(2026, 12, 21), D("1095.56")),
        (2, date(2027, 1, 21), D("973.82")),
        (3, date(2027, 2, 21), D("973.82")),
    ]
    assert sum(p.valor for p in parcelas) == exito.valor
    tela = analista.get(base).text
    assert "Cobrança do êxito gerada em 3 parcela(s)" in tela and "3.043,20" in tela
    # registrar o aditivo de novo não gera outra cobrança
    analista.post(f"{base}/aditivo", {"data_aditivo": HOJE.isoformat(), "valor_concedido_mensal": "3.043,20", "retroativo_concedido": "1.521,60"})
    assert len(db.scalars(select(Cobranca).where(Cobranca.tipo == TipoCobranca.EXITO)).all()) == 1

    # 6. cada número da cobrança aponta sua origem (regra 4)
    detalhe = financeiro_.get(f"/financeiro/cobrancas/{exito.id}").text
    for trecho in ("EX_ACRESCIMO_MENSAL", "EX_BASE_ANUAL", "EX_HONORARIO_RETROATIVO", "EX_PARCELA_1", "1.095,56", "973,82", "conforme o termo aditivo"):
        assert trecho in detalhe, trecho

    # 7. o financeiro vê as duas cobranças, confirma o envio do êxito e registra o primeiro pagamento
    painel = financeiro_.get("/financeiro").text
    assert "2.500,00" in painel and "3.043,20" in painel
    assert financeiro_.post(f"{base}/exito/confirmar", {"voltar": "financeiro"}).status_code == 303
    assert financeiro_.post(f"/financeiro/cobrancas/{exito.id}/parcelas/1/pagar", {"pago_em": HOJE.isoformat()}).status_code == 303
    db.expire_all()
    assert caso.status is S.EXITO_COBRADO and exito.status is StatusCobranca.PENDENTE and financeiro.valor_pago(exito) == D("1095.56")
    # comissões devidas só sobre o que entrou: comercial 5% × 1.095,56 = 54,78; advogado 15% × 1.095,56 = 164,33
    devidas = {c.beneficiario: c.devida for c in financeiro.comissoes([exito])}
    assert devidas == {"Comercial Teste": D("54.78"), "Dra. Parceira de Exemplo": D("164.33")}

    # 8. indicadores: um pedido deferido, valor concedido e receita por linha
    indicadores = analista.get("/indicadores").text
    assert "Taxa de deferimento" in indicadores and "3.043,20" in indicadores
