"""Apoio dos testes da produção do dossiê: um caso levado até a etapa de cálculo com os
documentos fictícios de tests/fixtures e a IA simulada. Repactuação (Fase 4) e, na Fase 6,
revisão 6x1 e revisão tributária, com base curada FICTÍCIA cadastrada só para o teste."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.base_curada import parametros as base_curada
from app.db.models import Caso, Norma
from app.dominio.enums import CategoriaContrato, Esfera, ParametroLegal, Produto, StatusCaso, Tributo
from app.ia.cliente import criar_cliente
from app.ingestao import pipeline
from app.servicos import calculo as servico_calculo
from app.servicos import documentos as servico_docs
from app.servicos.casos import abrir_caso
from app.servicos.cofre import Cofre
from tests.conftest import FIXTURES

# Os testes da Fase 4 fixam o "hoje": os documentos fictícios têm datas certas (CCT com
# data-base em 01/01/2027; contrato até 28/02/2027) e os prazos dependem delas.
HOJE = date(2026, 12, 11)
ADITIVO = date(2027, 2, 1)
DOCUMENTOS = ("contrato.pdf", "planilha_proposta.pdf", "cct.pdf")
DOCUMENTOS_SEM_CCT = ("contrato.pdf", "planilha_proposta.pdf")  # o que o 6x1 e o tributário usam


def fixar_hoje(monkeypatch, dia: date = HOJE) -> None:
    from app.config import Config

    monkeypatch.setattr(Config, "hoje", lambda self: dia)


def criar_contrato(db, cliente, novo_orgao):
    from app.db.models import Contrato

    contrato = Contrato(
        cliente_id=cliente.id,
        orgao_id=novo_orgao("Secretaria de Estado da Saúde do Amapá", "SESA").id,
        esfera=Esfera.ESTADUAL,
        numero="012/2026-SESA",
        objeto="Prestação de serviços continuados de limpeza e conservação predial",
        categoria=CategoriaContrato.MAO_OBRA_DEDICADA,
        inicio_vigencia=date(2026, 3, 1),
        fim_vigencia=date(2027, 2, 28),
    )
    db.add(contrato)
    db.commit()
    return contrato


def caso_em_calculo(db, config, cliente, novo_orgao, analista, *, documentos=DOCUMENTOS, hoje: date = HOJE, produto: Produto = Produto.P2) -> Caso:
    """Abre o caso, envia e processa os documentos, valida o que ficou pendente e conclui."""
    caso = abrir_caso(db, cliente=cliente, contrato=criar_contrato(db, cliente, novo_orgao), produto=produto, analista=analista, usuario=analista, hoje=hoje)
    servico_docs.registrar_termo(db, caso, referencia="Termo assinado, pasta 1", assinado_em=hoje, usuario=analista, hoje=hoje)
    cofre = Cofre.da_config(config)
    for nome in documentos:
        doc = servico_docs.receber_documento(
            db, caso, nome=nome, conteudo=(FIXTURES / nome).read_bytes(), tipo=None, usuario=analista,
            cofre=cofre, hoje=hoje, limite_bytes=25 * 1024 * 1024,
        )  # fmt: skip
        pipeline.processar(db, doc.id, cofre=cofre, ia=criar_cliente(config), config=config)
    db.refresh(caso)
    for doc in caso.documentos:
        for campo in [c for c in doc.campos if c.pendente]:
            # confirma o que a IA leu; o que veio vazio fica como "não consta"
            servico_docs.validar_campo(
                db, campo, digitado=servico_docs.valor_para_tela(campo.tipo_dado, campo.valor) or None,
                nao_consta=campo.valor is None, usuario=analista, hoje=hoje,
            )  # fmt: skip
    servico_docs.concluir_validacao(db, caso, analista, hoje)
    assert caso.status is StatusCaso.CALCULANDO
    return caso


def parametros_do_exemplo(leitura) -> dict:
    """O que o analista informa na tela de cálculo para o caso fictício:
    vale-transporte = 220,00 − 6% do salário; piso novo de 1.720,00; vale-alimentação de
    22,00 por dia × 20 dias; aditivo previsto para 01/02/2027; interregno pelo orçamento."""
    p = servico_calculo.parametros_propostos(leitura)
    por_descricao = {r.descricao.split(" (")[0]: r.chave for r in leitura.rubricas}
    cct = {c.rotulo: c.id for c in leitura.opcoes_cct}
    vt = p["itens"][por_descricao["Vale-transporte"]]
    vt.update(forma="fixo_mais_percentual", base=["M1"], parcela_fixa="220.00", piso_zero=True)
    p["itens"][por_descricao["Salário-base"]]["cct_campo"] = cct["Piso · Servente de limpeza — Piso salarial"]
    va = p["itens"][por_descricao["Vale-alimentação"]]
    va.update(cct_campo=cct["Vale-alimentação"], cct_quantidade="20")
    p["data_provavel_aditivo"] = ADITIVO.isoformat()
    p["interregno_fonte"] = "contrato"
    return p


def calcular_exemplo(db, caso, analista, hoje: date = HOJE):
    leitura = servico_calculo.ler_documentos(caso)
    return servico_calculo.calcular(db, caso, parametros_do_exemplo(leitura), analista, hoje)


def formulario_do_exemplo(leitura) -> dict[str, str]:
    """Os mesmos parâmetros, como o navegador os envia pela tela de cálculo."""
    form = {"data_provavel_aditivo": ADITIVO.isoformat(), "interregno_fonte": "contrato"}
    for chave, item in parametros_do_exemplo(leitura)["itens"].items():
        form[f"forma_{chave}"] = item["forma"]
        form[f"base_{chave}"] = "+".join(item["base"])
        if item["parcela_fixa"]:
            form[f"fixa_{chave}"] = "R$ 220,00"
        if item["piso_zero"]:
            form[f"piso_{chave}"] = "on"
        if item["cct_campo"]:
            form[f"cct_{chave}"] = str(item["cct_campo"])
        if item["cct_quantidade"]:
            form[f"qtd_{chave}"] = "20"
    return form


NORMAS_DE_TESTE = (
    ("CF-ART-37-XXI", "Constituição Federal, art. 37, XXI"),
    ("L14133-ART-6-LIX", "Lei nº 14.133/2021, art. 6º, LIX"),
    ("L14133-ART-92-V", "Lei nº 14.133/2021, art. 92, V"),
    ("L14133-ART-131-PU", "Lei nº 14.133/2021, art. 131, parágrafo único"),
    ("L14133-ART-135", "Lei nº 14.133/2021, art. 135"),
    ("IN05-2017", "Instrução Normativa SEGES/MP nº 5/2017"),
)
# Fase 6: o que os textos de demonstração do 6x1 e do tributário citam a mais
NORMAS_DA_FASE6 = (
    ("L14133-ART-124-II-D", "Lei nº 14.133/2021, art. 124, II, d"),
    ("L14133-ART-134", "Lei nº 14.133/2021, art. 134"),
    ("EC-141-2026", "Emenda Constitucional nº 141/2026"),
    ("LC214-2025-ART-373-377", "Lei Complementar nº 214/2025, arts. 373 a 377"),
)


def cadastrar_normas(db, conferidas: bool = True, hoje: date = HOJE, normas=NORMAS_DE_TESTE) -> list[Norma]:
    """Normas FICTÍCIAS de teste: códigos da lista do roteiro, com resumo e conferência de
    mentira. Em produção, quem cadastra e confere é uma pessoa, na fonte oficial."""
    registros = [
        Norma(
            codigo=codigo,
            dispositivo=dispositivo,
            texto_resumo="Resumo fictício para teste.",
            url_oficial="https://exemplo.invalid/norma",
            vigente_desde=date(2021, 4, 1),
            fonte="https://exemplo.invalid/norma",
            conferido_em=hoje if conferidas else None,
        )
        for codigo, dispositivo in normas
    ]
    db.add_all(registros)
    db.commit()
    return registros


class IAFalsa:
    """Cliente de IA de mentira: devolve, na ordem, as respostas dadas (a última se repete) e
    guarda o que foi pedido. Uma resposta que é exceção é levantada."""

    simulado = True

    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.pedidos: list[dict] = []

    def gerar_json(self, **pedido) -> str:
        self.pedidos.append(pedido)
        resposta = self.respostas.pop(0) if len(self.respostas) > 1 else self.respostas[0]
        if isinstance(resposta, Exception):
            raise resposta
        return resposta


# ------------------------------------------------------------------ Fase 6: revisão 6x1 (P3)

REFERENCIA_6X1 = date(2027, 1, 1)
FONTE_FICTICIA = "Fonte fictícia, só para teste"
# Números FICTÍCIOS: servem para exercitar o motor, não descrevem norma alguma.
FAIXAS_DE_TESTE = ((date(2000, 1, 1), "44", "6"), (date(2026, 11, 1), "40", "5"))
PROMULGACAO_DE_TESTE, CARENCIA_DE_TESTE, LIMITE_HE_DE_TESTE = date(2026, 5, 1), "6", "10"


def cadastrar_jornada(db, usuario, *, conferir: bool = True, com_carencia: bool = True, com_limite: bool = True, hoje: date = HOJE) -> None:
    """Faixas de jornada e parâmetros legais FICTÍCIOS na base curada."""
    for desde, jornada, dias in FAIXAS_DE_TESTE:
        faixa = base_curada.salvar_faixa(db, None, vigente_desde=desde, jornada=Decimal(jornada), dias=Decimal(dias), fonte=FONTE_FICTICIA, usuario=usuario)
        if conferir:
            base_curada.conferir_faixa(db, faixa, usuario, hoje)
    parametros = []
    if com_carencia:
        parametros += [(ParametroLegal.PROMULGACAO_JORNADA, None, PROMULGACAO_DE_TESTE), (ParametroLegal.CARENCIA_TERCEIRIZADOS_MESES, Decimal(CARENCIA_DE_TESTE), None)]
    if com_limite:
        parametros.append((ParametroLegal.LIMITE_HORAS_EXTRAS_SEMANA, Decimal(LIMITE_HE_DE_TESTE), None))
    for chave, numero, data in parametros:
        parametro = base_curada.salvar_parametro(db, chave=chave, numero=numero, data=data, fonte=FONTE_FICTICIA, usuario=usuario)
        if conferir:
            base_curada.conferir_parametro(db, parametro, usuario, hoje)


def parametros_6x1(leitura, *, comparar_he: bool = False) -> dict:
    """O que o analista informa para o caso fictício: dez postos de servente em 6x1, um
    trabalhador por posto, cobertura de 44 h em 6 dias; referência em 01/01/2027."""
    p = servico_calculo.parametros_propostos(leitura)
    for grupo in p["grupos"].values():
        grupo.update(escala="6x1", postos="10", trabalhadores="1", horas="44", dias="6")
        if comparar_he:
            grupo["hora_normal"] = "7.50"
    p["fonte_cobertura"] = "Termo de referência fictício, item 5.2"
    p["data_referencia"] = REFERENCIA_6X1.isoformat()
    if comparar_he:
        p.update(comparar_he=True, he_adicional="50", he_semanas="4.345", he_fator="1.8", he_fonte="Convenção coletiva fictícia, cláusula 12")
    return p


def formulario_6x1(leitura, *, comparar_he: bool = False) -> dict[str, str]:
    """Os mesmos parâmetros, como o navegador os envia pela tela de cálculo."""
    p = parametros_6x1(leitura, comparar_he=comparar_he)
    form = {"fonte_cobertura": p["fonte_cobertura"], "data_referencia": p["data_referencia"]}
    for chave, grupo in p["grupos"].items():
        for campo, valor in grupo.items():
            if valor is not None:
                form[f"{campo}_{chave}"] = str(valor).replace(".", ",")
    if comparar_he:
        form.update(comparar_he="on", he_adicional="50", he_semanas="4,345", he_fator="1,8", he_fonte=p["he_fonte"])
    return form


def calcular_6x1(db, caso, analista, hoje: date = HOJE, **opcoes):
    leitura = servico_calculo.ler_documentos(caso)
    return servico_calculo.calcular(db, caso, parametros_6x1(leitura, **opcoes), analista, hoje)


# ------------------------------------------------------------------ Fase 6: revisão tributária (P4)

ANO_TRIBUTARIO = 2027
# Alíquotas FICTÍCIAS, em %: servem para exercitar o motor, não descrevem a lei.
ALIQUOTAS_DE_TESTE = ((Tributo.ISS, "5"), (Tributo.PIS, "0"), (Tributo.COFINS, "0"), (Tributo.CBS, "9"), (Tributo.IBS, "1"))


def cadastrar_aliquotas(db, usuario, *, ano: int = ANO_TRIBUTARIO, aliquotas=ALIQUOTAS_DE_TESTE, conferir: bool = True, hoje: date = HOJE) -> list:
    criadas = []
    for tributo, valor in aliquotas:
        aliquota = base_curada.salvar_aliquota(
            db, None, tributo=tributo, ano=ano, valor=Decimal(valor), municipio="", observacao="", fonte=FONTE_FICTICIA, usuario=usuario
        )
        if conferir:
            base_curada.conferir_aliquota(db, aliquota, usuario, hoje)
        criadas.append(aliquota)
    return criadas


def parametros_tributario(leitura, ano: int = ANO_TRIBUTARIO) -> dict:
    """Ano de referência e a natureza proposta de cada rubrica (módulo 5 = insumo tributado)."""
    p = servico_calculo.parametros_propostos(leitura)
    p["ano_referencia"] = ano
    return p


def formulario_tributario(leitura, ano: int = ANO_TRIBUTARIO) -> dict[str, str]:
    p = parametros_tributario(leitura, ano)
    return {"ano_referencia": str(ano), "municipio": ""} | {f"natureza_{chave}": natureza for chave, natureza in p["naturezas"].items()}


def calcular_tributario(db, caso, analista, hoje: date = HOJE, ano: int = ANO_TRIBUTARIO):
    leitura = servico_calculo.ler_documentos(caso)
    return servico_calculo.calcular(db, caso, parametros_tributario(leitura, ano), analista, hoje)


# ------------------------------------------------------------------ P5 · Reajuste Expresso

APOSTILAMENTO = date(2027, 1, 10)
INICIO_DOS_EFEITOS = date(2026, 11, 10)  # doze meses depois da data do orçamento do contrato fictício
# Números-índice FICTÍCIOS: servem para exercitar o motor, não são a série do IBGE.
INDICES_DE_TESTE = ((date(2025, 10, 1), "7000.00"), (date(2026, 10, 1), "7350.00"))
# O que os textos de demonstração do reajuste citam a mais
NORMAS_DO_REAJUSTE = (
    ("L14133-ART-6-LVIII", "Lei nº 14.133/2021, art. 6º, LVIII"),
    ("L14133-ART-25-P7", "Lei nº 14.133/2021, art. 25, § 7º"),
    ("L14133-ART-136-I", "Lei nº 14.133/2021, art. 136, I"),
    ("L10192-2001-ART-3", "Lei nº 10.192/2001, art. 3º"),
)


def cadastrar_indices(db, usuario, *, nome=None, indices=INDICES_DE_TESTE, conferir: bool = True, hoje: date = HOJE) -> list:
    from app.base_curada import indices as base_indices
    from app.dominio.enums import NomeIndice

    criados = []
    for competencia, numero in indices:
        indice = base_indices.salvar_indice(
            db, None, nome=nome or NomeIndice.IPCA, competencia=competencia, numero=Decimal(numero), fonte=FONTE_FICTICIA, usuario=usuario
        )
        if conferir:
            base_indices.conferir_indice(db, indice, usuario, hoje)
        criados.append(indice)
    return criados


def parametros_reajuste(leitura) -> dict:
    """O que o analista informa para o caso fictício: a tela já propõe o valor do contrato, o
    IPCA, a data do orçamento, os meses do índice e o início dos efeitos; falta a data
    provável do apostilamento."""
    p = servico_calculo.parametros_propostos(leitura)
    p["data_provavel_aditivo"] = APOSTILAMENTO.isoformat()
    return p


def formulario_reajuste(leitura) -> dict[str, str]:
    """Os mesmos parâmetros, como o navegador os envia pela tela de cálculo."""
    p = parametros_reajuste(leitura)
    return {chave: str(valor) for chave, valor in p.items() if valor not in (None, "")}


def calcular_reajuste(db, caso, analista, hoje: date = HOJE):
    leitura = servico_calculo.ler_documentos(caso)
    return servico_calculo.calcular(db, caso, parametros_reajuste(leitura), analista, hoje)
