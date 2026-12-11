"""M4 — Checagens determinísticas. Python puro: nenhuma depende de IA e nenhuma pode ser
dispensada por uma pessoa. Um achado "bloqueante" reprova o dossiê; "alerta" aparece em
destaque na revisão humana, mas não impede o avanço.

Lista do roteiro (M4) e o que cada uma faz aqui:
- marcador sem valor ou valor diferente do motor → os textos só têm números por marcador; a
  checagem recusa marcador desconhecido ou vazio e qualquer algarismo fora de marcador, e
  refaz o cálculo para conferir que o resultado gravado é o que o motor produz;
- norma fora da base curada ou com vigência incompatível;
- data-limite vencida (bloqueia) ou a menos de 5 dias úteis (alerta vermelho);
- soma dos postos diferente do total, arredondamento divergente em mais de R$ 0,01;
- anexo obrigatório faltando (contrato, CCT, planilha original; a planilha nova é o próprio
  cálculo; a comprovação, na repactuação, é o registro da CCT);
- impedimento ativo.

A parte comum vale para todo produto; as somas e os anexos obrigatórios dependem do módulo de
cálculo (repactuação, dimensionamento 6x1 ou tributário).
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Calculo, Caso, Norma, Texto
from app.dominio.enums import StatusDocumento, TipoDocumento, TipoTexto
from app.motor import VERSAO_MOTOR
from app.motor.base import DOZE, ZERO, ErroDeCalculo, conferir_memoria
from app.motor.dimensionamento_6x1 import ResultadoDimensionamento
from app.motor.reajuste import ResultadoReajuste
from app.motor.tributario import ResultadoTributario
from app.redator import marcadores as mk
from app.redator.redator import ROTULOS, validar_texto
from app.servicos import calculo as servico_calculo
from app.servicos.casos import ErroDeCaso, impedimentos_do_caso

BLOQUEANTE = "bloqueante"
ALERTA = "alerta"
CENTAVO = Decimal("0.01")
DIAS_UTEIS_DE_ALERTA = 5


def _achado(codigo: str, gravidade: str, titulo: str, detalhe: str = "") -> dict[str, str]:
    return {"codigo": codigo, "gravidade": gravidade, "titulo": titulo, "detalhe": detalhe}


def dias_uteis_ate(hoje: date, limite: date) -> int:
    """Dias de segunda a sexta depois de hoje, até a data-limite, inclusive. Não conhece
    feriados: por isso o alerta é dado com folga e não substitui o calendário do órgão."""
    dias, dia = 0, hoje
    while dia < limite:
        dia += timedelta(days=1)
        if dia.weekday() < 5:
            dias += 1
    return dias


def _prazo(caso: Caso, hoje: date) -> list[dict[str, str]]:
    limite = caso.data_limite_protocolo
    if limite is None:
        return [_achado("prazo", BLOQUEANTE, "O caso não tem data-limite de protocolo.", "Confira a vigência no cadastro do contrato.")]
    if limite < hoje:
        return [
            _achado(
                "prazo",
                BLOQUEANTE,
                f"Data-limite de protocolo vencida em {limite:%d/%m/%Y}.",
                "O pedido deve ser protocolado durante a vigência e antes da prorrogação.",
            )
        ]
    uteis = dias_uteis_ate(hoje, limite)
    if uteis < DIAS_UTEIS_DE_ALERTA:
        return [
            _achado(
                "prazo",
                ALERTA,
                f"ALERTA VERMELHO: restam {uteis} dia(s) útil(eis) até a data-limite de protocolo ({limite:%d/%m/%Y}).",
                "A contagem não considera feriados.",
            )
        ]
    return []


def _normas(db: Session, textos: dict[TipoTexto, Texto], hoje: date) -> list[dict[str, str]]:
    achados = []
    base = {n.codigo: n for n in db.scalars(select(Norma))}
    for tipo, texto in textos.items():
        for codigo in mk.normas_citadas(texto.conteudo_md):
            norma = base.get(codigo)
            onde = f"{ROTULOS[tipo]}: {{{{norma:{codigo}}}}}"
            if norma is None:
                achados.append(_achado("norma", BLOQUEANTE, f"Norma fora da base curada — {onde}."))
            elif norma.conferido_em is None:
                achados.append(_achado("norma", BLOQUEANTE, f"Norma ainda não conferida na fonte oficial — {onde}.", norma.dispositivo))
            elif not norma.vigente_em(hoje):
                achados.append(_achado("norma", BLOQUEANTE, f"Norma fora de vigência na data de hoje — {onde}.", norma.dispositivo))
    return achados


def _calculo(caso: Caso, calculo: Calculo | None) -> tuple[list[dict[str, str]], Any]:
    """Devolve (achados, resultado refeito pelo motor ou None)."""
    if calculo is None:
        return [_achado("calculo", BLOQUEANTE, "O caso não tem cálculo.")], None
    achados = []
    if calculo.versao_motor != VERSAO_MOTOR:
        achados.append(
            _achado(
                "calculo",
                BLOQUEANTE,
                f"O cálculo foi feito com o motor {calculo.versao_motor}; o motor atual é o {VERSAO_MOTOR}.",
                "Volte à etapa de cálculo e calcule de novo.",
            )
        )
    try:
        resultado = servico_calculo.refazer(calculo)
        conferir_memoria(resultado.memoria)
    except (ErroDeCaso, ErroDeCalculo) as erro:
        return [*achados, _achado("calculo", BLOQUEANTE, "O cálculo gravado não pôde ser refeito pelo motor.", str(erro))], None

    refeito = servico_calculo.modulo_do_calculo(calculo).saida(resultado, calculo.saida_json.get("conferencia") or [])
    if refeito != calculo.saida_json:
        diferentes = [k for k in refeito if refeito[k] != calculo.saida_json.get(k)]
        achados.append(
            _achado(
                "calculo",
                BLOQUEANTE,
                "O resultado gravado difere do que o motor produz com a mesma entrada.",
                "Partes divergentes: " + ", ".join(diferentes) + ". Calcule de novo.",
            )
        )

    try:
        leitura = servico_calculo.ler_documentos(caso)
    except ErroDeCaso as erro:
        achados.append(_achado("calculo", BLOQUEANTE, "Os documentos do cálculo não estão mais completos.", str(erro)))
        leitura = None
    for falta in servico_calculo.pendencias_do_calculo(calculo, leitura):
        achados.append(_achado("calculo", BLOQUEANTE, falta))

    if isinstance(resultado, ResultadoDimensionamento):
        achados += _somas_do_dimensionamento(caso, resultado)
    elif isinstance(resultado, ResultadoTributario):
        achados += _somas_do_tributario(caso, calculo, resultado)
    elif isinstance(resultado, ResultadoReajuste):
        achados += _somas_do_reajuste(caso, calculo, resultado)
    else:
        achados += _somas_da_repactuacao(caso, calculo, resultado, achados)
    return achados, resultado


def _valor_do_cadastro(caso: Caso, total, nome: str) -> list[dict[str, str]]:
    contrato = caso.contrato
    if contrato is None or contrato.valor_mensal is None or abs(contrato.valor_mensal - total) <= CENTAVO:
        return []
    return [
        _achado(
            "conferencia",
            ALERTA,
            f"O valor mensal no cadastro do contrato ({contrato.valor_mensal}) difere do {nome} ({total}).",
            "Se houve aditivo ou repactuação anterior, a planilha vigente é a do último termo.",
        )
    ]


def _somas_da_repactuacao(caso: Caso, calculo: Calculo, resultado, anteriores: list[dict[str, str]]) -> list[dict[str, str]]:
    """Somas: postos × total, antes e depois; acréscimo mensal e anual."""
    achados: list[dict[str, str]] = []
    for nome, planilha in (("vigente", resultado.planilha_antes), ("repactuada", resultado.planilha_depois)):
        soma = sum((p.custo_mensal for p in planilha.postos), ZERO)
        if abs(soma - planilha.total_mensal) > CENTAVO:
            achados.append(_achado("somas", BLOQUEANTE, f"Planilha {nome}: a soma dos postos ({soma}) difere do total ({planilha.total_mensal})."))
        for posto in planilha.postos:
            if abs(posto.custo_por_empregado * posto.quantidade - posto.custo_mensal) > CENTAVO:
                achados.append(_achado("somas", BLOQUEANTE, f"Planilha {nome}, posto {posto.identificador}: custo por empregado × quantidade difere do custo do posto."))
    soma_acrescimos = sum((p.acrescimo_mensal for p in resultado.postos), ZERO)
    if abs(soma_acrescimos - resultado.acrescimo_mensal) > CENTAVO:
        achados.append(_achado("somas", BLOQUEANTE, "A soma dos acréscimos dos postos difere do acréscimo mensal."))
    if abs(resultado.planilha_depois.total_mensal - resultado.planilha_antes.total_mensal - resultado.acrescimo_mensal) > CENTAVO:
        achados.append(_achado("somas", BLOQUEANTE, "Valor repactuado − valor vigente difere do acréscimo mensal."))
    if abs(resultado.acrescimo_mensal * DOZE - resultado.acrescimo_anual) > CENTAVO:
        achados.append(_achado("somas", BLOQUEANTE, "O acréscimo anual difere de doze vezes o acréscimo mensal."))

    for linha in calculo.saida_json.get("conferencia") or []:
        achados.append(
            _achado(
                "conferencia",
                ALERTA,
                f"Posto {linha['posto']}, {linha['codigo']} {linha['descricao']}: o recálculo ({linha['recalculado']}) "
                f"não reproduz o valor impresso na planilha da proposta ({linha['planilha']}).",
                "A diferença está dentro de um centavo no valor por empregado; confira a forma de cálculo da rubrica.",
            )
        )
    # Alertas do motor que não viraram bloqueio acima (ex.: diferença de exatamente um centavo)
    ja_bloqueia_a_planilha = any("difere do valor contratado" in a["titulo"] for a in anteriores)
    for alerta in resultado.alertas:
        if alerta.startswith(("Interregno", "A CCT nova reduz")) or (alerta.startswith("Posto") and ja_bloqueia_a_planilha):
            continue
        achados.append(_achado("calculo", ALERTA, alerta))
    return achados + _valor_do_cadastro(caso, resultado.planilha_antes.total_mensal, "total da planilha da proposta")


def _somas_do_dimensionamento(caso: Caso, r: ResultadoDimensionamento) -> list[dict[str, str]]:
    """Somas: grupos × total, do custo e do efetivo; acréscimo mensal e anual."""
    achados: list[dict[str, str]] = []
    for linha in r.linhas:
        if abs(linha.custo_depois - linha.custo_antes - linha.acrescimo_mensal) > CENTAVO:
            achados.append(_achado("somas", BLOQUEANTE, f"Posto {linha.identificador}: custo novo − custo atual difere do acréscimo do posto."))
    for nome, soma, total in (
        ("A soma dos acréscimos dos postos difere do acréscimo mensal.", sum((x.acrescimo_mensal for x in r.linhas), ZERO), r.acrescimo_mensal),
        ("A soma dos custos atuais dos postos difere do custo mensal atual.", sum((x.custo_antes for x in r.linhas), ZERO), r.custo_mensal_antes),
        ("A soma dos custos novos dos postos difere do custo mensal novo.", sum((x.custo_depois for x in r.linhas), ZERO), r.custo_mensal_depois),
        ("Custo mensal novo − custo mensal atual difere do acréscimo mensal.", r.custo_mensal_depois - r.custo_mensal_antes, r.acrescimo_mensal),
        ("O acréscimo anual difere de doze vezes o acréscimo mensal.", r.acrescimo_mensal * DOZE, r.acrescimo_anual),
    ):
        if abs(soma - total) > CENTAVO:
            achados.append(_achado("somas", BLOQUEANTE, nome))
    if r.trabalhadores_depois - r.trabalhadores_antes != r.acrescimo_trabalhadores:
        achados.append(_achado("somas", BLOQUEANTE, "Trabalhadores necessários − trabalhadores atuais difere do acréscimo de força de trabalho."))
    achados += [_achado("calculo", ALERTA, alerta) for alerta in r.alertas]
    return achados + _valor_do_cadastro(caso, r.custo_mensal_antes, "custo mensal atual dos postos, pela planilha da proposta")


def _somas_do_tributario(caso: Caso, calculo: Calculo, r: ResultadoTributario) -> list[dict[str, str]]:
    """Somas: débito − crédito = carga; carga depois − carga antes = ajuste; anual = 12 × mensal."""
    achados: list[dict[str, str]] = []
    for nome, calculado, gravado in (
        ("Tributos devidos − créditos difere da carga tributária depois.", r.debito_depois - r.credito, r.carga_depois),
        ("Carga depois − carga antes difere do ajuste mensal.", r.carga_depois - r.carga_antes, r.ajuste_mensal),
        ("Valor mensal com o ajuste − valor mensal vigente difere do ajuste mensal.", r.base_ajustada - r.base, r.ajuste_mensal),
        ("O ajuste anual difere de doze vezes o ajuste mensal.", r.ajuste_mensal * DOZE, r.ajuste_anual),
    ):
        # O motor arredonda cada parcela a centavos: a diferença entre parcelas arredondadas é de até um centavo
        if abs(calculado - gravado) > CENTAVO:
            achados.append(_achado("somas", BLOQUEANTE, nome))
    insumos = sum((c.valor for c in r.componentes if c.natureza.value == "insumo_tributado"), ZERO)
    if abs(insumos - r.base_de_credito) > CENTAVO:
        achados.append(_achado("somas", BLOQUEANTE, "A soma dos insumos tributados difere da base dos créditos."))
    for linha in calculo.saida_json.get("conferencia") or []:
        if linha.get("tipo") == "tributo_ignorado":
            achados.append(
                _achado(
                    "conferencia",
                    ALERTA,
                    f"A planilha da proposta traz o tributo “{linha['nome']}”, que não entra na carga anterior.",
                    "A carga anterior é formada por ISS, PIS e Cofins. Confira se o tributo deveria ser tratado no pedido.",
                )
            )
    achados += [_achado("calculo", ALERTA, alerta) for alerta in r.alertas if not alerta.startswith("A carga tributária cai")]
    return achados + _valor_do_cadastro(caso, r.base, "valor mensal total da planilha da proposta")


def _somas_do_reajuste(caso: Caso, calculo: Calculo, r: ResultadoReajuste) -> list[dict[str, str]]:
    """Somas: valor novo − valor vigente = acréscimo; anual = 12 × mensal; retroativo = mensal × meses."""
    from app.servicos.calculo_reajuste import texto_da_conferencia

    achados: list[dict[str, str]] = []
    for nome, calculado, gravado in (
        ("Valor reajustado − valor vigente difere do acréscimo mensal.", r.valor_novo - r.valor_atual, r.acrescimo_mensal),
        ("O valor reajustado difere do valor vigente multiplicado pelo fator.", r.valor_atual * r.fator, r.valor_novo),
        ("O acréscimo anual difere de doze vezes o acréscimo mensal.", r.acrescimo_mensal * DOZE, r.acrescimo_anual),
        ("O retroativo difere do acréscimo mensal multiplicado pelos meses retroativos.", r.acrescimo_mensal * r.meses_retroativos, r.retroativo),
    ):
        if abs(calculado - gravado) > CENTAVO:
            achados.append(_achado("somas", BLOQUEANTE, nome))
    for ponto in calculo.saida_json.get("conferencia") or []:
        achados.append(_achado("conferencia", ALERTA, texto_da_conferencia(ponto)))
    # "Anualidade não cumprida" e "o índice caiu" já são pendências que bloqueiam o cálculo
    achados += [_achado("calculo", ALERTA, alerta) for alerta in r.alertas if alerta.startswith("A variação do índice")]
    return achados + _valor_do_cadastro(caso, r.valor_atual, "valor mensal vigente usado no cálculo")


def _anexos(caso: Caso) -> list[dict[str, str]]:
    achados = []
    try:
        obrigatorios = servico_calculo.modulo_do_produto(caso.produto).anexos_obrigatorios
    except ErroDeCaso:
        return []  # produto sem dossiê: o bloqueio já veio do cálculo
    for tipo in obrigatorios:
        docs = [d for d in caso.documentos if d.tipo is tipo and d.status is StatusDocumento.VALIDADO]
        if not docs:
            achados.append(_achado("anexos", BLOQUEANTE, f"Anexo obrigatório faltando: {tipo.rotulo}."))
        elif any(d.excluido_em is not None for d in docs):
            achados.append(_achado("anexos", BLOQUEANTE, f"O arquivo do anexo “{tipo.rotulo}” já foi excluído (LGPD): envie-o de novo."))
    cct = next((d for d in caso.documentos if d.tipo is TipoDocumento.CCT and d.status is StatusDocumento.VALIDADO), None)
    if cct is not None and TipoDocumento.CCT in obrigatorios:
        registro = next((c for c in cct.campos if c.campo == "registro_mediador"), None)
        if registro is None or registro.valor is None:
            achados.append(
                _achado(
                    "anexos",
                    ALERTA,
                    "A CCT não traz o número de registro no Mediador (MTE).",
                    "Junte a comprovação do registro: é o documento que prova a convenção nova.",
                )
            )
    return achados


def checar(
    db: Session,
    caso: Caso,
    calculo: Calculo | None,
    textos: dict[TipoTexto, Texto],
    marcadores: dict[str, mk.Marcador] | None,
    normas_permitidas: dict[str, Norma],
    hoje: date,
) -> list[dict[str, str]]:
    """Todas as checagens determinísticas do dossiê. `marcadores` é nulo quando o cálculo não
    pôde ser refeito (aí os textos nem são conferidos: o bloqueio já é do cálculo)."""
    achados: list[dict[str, str]] = []
    suspensivos = impedimentos_do_caso(db, caso, hoje)
    if suspensivos:
        orgaos = ", ".join(sorted({i.orgao.nome for i in suspensivos}))
        achados.append(_achado("impedimento", BLOQUEANTE, f"Impedimento de conflito de interesse ativo: {orgaos}."))
    achados += _prazo(caso, hoje)
    do_calculo, _ = _calculo(caso, calculo)
    achados += do_calculo
    for tipo in servico_calculo.tipos_de_texto(caso):
        texto = textos.get(tipo)
        if texto is None:
            achados.append(_achado("textos", BLOQUEANTE, f"Falta o texto: {ROTULOS[tipo]}."))
        elif marcadores is not None:
            for problema in validar_texto(tipo, texto.conteudo_md, marcadores, normas_permitidas):
                if problema.startswith("Norma fora da lista permitida"):
                    continue  # detalhado abaixo: fora da base, não conferida ou fora de vigência
                achados.append(_achado("textos", BLOQUEANTE, f"{ROTULOS[tipo]} (versão {texto.versao}): {problema}"))
    achados += _normas(db, textos, hoje)
    achados += _anexos(caso)
    return achados


def reprovado(achados: list[dict[str, str]]) -> bool:
    return any(a["gravidade"] == BLOQUEANTE for a in achados)
