"""Marcadores: o único jeito de um número (ou uma norma) entrar num texto do dossiê.

O redator — a IA ou o analista — escreve `{{acrescimo_mensal}}` e `{{norma:L14133-ART-135}}`.
O sistema troca cada marcador pelo valor que o motor calculou ou pelo dispositivo que está na
base curada. Fora dos marcadores, o texto não pode ter algarismo nenhum: é assim que um número
digitado à mão, ou trocado depois, é apanhado pela auditoria (regras inegociáveis 1 e 2).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from app.db.models import Calculo, Caso, Norma
from app.dominio.enums import TipoDocumento
from app.dominio.validadores import formatar_brl, formatar_cnpj
from app.motor.base import arredondar
from app.motor.dimensionamento_6x1 import Cenario, MotivoDaEscolha, ResultadoDimensionamento, Situacao
from app.motor.reajuste import ResultadoReajuste
from app.motor.repactuacao import Classificacao, ResultadoRepactuacao
from app.motor.tributario import ResultadoTributario

PADRAO = re.compile(r"\{\{\s*([^{}\n]*?)\s*\}\}")
PREFIXO_NORMA = "norma:"
NOME_VALIDO = re.compile(r"[a-z][a-z0-9_]*")
CODIGO_DE_NORMA = re.compile(r"[A-Z0-9]+(-[A-Z0-9]+)*")


@dataclass(frozen=True)
class Marcador:
    nome: str
    valor: str | None  # como vai ao papel; None = sem valor (o texto que o usar é reprovado)
    descricao: str
    origem: str  # linha da memória de cálculo, campo de documento ou cadastro
    do_motor: bool = False

    @property
    def escrito(self) -> str:
        return "{{" + self.nome + "}}"


class ErroDeMarcador(ValueError):
    pass


def _dinheiro(valor: Decimal) -> str:
    return formatar_brl(arredondar(valor))


def _numero(valor: Decimal) -> str:
    """Até duas casas, sem zeros à direita: 1 · 1,5 · 1,33."""
    texto = f"{arredondar(valor):.2f}".rstrip("0").rstrip(".")
    return texto.replace(".", ",")


def _percentual(valor: Decimal) -> str:
    return f"{arredondar(valor):.2f}".replace(".", ",") + "%"


def _indice(valor: Decimal) -> str:
    """Número-índice como está na base curada (sem arredondar), no formato brasileiro."""
    inteiro, _, casas = f"{valor:f}".partition(".")
    return f"{int(inteiro):,}".replace(",", ".") + (f",{casas}" if casas else "")


def _fator(valor: Decimal) -> str:
    """Fator de reajuste com seis casas — só para leitura; a conta usa o fator inteiro."""
    return f"{valor.quantize(Decimal('0.000001'), rounding=ROUND_HALF_UP):f}".replace(".", ",")


def _data(valor: date | None) -> str | None:
    return f"{valor:%d/%m/%Y}" if valor else None


def _campo(caso: Caso, calculo: Calculo, tipo: TipoDocumento, caminho: str) -> tuple[str | None, str]:
    """Valor de um campo validado de um documento usado no cálculo, e a descrição da origem."""
    usado = (calculo.entrada_json.get("documentos") or {}).get(tipo.value)
    doc = next((d for d in caso.documentos if usado and d.id == usado["id"]), None)
    if doc is None:
        return None, f"{tipo.rotulo} (não está no caso)"
    campo = next((c for c in doc.campos if c.campo == caminho), None)
    if campo is None or campo.valor is None or campo.pendente:
        return None, f"{doc.nome_arquivo} (campo não consta)"
    pagina = f", p. {campo.pagina}" if campo.pagina else ""
    return campo.valor, f"{doc.nome_arquivo}{pagina}, campo “{campo.rotulo}”"


def _data_iso(texto: str | None) -> str | None:
    try:
        return _data(date.fromisoformat(texto)) if texto else None
    except ValueError:
        return None


# Os quatro números em destaque na tela do dossiê, por módulo de cálculo
DESTAQUES = {
    "repactuacao": (
        ("acrescimo_mensal", "Acréscimo mensal pedido"),
        ("acrescimo_anual", "Acréscimo anual"),
        ("retroativo", "Retroativo"),
        ("valor_mensal_novo", "Novo valor mensal"),
    ),
    "dimensionamento_6x1": (
        ("acrescimo_mensal", "Acréscimo mensal pedido"),
        ("acrescimo_anual", "Acréscimo anual"),
        ("acrescimo_trabalhadores", "Trabalhadores a acrescentar"),
        ("valor_mensal_novo", "Novo valor mensal"),
    ),
    "tributario": (
        ("acrescimo_mensal", "Acréscimo mensal pedido"),
        ("acrescimo_anual", "Acréscimo anual"),
        ("carga_efetiva_depois", "Carga tributária efetiva depois"),
        ("valor_mensal_novo", "Novo valor mensal"),
    ),
    "reajuste": (
        ("acrescimo_mensal", "Acréscimo mensal pedido"),
        ("acrescimo_anual", "Acréscimo anual"),
        ("retroativo", "Retroativo"),
        ("valor_mensal_novo", "Novo valor mensal"),
    ),
}
ROTULOS_CENARIO = {Cenario.CONTRATACAO: "contratação", Cenario.HORAS_EXTRAS: "horas extras"}
ROTULOS_ESCOLHA = {
    MotivoDaEscolha.UNICO_CENARIO: "único cenário calculado",
    MotivoDaEscolha.MENOR_CUSTO: "menor custo entre os cenários que respeitam a nova jornada",
    MotivoDaEscolha.HORAS_EXTRAS_EXIGEM_MAIS_DE_CINCO_DIAS: "as horas extras não resolvem o limite de dias de trabalho por semana",
    MotivoDaEscolha.HORAS_EXTRAS_ACIMA_DO_LIMITE: "as horas extras passariam do limite semanal por trabalhador",
}


class _Montagem:
    """Acumula os marcadores de um caso."""

    def __init__(self) -> None:
        self.m: dict[str, Marcador] = {}

    def motor(self, nome: str, valor: str | None, descricao: str, linha: str) -> None:
        self.m[nome] = Marcador(nome, valor, descricao, f"memória de cálculo: {linha}", do_motor=True)

    def dado(self, nome: str, valor: str | None, descricao: str, origem: str) -> None:
        self.m[nome] = Marcador(nome, valor, descricao, origem)


def _do_cadastro(a: _Montagem, caso: Caso) -> None:
    contrato, cliente = caso.contrato, caso.cliente
    a.dado("cliente_razao_social", cliente.razao_social, "Razão social da contratada", "cadastro do cliente")
    a.dado("cliente_cnpj", formatar_cnpj(cliente.cnpj), "CNPJ da contratada", "cadastro do cliente")
    if contrato is not None:
        a.dado("contrato_numero", contrato.numero, "Número do contrato", "cadastro do contrato")
        a.dado("orgao_nome", contrato.orgao.nome, "Órgão contratante", "cadastro do contrato")
        a.dado("contrato_objeto", contrato.objeto, "Objeto do contrato", "cadastro do contrato")
        a.dado("inicio_vigencia", _data(contrato.inicio_vigencia), "Início da vigência do contrato", "cadastro do contrato")
        a.dado("fim_vigencia", _data(contrato.fim_vigencia), "Fim da vigência do contrato", "cadastro do contrato")
    a.dado("data_limite_protocolo", _data(caso.data_limite_protocolo), "Data-limite para protocolar o pedido", "regra de prazos (vigência e prorrogação)")


def _dos_documentos(a: _Montagem, caso: Caso, calculo: Calculo, campos: tuple[tuple[str, TipoDocumento, str, str, bool], ...]) -> None:
    for nome, tipo, caminho, descricao, e_data in campos:
        valor, origem = _campo(caso, calculo, tipo, caminho)
        a.dado(nome, _data_iso(valor) if e_data else valor, descricao, origem)


def _da_repactuacao(a: _Montagem, caso: Caso, calculo: Calculo, r: ResultadoRepactuacao) -> None:
    motor, dado = a.motor, a.dado
    motor("acrescimo_mensal", _dinheiro(r.acrescimo_mensal), "Acréscimo mensal pedido", "ACRESCIMO_MENSAL")
    motor("acrescimo_anual", _dinheiro(r.acrescimo_anual), "Acréscimo anual pedido", "ACRESCIMO_ANUAL")
    motor("percentual_repactuacao", _percentual(r.percentual), "Percentual sobre o valor mensal vigente", "PERCENTUAL")
    motor("retroativo", _dinheiro(r.retroativo), "Valor retroativo, da data-base da CCT à data provável do aditivo", "RETROATIVO")
    motor("meses_retroativos", _numero(r.meses_retroativos), "Meses retroativos", "RETRO_MESES")
    motor("valor_mensal_atual", _dinheiro(r.planilha_antes.total_mensal), "Valor mensal vigente do contrato", "ANTES:TOTAL_MENSAL")
    motor("valor_mensal_novo", _dinheiro(r.planilha_depois.total_mensal), "Valor mensal repactuado", "DEPOIS:TOTAL_MENSAL")
    motor("valor_anual_atual", _dinheiro(r.planilha_antes.total_anual), "Valor anual vigente do contrato", "ANTES:TOTAL_ANUAL")
    motor("valor_anual_novo", _dinheiro(r.planilha_depois.total_anual), "Valor anual repactuado", "DEPOIS:TOTAL_ANUAL")
    motor("data_base_cct", _data(r.data_base_cct) or "", "Data-base da CCT nova (início dos efeitos)", "RETRO_INICIO")
    motor("data_provavel_aditivo", _data(r.data_provavel_aditivo) or "", "Data provável do aditivo (premissa)", "RETRO_FIM")
    motor("inicio_interregno", _data(next(linha.valor for linha in r.memoria if linha.codigo == "INTERREGNO_INICIO")) or "", "Marco inicial do interregno", "INTERREGNO_INICIO")  # type: ignore[arg-type]
    motor("data_minima_interregno", _data(r.data_minima_interregno) or "", "Data em que o interregno de um ano se completa", "INTERREGNO_DATA_MINIMA")
    motor("quantidade_de_postos", str(len(r.postos)), "Quantidade de tipos de posto na planilha", "postos da planilha")
    motor("quantidade_de_empregados", str(sum(p.quantidade for p in r.postos)), "Total de empregados na planilha", "soma das quantidades dos postos")

    alteracao = 0
    for n, posto in enumerate(r.postos, start=1):
        p = posto.identificador
        dado(f"posto_{n}_funcao", posto.funcao, f"Posto {n}: função", "planilha da proposta")
        motor(f"posto_{n}_quantidade", str(posto.quantidade), f"Posto {n}: quantidade de empregados", f"ANTES:{p}/QTD")
        motor(f"posto_{n}_custo_atual", _dinheiro(posto.custo_por_empregado_antes), f"Posto {n}: custo mensal por empregado vigente", f"ANTES:{p}/UNITARIO")
        motor(f"posto_{n}_custo_novo", _dinheiro(posto.custo_por_empregado_depois), f"Posto {n}: custo mensal por empregado repactuado", f"DEPOIS:{p}/UNITARIO")
        motor(f"posto_{n}_acrescimo_unitario", _dinheiro(posto.acrescimo_por_empregado), f"Posto {n}: acréscimo por empregado", f"{p}/ACRESCIMO_UNITARIO")
        motor(f"posto_{n}_acrescimo_mensal", _dinheiro(posto.acrescimo_mensal), f"Posto {n}: acréscimo mensal do posto", f"{p}/ACRESCIMO_POSTO")
        for item in posto.itens:
            if item.classificacao is not Classificacao.ALTERADO_CCT:
                continue
            alteracao += 1
            nome = f"alteracao_{alteracao}"
            dado(f"{nome}_rubrica", item.descricao, f"Alteração {alteracao}: rubrica alterada pela CCT ({posto.funcao})", "planilha da proposta")
            motor(f"{nome}_valor_anterior", _dinheiro(item.antes), f"Alteração {alteracao}: valor na proposta", f"ANTES:{p}/{item.codigo}")
            motor(f"{nome}_valor_novo", _dinheiro(item.depois), f"Alteração {alteracao}: valor com a CCT nova", f"DEPOIS:{p}/{item.codigo}")

    _do_cadastro(a, caso)
    _dos_documentos(
        a, caso, calculo,
        (
            ("contrato_clausula_repactuacao", TipoDocumento.CONTRATO, "clausula_repactuacao", "Cláusula de repactuação do contrato", False),
            ("cct_registro_mediador", TipoDocumento.CCT, "registro_mediador", "Número de registro da CCT no Mediador (MTE)", False),
            ("cct_sindicato_laboral", TipoDocumento.CCT, "sindicato_laboral", "Sindicato laboral da CCT", False),
            ("cct_sindicato_patronal", TipoDocumento.CCT, "sindicato_patronal", "Sindicato patronal da CCT", False),
            ("cct_inicio_vigencia", TipoDocumento.CCT, "inicio_vigencia", "Início da vigência da CCT", True),
            ("cct_fim_vigencia", TipoDocumento.CCT, "fim_vigencia", "Fim da vigência da CCT", True),
        ),
    )  # fmt: skip


def _do_dimensionamento(a: _Montagem, caso: Caso, calculo: Calculo, r: ResultadoDimensionamento) -> None:
    motor, dado = a.motor, a.dado
    memoria = {linha.codigo: linha.valor for linha in r.memoria}

    def da_memoria(nome: str, codigo: str, descricao: str, formato) -> None:
        if codigo in memoria:
            motor(nome, formato(memoria[codigo]), descricao, codigo)

    motor("acrescimo_mensal", _dinheiro(r.acrescimo_mensal), "Acréscimo mensal pedido", "ACRESCIMO_MENSAL")
    motor("acrescimo_anual", _dinheiro(r.acrescimo_anual), "Acréscimo anual pedido", "ACRESCIMO_ANUAL")
    motor("percentual_acrescimo", _percentual(r.percentual), "Acréscimo em relação ao custo mensal atual dos postos", "PERCENTUAL")
    motor("valor_mensal_atual", _dinheiro(r.custo_mensal_antes), "Custo mensal atual dos postos (valor vigente)", "CUSTO_MENSAL_ANTES")
    motor("valor_mensal_novo", _dinheiro(r.custo_mensal_depois), "Custo mensal dos postos com o redimensionamento", "CUSTO_MENSAL_DEPOIS")
    motor("data_referencia", _data(r.data_referencia) or "", "Data de referência do dimensionamento (premissa)", "DATA_REFERENCIA")
    motor("jornada_maxima_semanal", _numero(r.jornada_maxima_semanal), "Jornada máxima semanal na data de referência, em horas (escreva a unidade)", "JORNADA_MAXIMA")
    motor("dias_trabalho_semana", _numero(r.dias_trabalho_semana), "Máximo de dias de trabalho por semana na data de referência", "DIAS_TRABALHO")
    if r.exigivel_desde is not None:
        motor("exigivel_desde", _data(r.exigivel_desde) or "", "Data em que a nova jornada passa a valer para terceirizados do poder público", "EXIGIVEL_DESDE")
    motor("trabalhadores_atuais", _numero(r.trabalhadores_antes), "Trabalhadores atuais nos postos do contrato", "EFETIVO_ATUAL")
    motor("trabalhadores_necessarios", _numero(r.trabalhadores_depois), "Trabalhadores necessários com a nova jornada", "EFETIVO_NOVO")
    motor("acrescimo_trabalhadores", _numero(r.acrescimo_trabalhadores), "Acréscimo de força de trabalho (pode ser fracionário: é a fração do folguista)", "ACRESCIMO_TRABALHADORES")
    motor("quantidade_de_postos", str(len(r.linhas)), "Quantidade de grupos de postos dimensionados", "grupos do dimensionamento")

    for n, linha in enumerate(r.linhas, start=1):
        p = linha.identificador
        impacto = linha.situacao is Situacao.COM_IMPACTO
        dado(f"posto_{n}_funcao", linha.funcao, f"Posto {n}: função", "planilha da proposta")
        dado(f"posto_{n}_escala_atual", linha.escala_atual.value, f"Posto {n}: escala atual", "premissa do analista")
        dado(f"posto_{n}_escala_nova", linha.escala_nova.value, f"Posto {n}: escala depois da mudança", "regra do dimensionamento")
        dado(f"posto_{n}_situacao", "com impacto" if impacto else "sem impacto", f"Posto {n}: há impacto da nova jornada?", "regra do dimensionamento")
        motor(f"posto_{n}_postos", str(linha.quantidade_postos), f"Posto {n}: quantidade de postos de trabalho", f"{p}/POSTOS")
        motor(f"posto_{n}_trabalhadores_atuais", _numero(linha.trabalhadores_antes), f"Posto {n}: trabalhadores atuais", f"{p}/EFETIVO_ATUAL")
        motor(f"posto_{n}_trabalhadores_necessarios", _numero(linha.trabalhadores_depois), f"Posto {n}: trabalhadores com a nova jornada", f"{p}/EFETIVO_ATUAL + {p}/ACRESCIMO_TRABALHADORES")
        motor(f"posto_{n}_acrescimo_trabalhadores", _numero(linha.acrescimo_trabalhadores), f"Posto {n}: acréscimo de trabalhadores", f"{p}/ACRESCIMO_TRABALHADORES")
        if linha.necessarios_por_posto is not None:
            motor(f"posto_{n}_necessarios_por_posto", _numero(linha.necessarios_por_posto), f"Posto {n}: trabalhadores necessários por posto", f"{p}/NECESSARIOS")
        da_memoria(f"posto_{n}_custo_por_empregado", f"{p}/CUSTO_EMPREGADO", f"Posto {n}: custo mensal por empregado", _dinheiro)
        da_memoria(f"posto_{n}_horas_cobertura", f"{p}/HORAS_COBERTURA", f"Posto {n}: horas de cobertura por semana", _numero)
        da_memoria(f"posto_{n}_dias_cobertura", f"{p}/DIAS_COBERTURA", f"Posto {n}: dias de cobertura por semana", _numero)
        motor(f"posto_{n}_custo_atual", _dinheiro(linha.custo_antes), f"Posto {n}: custo mensal atual", f"{p}/CUSTO_ANTES")
        motor(f"posto_{n}_custo_novo", _dinheiro(linha.custo_depois), f"Posto {n}: custo mensal com o redimensionamento", f"{p}/CUSTO_ANTES + {p}/ACRESCIMO")
        motor(f"posto_{n}_acrescimo_mensal", _dinheiro(linha.acrescimo_mensal), f"Posto {n}: acréscimo mensal", f"{p}/ACRESCIMO" if impacto else "posto sem impacto")
        if linha.cenario_adotado is not None:
            dado(f"posto_{n}_cenario", ROTULOS_CENARIO[linha.cenario_adotado], f"Posto {n}: cenário adotado", "regra do dimensionamento")
            motor(f"posto_{n}_custo_contratacao", _dinheiro(linha.custo_contratacao), f"Posto {n}: custo mensal do cenário de contratação", f"{p}/CUSTO_CONTRATACAO")
        if linha.cenario_horas_extras is not None and linha.motivo_da_escolha is not None:
            motor(f"posto_{n}_custo_horas_extras", _dinheiro(linha.cenario_horas_extras.custo_mensal), f"Posto {n}: custo mensal do cenário de horas extras (comparação)", f"{p}/CUSTO_HORAS_EXTRAS")
            dado(f"posto_{n}_motivo_do_cenario", ROTULOS_ESCOLHA[linha.motivo_da_escolha], f"Posto {n}: por que o cenário foi adotado", "regra do dimensionamento")

    _do_cadastro(a, caso)
    _dos_documentos(a, caso, calculo, (("contrato_matriz_riscos", TipoDocumento.CONTRATO, "matriz_riscos", "Matriz de riscos do contrato (cláusula ou anexo)", False),))


def _do_tributario(a: _Montagem, caso: Caso, calculo: Calculo, r: ResultadoTributario) -> None:
    motor = a.motor
    memoria = {linha.codigo: linha.valor for linha in r.memoria}
    motor("acrescimo_mensal", _dinheiro(r.ajuste_mensal), "Acréscimo mensal pedido (ajuste pela mudança de carga tributária)", "AJUSTE_MENSAL")
    motor("acrescimo_anual", _dinheiro(r.ajuste_anual), "Acréscimo anual pedido", "AJUSTE_ANUAL")
    motor("percentual_acrescimo", _percentual(r.percentual), "Ajuste em relação ao valor mensal do contrato", "PERCENTUAL")
    motor("valor_mensal_atual", _dinheiro(r.base), "Valor mensal vigente do contrato (base do cálculo)", "BASE")
    motor("valor_mensal_novo", _dinheiro(r.base_ajustada), "Valor mensal do contrato com o ajuste", "BASE_AJUSTADA")
    motor("ano_referencia", str(r.ano_referencia), "Ano de referência das alíquotas novas", "alíquotas da base curada")
    motor("aliquota_antes", _percentual(r.aliquota_antes), "Soma das alíquotas de ISS, PIS e Cofins da proposta", "ANTES/ALIQUOTA")
    motor("carga_antes", _dinheiro(r.carga_antes), "Carga tributária mensal antes", "ANTES/CARGA")
    motor("carga_efetiva_antes", _percentual(r.carga_efetiva_antes), "Carga tributária efetiva antes, em relação ao valor mensal", "ANTES/CARGA_EFETIVA")
    motor("aliquota_depois", _percentual(r.aliquota_depois), "Soma das alíquotas do ano de referência", "DEPOIS/ALIQUOTA")
    motor("debito_depois", _dinheiro(r.debito_depois), "Tributos devidos por mês depois, antes dos créditos", "DEPOIS/DEBITO")
    motor("base_de_credito", _dinheiro(r.base_de_credito), "Insumos tributados (base dos créditos; a folha não entra)", "DEPOIS/BASE_DE_CREDITO")
    motor("aliquota_de_credito", _percentual(r.aliquota_de_credito), "Alíquota dos créditos (CBS + IBS do ano de referência)", "DEPOIS/ALIQUOTA_DE_CREDITO")
    motor("credito", _dinheiro(r.credito), "Créditos mensais de CBS e IBS sobre insumos tributados", "DEPOIS/CREDITO")
    motor("carga_depois", _dinheiro(r.carga_depois), "Carga tributária mensal depois (débito menos créditos)", "DEPOIS/CARGA")
    motor("carga_efetiva_depois", _percentual(r.carga_efetiva_depois), "Carga tributária efetiva depois, em relação ao valor mensal", "DEPOIS/CARGA_EFETIVA")
    for codigo, valor in memoria.items():
        lado, _, tributo = codigo.partition("/")
        if lado in ("ANTES", "DEPOIS") and tributo.endswith("%") and isinstance(valor, Decimal):
            nome = tributo[:-1].lower()
            if lado == "ANTES":
                motor(f"aliquota_{nome}_proposta", _percentual(valor), f"Alíquota de {tributo[:-1]} na planilha da proposta", codigo)
            else:
                motor(f"aliquota_{nome}_ano", _percentual(valor), f"Alíquota de {tributo[:-1]} no ano de referência", codigo)
    _do_cadastro(a, caso)
    _dos_documentos(a, caso, calculo, (("contrato_matriz_riscos", TipoDocumento.CONTRATO, "matriz_riscos", "Matriz de riscos do contrato (cláusula ou anexo)", False),))


def _do_reajuste(a: _Montagem, caso: Caso, calculo: Calculo, r: ResultadoReajuste) -> None:
    motor = a.motor
    memoria = {linha.codigo: linha.valor for linha in r.memoria}
    motor("acrescimo_mensal", _dinheiro(r.acrescimo_mensal), "Acréscimo mensal pedido", "ACRESCIMO_MENSAL")
    motor("acrescimo_anual", _dinheiro(r.acrescimo_anual), "Acréscimo anual pedido", "ACRESCIMO_ANUAL")
    motor("percentual_reajuste", _percentual(r.variacao_percentual), "Variação do índice no período (percentual do reajuste)", "VARIACAO")
    motor("fator_reajuste", _fator(r.fator), "Fator de reajuste, com seis casas (índice final dividido pelo inicial)", "FATOR")
    motor("valor_mensal_atual", _dinheiro(r.valor_atual), "Valor mensal vigente do contrato", "VALOR_ATUAL")
    motor("valor_mensal_novo", _dinheiro(r.valor_novo), "Valor mensal reajustado", "VALOR_NOVO")
    motor("valor_anual_atual", _dinheiro(r.valor_atual * 12), "Valor anual vigente do contrato (doze vezes o mensal)", "VALOR_ATUAL × 12")
    motor("valor_anual_novo", _dinheiro(r.valor_novo * 12), "Valor anual reajustado (doze vezes o mensal)", "VALOR_NOVO × 12")
    motor("indice_nome", r.indice.value, "Índice do reajuste", "INDICE_INICIAL")
    motor("indice_competencia_inicial", f"{r.competencia_inicial:%m/%Y}", "Mês do índice inicial", "INDICE_INICIAL")
    motor("indice_competencia_final", f"{r.competencia_final:%m/%Y}", "Mês do índice final", "INDICE_FINAL")
    motor("indice_numero_inicial", _indice(memoria["INDICE_INICIAL"]), "Número-índice inicial (base curada)", "INDICE_INICIAL")  # type: ignore[arg-type]
    motor("indice_numero_final", _indice(memoria["INDICE_FINAL"]), "Número-índice final (base curada)", "INDICE_FINAL")  # type: ignore[arg-type]
    motor("meses_de_variacao", str(r.meses_de_variacao), "Meses entre o índice inicial e o final", "competências dos índices")
    motor("data_base", _data(r.data_base) or "", "Data-base do reajuste", "DATA_BASE")
    motor("data_minima_efeitos", _data(r.data_minima_dos_efeitos) or "", "Data em que se completam doze meses da data-base", "ANUALIDADE_DATA_MINIMA")
    motor("inicio_efeitos", _data(r.inicio_dos_efeitos) or "", "Início dos efeitos financeiros do reajuste", "RETRO_INICIO")
    motor("data_provavel_apostilamento", _data(r.data_provavel_aditivo) or "", "Data provável do apostilamento (premissa)", "RETRO_FIM")
    motor("meses_retroativos", _numero(r.meses_retroativos), "Meses retroativos", "RETRO_MESES")
    motor("retroativo", _dinheiro(r.retroativo), "Valor retroativo, do início dos efeitos à data provável do apostilamento", "RETROATIVO")
    _do_cadastro(a, caso)
    _dos_documentos(
        a, caso, calculo,
        (
            ("contrato_clausula_reajuste", TipoDocumento.CONTRATO, "reajuste_indice", "Índice de reajuste como o contrato o escreve", False),
            ("contrato_data_orcamento", TipoDocumento.CONTRATO, "data_orcamento_estimado", "Data do orçamento estimado, lida do contrato", True),
        ),
    )  # fmt: skip


def marcadores_do_caso(caso: Caso, calculo: Calculo, r) -> dict[str, Marcador]:
    """Todos os marcadores que os textos do caso podem usar. `r` é o resultado refeito pelo
    motor a partir da entrada gravada — nunca um número lido de outro lugar. O conjunto
    depende do produto: repactuação, dimensionamento 6x1, tributário ou reajuste."""
    a = _Montagem()
    if isinstance(r, ResultadoDimensionamento):
        _do_dimensionamento(a, caso, calculo, r)
    elif isinstance(r, ResultadoTributario):
        _do_tributario(a, caso, calculo, r)
    elif isinstance(r, ResultadoReajuste):
        _do_reajuste(a, caso, calculo, r)
    else:
        _da_repactuacao(a, caso, calculo, r)
    return a.m


# ------------------------------------------------------------------ leitura e troca


def usados(texto: str) -> list[str]:
    """Nomes dos marcadores escritos no texto, na ordem; normas vêm como "norma:CODIGO"."""
    return [achado.group(1) for achado in PADRAO.finditer(texto or "")]


def normas_citadas(texto: str) -> list[str]:
    vistos: list[str] = []
    for nome in usados(texto):
        if nome.startswith(PREFIXO_NORMA) and nome[len(PREFIXO_NORMA) :] not in vistos:
            vistos.append(nome[len(PREFIXO_NORMA) :])
    return vistos


def sem_marcadores(texto: str) -> str:
    return PADRAO.sub(" ", texto or "")


def algarismos_soltos(texto: str, limite: int = 3) -> list[str]:
    """Trechos com algarismo fora de marcador (ou chave solta de marcador malformado)."""
    limpo = sem_marcadores(texto)
    trechos = []
    for achado in re.finditer(r"\d[\d.,/%º°ª-]*|\{\{|\}\}", limpo):
        inicio, fim = max(0, achado.start() - 30), min(len(limpo), achado.end() + 30)
        trechos.append(" ".join(limpo[inicio:fim].split()))
        if len(trechos) == limite:
            break
    return trechos


def escapar_markdown(valor: str) -> str:
    """Um valor (razão social, objeto do contrato) não pode virar formatação no texto final."""
    return re.sub(r"([\\`*_\[\]<>#~|])", r"\\\1", valor)


def substituir(
    texto: str, marcadores: dict[str, Marcador], normas: dict[str, Norma], tratar: Callable[[str], str] = str
) -> str:
    """Texto final: cada marcador trocado pelo seu valor. Levanta `ErroDeMarcador` se algum
    não puder ser trocado — texto com marcador solto nunca vai para o papel. `tratar` é
    aplicado a cada valor (os entregáveis passam `escapar_markdown`)."""

    def trocar(achado: re.Match[str]) -> str:
        nome = achado.group(1)
        if nome.startswith(PREFIXO_NORMA):
            norma = normas.get(nome[len(PREFIXO_NORMA) :])
            if norma is None:
                raise ErroDeMarcador(f"Norma fora da lista permitida: {achado.group(0)}.")
            return tratar(norma.dispositivo)
        marcador = marcadores.get(nome)
        if marcador is None:
            raise ErroDeMarcador(f"Marcador desconhecido: {achado.group(0)}.")
        if marcador.valor is None:
            raise ErroDeMarcador(f"Marcador sem valor: {achado.group(0)} ({marcador.descricao}).")
        return tratar(marcador.valor)

    return PADRAO.sub(trocar, texto or "")
