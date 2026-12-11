"""Apoio dos testes da Fase 4: um caso de repactuação levado até a etapa de cálculo com os
documentos fictícios de tests/fixtures e a IA simulada."""

from __future__ import annotations

from datetime import date

from app.db.models import Caso, Norma
from app.dominio.enums import CategoriaContrato, Esfera, Produto, StatusCaso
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


def caso_em_calculo(db, config, cliente, novo_orgao, analista, *, documentos=DOCUMENTOS, hoje: date = HOJE) -> Caso:
    """Abre o caso, envia e processa os documentos, valida o que ficou pendente e conclui."""
    caso = abrir_caso(db, cliente=cliente, contrato=criar_contrato(db, cliente, novo_orgao), produto=Produto.P2, analista=analista, usuario=analista, hoje=hoje)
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


def cadastrar_normas(db, conferidas: bool = True, hoje: date = HOJE) -> list[Norma]:
    """Normas FICTÍCIAS de teste: códigos da lista do roteiro, com resumo e conferência de
    mentira. Em produção, quem cadastra e confere é uma pessoa, na fonte oficial."""
    normas = [
        Norma(
            codigo=codigo,
            dispositivo=dispositivo,
            texto_resumo="Resumo fictício para teste.",
            url_oficial="https://exemplo.invalid/norma",
            vigente_desde=date(2021, 4, 1),
            fonte="https://exemplo.invalid/norma",
            conferido_em=hoje if conferidas else None,
        )
        for codigo, dispositivo in NORMAS_DE_TESTE
    ]
    db.add_all(normas)
    db.commit()
    return normas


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
