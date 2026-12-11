"""Fase 6 — o dossiê da revisão 6x1 (P3) e da revisão tributária (P4): marcadores, redação,
auditoria e os quatro entregáveis.

As regras são as mesmas da repactuação: número só entra em texto por marcador do motor, norma
só da base curada, e a planilha entregue tem fórmulas que o LibreOffice recalcula e que têm de
chegar aos números do motor. Base curada, normas e textos destes testes são FICTÍCIOS."""

from __future__ import annotations

import copy
import dataclasses
import io
import json
import shutil
import subprocess
import zipfile
from decimal import Decimal
from types import SimpleNamespace

import pytest
from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader
from sqlalchemy import select

from app.auditor import checagens
from app.db.models import Auditoria, Documento, Texto
from app.dominio.enums import Escala, Produto, ResultadoAuditoria, StatusCaso, StatusDocumento, TipoAuditoria, TipoDocumento, TipoTexto
from app.entregaveis import docx as gerador_docx
from app.entregaveis import pacote, pdf, xlsx
from app.entregaveis.dossie import anexos_do_caso, montar_dossie
from app.motor.dimensionamento_6x1 import calcular_dimensionamento
from app.redator import marcadores as mk
from app.redator import redator
from app.servicos import calculo as servico_calculo
from app.servicos import producao
from app.servicos.calculo_6x1 import DIMENSIONAMENTO
from app.servicos.calculo_tributario import TRIBUTARIO
from tests.conftest import FIXTURES, SENHA
from app.servicos.calculo import TEXTOS_PADRAO
from tests.producao import apoio

D = Decimal
T = TipoTexto
S = StatusCaso
SOFFICE = shutil.which("soffice") or shutil.which("libreoffice")
TODAS_AS_NORMAS = apoio.NORMAS_DE_TESTE + apoio.NORMAS_DA_FASE6
PRODUTOS = ("6x1", "tributario")


def _fixo(sufixo: str, tipo: TipoTexto) -> str:
    return json.loads((FIXTURES / "respostas_ia" / f"redator.{sufixo}.{tipo.value}.json").read_text("utf-8"))["markdown"]


def _paginas(conteudo: bytes) -> list[str]:
    return [" ".join((pagina.extract_text() or "").split()) for pagina in PdfReader(io.BytesIO(conteudo)).pages]


@pytest.fixture
def caso_do(request):
    """O caso já calculado do produto pedido: "6x1" ou "tributario"."""
    return lambda sufixo: request.getfixturevalue(f"caso_{sufixo}_calculado")


@pytest.fixture
def base_do(db, caso_do):
    def _base(sufixo: str):
        caso = caso_do(sufixo)
        if db.scalar(select(producao.Norma.id).limit(1)) is None:
            apoio.cadastrar_normas(db, normas=TODAS_AS_NORMAS)
        return producao.base_do_caso(db, caso, apoio.HOJE)

    return _base


@pytest.fixture
def dossie_do(db, caso_do, ate_a_revisao, cofre):
    def _dossie(sufixo: str, **opcoes):
        caso = ate_a_revisao(caso_do(sufixo))
        base = producao.base_do_caso(db, caso, apoio.HOJE)
        return montar_dossie(caso, base.calculo, producao.textos_atuais(db, caso), base.normas, cofre, apoio.HOJE, **opcoes)

    return _dossie


def _recalcular(conteudo: bytes, pasta) -> object:
    """Abre a planilha no LibreOffice, que recalcula todas as fórmulas, e devolve os valores."""
    origem = pasta / "planilha.xlsx"
    origem.write_bytes(conteudo)
    subprocess.run(
        [SOFFICE, "--headless", "--norestore", f"-env:UserInstallation=file://{pasta}/perfil",
         "--convert-to", "xlsx", "--outdir", str(pasta / "recalculada"), str(origem)],
        check=True, capture_output=True, timeout=180,
    )  # fmt: skip
    return load_workbook(pasta / "recalculada" / "planilha.xlsx", data_only=True)


def _conferir_com_o_motor(wb, esperados) -> None:
    for (aba, celula), esperado in esperados.items():
        valor = wb[aba][celula].value
        assert valor is not None, f"{aba}!{celula} não foi calculada"
        assert abs(D(str(valor)) - esperado) < D("0.005"), f"{aba}!{celula}: {valor} ≠ {esperado}"


# ================================================================== marcadores


def test_marcadores_do_6x1_saem_do_motor_com_origem(base_do):
    base = base_do("6x1")
    assert base.modulo is DIMENSIONAMENTO
    m = base.marcadores
    valores = {
        "acrescimo_mensal": "R$ 8.543,00", "acrescimo_anual": "R$ 102.516,00", "percentual_acrescimo": "20,00%",
        "valor_mensal_atual": "R$ 42.715,00", "valor_mensal_novo": "R$ 51.258,00", "data_referencia": "01/01/2027",
        "jornada_maxima_semanal": "40", "dias_trabalho_semana": "5", "exigivel_desde": "01/11/2026",
        "trabalhadores_atuais": "10", "trabalhadores_necessarios": "12", "acrescimo_trabalhadores": "2", "quantidade_de_postos": "1",
        "posto_1_funcao": "Servente de limpeza", "posto_1_escala_atual": "6x1", "posto_1_escala_nova": "5x2", "posto_1_situacao": "com impacto",
        "posto_1_postos": "10", "posto_1_necessarios_por_posto": "1,2", "posto_1_custo_por_empregado": "R$ 4.271,50",
        "posto_1_horas_cobertura": "44", "posto_1_dias_cobertura": "6", "posto_1_cenario": "contratação",
        "posto_1_custo_contratacao": "R$ 8.543,00", "posto_1_acrescimo_mensal": "R$ 8.543,00",
        "contrato_numero": "012/2026-SESA", "data_limite_protocolo": "27/02/2027",
    }  # fmt: skip
    assert {nome: m[nome].valor for nome in valores} == valores
    assert m["acrescimo_mensal"].do_motor and m["acrescimo_mensal"].origem == "memória de cálculo: ACRESCIMO_MENSAL"
    assert m["posto_1_necessarios_por_posto"].origem == "memória de cálculo: P01/NECESSARIOS"
    assert not m["posto_1_funcao"].do_motor and all(x.origem for x in m.values())
    # sem o cenário de horas extras, os marcadores dele não existem; da repactuação, nenhum
    assert not {"posto_1_custo_horas_extras", "posto_1_motivo_do_cenario", "retroativo", "data_base_cct", "cct_registro_mediador"} & set(m)


def test_marcadores_do_cenario_de_horas_extras(db, caso_6x1_calculando, analista):
    apoio.calcular_6x1(db, caso_6x1_calculando, analista, comparar_he=True)
    m = producao.base_do_caso(db, caso_6x1_calculando, apoio.HOJE).marcadores
    assert m["posto_1_custo_horas_extras"].valor == "R$ 3.519,45" and m["posto_1_cenario"].valor == "contratação"
    assert m["posto_1_motivo_do_cenario"].valor == "as horas extras não resolvem o limite de dias de trabalho por semana"


def test_marcadores_do_tributario_saem_do_motor_com_origem(base_do):
    base = base_do("tributario")
    assert base.modulo is TRIBUTARIO
    m = base.marcadores
    valores = {
        "acrescimo_mensal": "R$ 2.632,40", "acrescimo_anual": "R$ 31.588,80", "percentual_acrescimo": "6,16%",
        "valor_mensal_atual": "R$ 42.715,00", "valor_mensal_novo": "R$ 45.347,40", "ano_referencia": "2027",
        "aliquota_antes": "8,65%", "carga_antes": "R$ 3.694,85", "carga_efetiva_antes": "8,65%",
        "aliquota_depois": "15,00%", "debito_depois": "R$ 6.407,25", "base_de_credito": "R$ 800,00", "aliquota_de_credito": "10,00%",
        "credito": "R$ 80,00", "carga_depois": "R$ 6.327,25", "carga_efetiva_depois": "14,81%",
        "aliquota_iss_proposta": "5,00%", "aliquota_pis_proposta": "0,65%", "aliquota_cofins_proposta": "3,00%",
        "aliquota_iss_ano": "5,00%", "aliquota_pis_ano": "0,00%", "aliquota_cbs_ano": "9,00%", "aliquota_ibs_ano": "1,00%",
        "data_limite_protocolo": "27/02/2027",
    }  # fmt: skip
    assert {nome: m[nome].valor for nome in valores} == valores
    assert m["acrescimo_mensal"].origem == "memória de cálculo: AJUSTE_MENSAL" and m["aliquota_cbs_ano"].origem == "memória de cálculo: DEPOIS/CBS%"
    assert "aliquota_cbs_proposta" not in m and "trabalhadores_atuais" not in m  # a proposta não tinha CBS; efetivo é do 6x1
    # a matriz de riscos "não consta" no contrato fictício: o marcador existe, sem valor, e quem o usar é reprovado
    assert m["contrato_matriz_riscos"].valor is None and "contrato.pdf" in m["contrato_matriz_riscos"].origem


# ================================================================== redação


@pytest.mark.parametrize("sufixo", PRODUTOS)
@pytest.mark.parametrize("tipo", list(TEXTOS_PADRAO))
def test_textos_de_demonstracao_passam_na_conferencia(base_do, sufixo, tipo):
    base = base_do(sufixo)
    texto = _fixo(sufixo, tipo)
    assert redator.validar_texto(tipo, texto, base.marcadores, base.normas) == []
    assert mk.algarismos_soltos(texto) == []  # nenhum algarismo fora de marcador
    final = mk.substituir(texto, base.marcadores, base.normas)
    assert "{{" not in final and base.marcadores["acrescimo_mensal"].valor in final


@pytest.mark.parametrize(
    ("sufixo", "tipo", "troca", "problema"),
    [
        ("6x1", T.REQUERIMENTO, ("{{trabalhadores_necessarios}}", "doze"), None),  # por extenso não é algarismo: quem pega é o auditor
        ("6x1", T.REQUERIMENTO, ("{{trabalhadores_necessarios}}", "12"), "Número escrito fora de marcador"),
        ("6x1", T.REQUERIMENTO, ("{{norma:EC-141-2026}}", "a Emenda Constitucional nº 141/2026"), "Número escrito fora de marcador"),
        ("6x1", T.REQUERIMENTO, ("{{norma:EC-141-2026}}", "{{norma:EC-999-2026}}"), "Norma fora da lista permitida"),
        ("6x1", T.RESUMO, ("{{acrescimo_trabalhadores}}", "{{retroativo}}"), "Marcador desconhecido"),  # marcador de outro produto
        ("tributario", T.RESUMO, ("{{carga_efetiva_depois}}", "14,81%"), "Número escrito fora de marcador"),
        ("tributario", T.REQUERIMENTO, ("{{norma:LC214-2025-ART-373-377}}", "{{norma:LC214-2025-ART-999}}"), "Norma fora da lista permitida"),
        ("tributario", T.RESUMO, ("{{ano_referencia}}", "{{contrato_matriz_riscos}}"), "Marcador sem valor"),
        ("tributario", T.RESUMO, ("{{carga_efetiva_antes}}", "{{trabalhadores_atuais}}"), "Marcador desconhecido"),
    ],
)
def test_conferencia_dos_textos_de_p3_e_p4(base_do, sufixo, tipo, troca, problema):
    base = base_do(sufixo)
    texto = _fixo(sufixo, tipo)
    assert troca[0] in texto
    problemas = redator.validar_texto(tipo, texto.replace(*troca), base.marcadores, base.normas)
    if problema is None:
        assert problemas == []
    else:
        assert any(problema in p for p in problemas), problemas


@pytest.mark.parametrize(("sufixo", "produto", "proprio"), [("6x1", Produto.P3, "folguista"), ("tributario", Produto.P4, "crédito")])
def test_o_pedido_a_ia_usa_as_instrucoes_e_os_marcadores_do_produto(db, base_do, caso_do, sufixo, produto, proprio):
    base, caso = base_do(sufixo), caso_do(sufixo)
    assert caso.produto is produto
    contexto = redator.Contexto(base.marcadores, base.normas, producao.fatos_do_caso(caso, base.calculo), caso.produto.rotulo, base.modulo.sufixo)
    ia = apoio.IAFalsa(json.dumps({"markdown": _fixo(sufixo, T.NOTA_TECNICA)}))
    texto, _ = redator.redigir(ia, "modelo-x", T.NOTA_TECNICA, contexto)
    assert texto == _fixo(sufixo, T.NOTA_TECNICA).strip()
    pedido = ia.pedidos[0]
    assert pedido["referencia"] == f"redator:{sufixo}:nota_tecnica"
    mensagem = pedido["mensagem"]
    assert redator.instrucoes(T.NOTA_TECNICA, sufixo) in mensagem and proprio in mensagem
    assert redator.instrucoes(T.NOTA_TECNICA) not in mensagem  # não são as instruções da repactuação
    for codigo, dispositivo in TODAS_AS_NORMAS:
        assert f"{{{{norma:{codigo}}}}} — {dispositivo}" in mensagem
    assert "{{acrescimo_mensal}}" in mensagem and "{{retroativo}}" not in mensagem and "{{data_base_cct}}" not in mensagem
    # fatos só de documentos do cálculo: contrato e planilha; nada de dado pessoal
    fatos = producao.fatos_do_caso(caso, base.calculo)
    assert fatos and all(f.split(" — ")[0].split(",")[0] in ("contrato.pdf", "planilha_proposta.pdf") for f in fatos)
    assert "cpf" not in mensagem.lower() and "folha de pagamento" not in mensagem.lower()


def test_referencias_e_instrucoes_por_modulo():
    assert redator.referencia_da_ia("redator", "repactuacao", T.RESUMO) == "redator:resumo"
    assert redator.referencia_da_ia("redator", "6x1", T.RESUMO) == "redator:6x1:resumo"
    assert redator.referencia_da_ia("auditor", "repactuacao") == "auditor" and redator.referencia_da_ia("auditor", "tributario") == "auditor:tributario"
    textos = {(m, t): redator.instrucoes(t, m) for m in ("repactuacao", *PRODUTOS) for t in TEXTOS_PADRAO}
    assert len(set(textos.values())) == 9  # cada produto tem as suas três instruções
    for (modulo, tipo), instrucao in textos.items():
        assert "marcador" in instrucao.lower(), (modulo, tipo)
        if tipo is not T.RESUMO:
            assert "antes da prorrogação" in instrucao, (modulo, tipo)
    assert "fato do príncipe" in textos[("6x1", T.NOTA_TECNICA)]


# ================================================================== auditoria


@pytest.mark.parametrize("sufixo", PRODUTOS)
def test_caso_de_exemplo_passa_nas_duas_auditorias(db, caso_do, ate_a_revisao, sufixo):
    caso = ate_a_revisao(caso_do(sufixo))
    assert producao.checar_agora(db, caso, apoio.HOJE) == []
    auditorias = {a.tipo: a for a in db.scalars(select(Auditoria).where(Auditoria.caso_id == caso.id))}
    assert auditorias[TipoAuditoria.DETERMINISTICA].resultado is ResultadoAuditoria.APROVADO
    assert auditorias[TipoAuditoria.DETERMINISTICA].achados_json == []
    ia = auditorias[TipoAuditoria.IA]
    assert ia.resultado is ResultadoAuditoria.APROVADO and [a["gravidade"] for a in ia.achados_json] == ["sugestao"]
    textos = db.scalars(select(Texto).where(Texto.caso_id == caso.id)).all()
    assert {t.tipo for t in textos} == set(TEXTOS_PADRAO) and all(mk.algarismos_soltos(t.conteudo_md) == [] for t in textos)


@pytest.mark.parametrize(("sufixo", "errado"), [("6x1", "R$ 8.345,00"), ("tributario", "R$ 2.623,40")])
def test_numero_digitado_no_texto_reprova_tambem_em_p3_e_p4(db, caso_do, analista, redigir, auditar, sufixo, errado):
    caso = caso_do(sufixo)
    apoio.cadastrar_normas(db, normas=TODAS_AS_NORMAS)
    servico_calculo.concluir_calculo(db, caso, analista, apoio.HOJE)
    redigir(caso, analista)
    original = producao.textos_atuais(db, caso)[T.REQUERIMENTO].conteudo_md
    adulterado = original.replace("{{acrescimo_mensal}}", errado, 1)
    assert adulterado != original
    producao.salvar_texto(db, caso, T.REQUERIMENTO, adulterado, analista, apoio.HOJE)
    achados = producao.checar_agora(db, caso, apoio.HOJE)
    assert checagens.reprovado(achados)
    assert any("Número escrito fora de marcador" in a["titulo"] and errado.removeprefix("R$ ") in a["titulo"] for a in achados)
    auditar(caso, analista)
    assert caso.status is S.REDIGINDO  # reprovado: não chega à revisão humana
    auditorias = db.scalars(select(Auditoria).where(Auditoria.caso_id == caso.id)).all()
    assert [(a.tipo, a.resultado) for a in auditorias] == [(TipoAuditoria.DETERMINISTICA, ResultadoAuditoria.REPROVADO)]  # a IA nem é chamada


@pytest.mark.parametrize(("sufixo", "campo"), [("6x1", "acrescimo_mensal"), ("tributario", "ajuste_mensal")])
def test_resultado_gravado_adulterado_reprova(db, caso_do, ate_a_revisao, sufixo, campo):
    caso = ate_a_revisao(caso_do(sufixo))
    calculo = servico_calculo.ultimo_calculo(db, caso)
    saida = copy.deepcopy(calculo.saida_json)
    saida["resumo"][campo] = "9999.99"
    calculo.saida_json = saida
    db.commit()
    achado = next(a for a in producao.checar_agora(db, caso, apoio.HOJE) if "difere do que o motor produz" in a["titulo"])
    assert achado["gravidade"] == checagens.BLOQUEANTE and "resumo" in achado["detalhe"]


def test_base_curada_alterada_depois_do_calculo_reprova(db, caso_do, ate_a_revisao, usuarios):
    caso = ate_a_revisao(caso_do("tributario"))
    apoio.cadastrar_aliquotas(db, usuarios["analista"], ano=2028, aliquotas=((apoio.Tributo.CBS, "9.3"),))
    faltas = [a["titulo"] for a in producao.checar_agora(db, caso, apoio.HOJE) if a["gravidade"] == checagens.BLOQUEANTE]
    assert faltas == ["Os documentos ou os parâmetros da base curada mudaram depois do cálculo: calcule de novo."]


def test_parametro_de_jornada_desconferido_depois_do_calculo_reprova(db, caso_do, ate_a_revisao, usuarios):
    from app.base_curada import parametros as base_curada

    caso = ate_a_revisao(caso_do("6x1"))
    faixa = base_curada.faixas(db)[-1]
    base_curada.salvar_faixa(
        db, faixa, vigente_desde=faixa.vigente_desde, jornada=D("36"), dias=D("5"), fonte="Outra fonte fictícia, de teste", usuario=usuarios["analista"]
    )
    achados = producao.checar_agora(db, caso, apoio.HOJE)
    achado = next(a for a in achados if a["titulo"] == "Os documentos do cálculo não estão mais completos.")
    assert achado["gravidade"] == checagens.BLOQUEANTE and "ainda não conferido na base curada" in achado["detalhe"]


@pytest.mark.parametrize("sufixo", PRODUTOS)
def test_somas_conferidas_em_codigo_apanham_resultado_incoerente(db, caso_do, sufixo):
    """As checagens de soma não confiam no motor: recebem um resultado com um total trocado e acusam."""
    caso = caso_do(sufixo)
    calculo = servico_calculo.ultimo_calculo(db, caso)
    r = servico_calculo.refazer(calculo)
    if sufixo == "6x1":
        assert checagens._somas_do_dimensionamento(caso, r) == []
        torto = dataclasses.replace(r, acrescimo_mensal=r.acrescimo_mensal + D("100"), trabalhadores_depois=r.trabalhadores_depois + 1)
        titulos = [a["titulo"] for a in checagens._somas_do_dimensionamento(caso, torto)]
        for esperado in (
            "A soma dos acréscimos dos postos difere do acréscimo mensal.",
            "Custo mensal novo − custo mensal atual difere do acréscimo mensal.",
            "O acréscimo anual difere de doze vezes o acréscimo mensal.",
            "Trabalhadores necessários − trabalhadores atuais difere do acréscimo de força de trabalho.",
        ):
            assert esperado in titulos, esperado
        linha = dataclasses.replace(r.linhas[0], custo_depois=r.linhas[0].custo_depois + D("1"))
        titulos = [a["titulo"] for a in checagens._somas_do_dimensionamento(caso, dataclasses.replace(r, linhas=(linha,)))]
        assert "Posto P01: custo novo − custo atual difere do acréscimo do posto." in titulos
        assert "A soma dos custos novos dos postos difere do custo mensal novo." in titulos
    else:
        assert checagens._somas_do_tributario(caso, calculo, r) == []
        torto = dataclasses.replace(r, ajuste_mensal=r.ajuste_mensal + D("100"), credito=r.credito + D("10"), base_de_credito=D("900.00"))
        titulos = [a["titulo"] for a in checagens._somas_do_tributario(caso, calculo, torto)]
        for esperado in (
            "Tributos devidos − créditos difere da carga tributária depois.",
            "Carga depois − carga antes difere do ajuste mensal.",
            "Valor mensal com o ajuste − valor mensal vigente difere do ajuste mensal.",
            "O ajuste anual difere de doze vezes o ajuste mensal.",
            "A soma dos insumos tributados difere da base dos créditos.",
        ):
            assert esperado in titulos, esperado


@pytest.mark.parametrize("sufixo", PRODUTOS)
def test_valor_do_cadastro_diferente_da_planilha_e_alerta(db, caso_do, ate_a_revisao, sufixo):
    caso = ate_a_revisao(caso_do(sufixo))
    caso.contrato.valor_mensal = D("40000.00")
    db.commit()
    achados = producao.checar_agora(db, caso, apoio.HOJE)
    assert not checagens.reprovado(achados)
    assert any("difere do" in a["titulo"] and a["gravidade"] == checagens.ALERTA for a in achados)


@pytest.mark.parametrize("sufixo", PRODUTOS)
def test_anexos_obrigatorios_sao_contrato_e_planilha_e_a_cct_nao_e_exigida(db, caso_do, ate_a_revisao, sufixo):
    caso = ate_a_revisao(caso_do(sufixo))
    assert {d.tipo for d in caso.documentos} == {TipoDocumento.CONTRATO, TipoDocumento.PLANILHA_PROPOSTA}
    next(d for d in caso.documentos if d.tipo is TipoDocumento.CONTRATO).status = StatusDocumento.EXTRAIDO
    db.commit()
    faltas = [a["titulo"] for a in producao.checar_agora(db, caso, apoio.HOJE) if a["gravidade"] == checagens.BLOQUEANTE]
    assert f"Anexo obrigatório faltando: {TipoDocumento.CONTRATO.rotulo}." in faltas
    assert not any(TipoDocumento.CCT.rotulo in f for f in faltas)


# ================================================================== entregáveis: PDF, DOCX, zip


def test_dossie_6x1_em_pdf(dossie_do):
    dossie = dossie_do("6x1")
    assert dossie.titulo == "Dossiê de revisão 6x1" and dossie.postos_depois == ()
    assert dossie.fundamento == "nova jornada máxima de trabalho, com dimensionamento dos postos na data de 01/01/2027"
    assert {"EC-141-2026", "CF-ART-37-XXI", "L14133-ART-124-II-D", "L14133-ART-131-PU"} <= {n.codigo for n in dossie.normas_citadas}
    assert "LC214-2025-ART-373-377" not in {n.codigo for n in dossie.normas_citadas}
    assert [(a.titulo, a.nome_arquivo) for a in dossie.anexos] == [
        (f"Anexo I — {TipoDocumento.CONTRATO.rotulo}", "contrato.pdf"),
        (f"Anexo II — {TipoDocumento.PLANILHA_PROPOSTA.rotulo}", "planilha_proposta.pdf"),
    ]
    paginas = _paginas(pdf.gerar_dossie(dossie))
    total = len(paginas)
    assert all(f"Página {n} de {total}" in p and "MINUTA" in p for n, p in enumerate(paginas, start=1))
    assert "DOSSIÊ DE REVISÃO 6X1" in paginas[0] and "012/2026-SESA" in paginas[0] and dossie.fundamento in paginas[0]
    for trecho in ("Sumário", "Requerimento", "Nota técnica", "Quadro-resumo do pedido", "Dimensionamento dos postos — antes × depois", "Memória de cálculo", "Normas citadas"):
        assert trecho in paginas[1], trecho
    tudo = " ".join(paginas)
    for trecho in (
        "R$ 8.543,00", "R$ 102.516,00", "R$ 51.258,00", "Trabalhadores necessários com a nova jornada 12", "Jornada máxima semanal na data de referência 40 h",
        "Nova jornada exigível para o contrato desde 01/11/2026", "6x1 → 5x2", "44 h · 6 dias", "Emenda Constitucional nº 141/2026",
        "Lei nº 14.133/2021, art. 124, II, d", apoio.FONTE_FICTICIA, "planilha_proposta.pdf, p. ", "Anexo I —", "Anexo II —",
    ):  # fmt: skip
        assert trecho in tudo, trecho
    assert "{{" not in tudo and "Anexo III" not in tudo and "Cenários comparados" not in tudo
    assert "DOSSIÊ DE REPACTUAÇÃO" not in tudo and "data-base" not in paginas[0]
    originais = sum(len(PdfReader(FIXTURES / nome).pages) for nome in apoio.DOCUMENTOS_SEM_CCT)
    primeira = next(i for i, p in enumerate(paginas) if "Anexo I —" in p and "· folha 1 de " in p)
    assert total - primeira == originais  # nenhuma folha de anexo se perde


def test_dossie_6x1_com_cenario_de_horas_extras_mostra_a_comparacao(db, caso_6x1_calculando, analista, ate_a_revisao, cofre):
    apoio.calcular_6x1(db, caso_6x1_calculando, analista, comparar_he=True)
    caso = ate_a_revisao(caso_6x1_calculando)
    base = producao.base_do_caso(db, caso, apoio.HOJE)
    dossie = montar_dossie(caso, base.calculo, producao.textos_atuais(db, caso), base.normas, cofre, apoio.HOJE)
    tudo = " ".join(_paginas(pdf.gerar_dossie(dossie)))
    for trecho in ("Cenários comparados", "R$ 3.519,45", "horas extras não resolvem o limite de dias de trabalho por semana", "R$ 8.543,00"):
        assert trecho in tudo, trecho


def test_dossie_tributario_em_pdf(dossie_do):
    dossie = dossie_do("tributario")
    assert dossie.titulo == "Dossiê de revisão tributária"
    assert dossie.fundamento == "mudança da carga tributária sobre o preço, com as alíquotas de 2027"
    paginas = _paginas(pdf.gerar_dossie(dossie))
    total = len(paginas)
    assert all(f"Página {n} de {total}" in p and "MINUTA" in p for n, p in enumerate(paginas, start=1))
    assert "DOSSIÊ DE REVISÃO TRIBUTÁRIA" in paginas[0] and dossie.fundamento in paginas[0]
    assert "Carga tributária — antes × depois" in paginas[1]
    tudo = " ".join(paginas)
    for trecho in (
        "R$ 2.632,40", "R$ 31.588,80", "R$ 45.347,40", "Carga tributária efetiva da proposta 8,65%", "Carga tributária efetiva em 2027 14,81%",
        "R$ 6.407,25", "R$ 6.327,25", "R$ 80,00", "Uniformes e materiais", "Lei Complementar nº 214/2025, arts. 373 a 377", "CBS", "IBS",
        apoio.FONTE_FICTICIA, "Anexo I —", "Anexo II —",
    ):  # fmt: skip
        assert trecho in tudo, trecho
    # o roteiro pede "novo BDI"; o sistema não o recalcula (não há fórmula definida) e diz isso no dossiê
    assert "BDI" in tudo and "{{" not in tudo and "Anexo III" not in tudo


@pytest.mark.parametrize(("sufixo", "valores"), [("6x1", ("R$ 8.543,00", "R$ 102.516,00", "TRABALHADORES A ACRESCENTAR 2")), ("tributario", ("R$ 2.632,40", "R$ 31.588,80", "CARGA TRIBUTÁRIA EFETIVA DEPOIS 14,81%"))])
def test_resumo_da_diretoria_cabe_em_uma_pagina(dossie_do, sufixo, valores):
    dossie = dossie_do(sufixo)
    paginas = _paginas(pdf.gerar_resumo(dossie))
    assert len(paginas) == 1 and "MINUTA" in paginas[0] and "A definir" in paginas[0] and dossie.titulo in paginas[0]
    for trecho in (*valores, "PROTOCOLAR ATÉ 27/02/2027", "012/2026-SESA", "antes da prorrogação"):
        assert trecho in paginas[0], trecho


@pytest.mark.parametrize(("sufixo", "pedido"), [("6x1", "acréscimo mensal de R$ 8.543,00"), ("tributario", "acréscimo mensal de R$ 2.632,40")])
def test_requerimento_docx_e_pacote(dossie_do, sufixo, pedido):
    dossie = dossie_do(sufixo)
    documento = Document(io.BytesIO(gerador_docx.gerar(dossie)))
    texto = "\n".join(p.text for p in documento.paragraphs)
    cabecalho = "\n".join(p.text for s in documento.sections for p in s.header.paragraphs)
    assert "REQUERIMENTO DE REVISÃO CONTRATUAL" in texto.upper() and "REPACTUAÇÃO" not in texto.upper()
    assert documento.core_properties.title.startswith("Requerimento de revisão contratual — Contrato nº 012/2026-SESA")
    assert pedido in texto and "antes da prorrogação" in texto and "{{" not in texto and "MINUTA — sem aprovação" in cabecalho
    arquivos = pacote.gerar_arquivos(dossie)
    assert list(arquivos) == [pacote.NOME_DOSSIE, pacote.NOME_PLANILHA, pacote.NOME_REQUERIMENTO, pacote.NOME_RESUMO]
    with zipfile.ZipFile(io.BytesIO(pacote.montar_zip(dossie, arquivos))) as z:
        assert z.namelist() == [*arquivos, pacote.NOME_LEIA_ME] and z.testzip() is None
        leia_me = z.read(pacote.NOME_LEIA_ME).decode("utf-8")
    assert dossie.modulo.descricao_planilha in leia_me and "Protocole até 27/02/2027" in leia_me and "MINUTA — NÃO PROTOCOLAR" in leia_me


def test_escala_de_trabalho_e_folha_nunca_viram_anexo(db, caso_6x1_calculado, cofre, analista):
    """LGPD: a escala e a folha trazem nomes de empregados; ficam no caso e não saem no dossiê."""
    bruto = (FIXTURES / "folha.pdf").read_bytes()
    for n, (tipo, nome) in enumerate(((TipoDocumento.ESCALA, "escala.pdf"), (TipoDocumento.FOLHA, "folha.pdf"))):
        db.add(
            Documento(
                caso_id=caso_6x1_calculado.id, tipo=tipo, nome_arquivo=nome, formato="pdf", tamanho_bytes=len(bruto),
                arquivo_cifrado=cofre.cifrar(bruto), hash_sha256=str(n) * 64, status=StatusDocumento.VALIDADO, enviado_por_id=analista.id,
            )
        )  # fmt: skip
    db.commit()
    db.refresh(caso_6x1_calculado)
    for modulo in (DIMENSIONAMENTO, TRIBUTARIO):
        assert TipoDocumento.ESCALA not in modulo.tipos_de_anexo and TipoDocumento.FOLHA not in modulo.tipos_de_anexo
        assert TipoDocumento.CCT not in modulo.anexos_obrigatorios
    anexos = anexos_do_caso(caso_6x1_calculado, cofre, DIMENSIONAMENTO.tipos_de_anexo)
    assert [a.nome_arquivo for a in anexos] == ["contrato.pdf", "planilha_proposta.pdf"]


# ================================================================== entregáveis: XLSX


def test_planilha_6x1_tem_formulas_vivas_entradas_destravadas_e_origem(dossie_do):
    dossie = dossie_do("6x1")
    wb, esperados = xlsx.montar(dossie)
    assert wb.sheetnames == ["Resumo", "Dimensionamento", "Memória de Cálculo"]
    assert len(esperados) >= 20 and all(str(wb[aba][celula].value).startswith("=") for aba, celula in esperados)
    aba = wb["Dimensionamento"]
    assert (aba["C12"].value, aba["D12"].value, aba["F12"].value, aba["G12"].value) == ("6x1", 10, 44, 6)
    assert float(aba["H12"].value) == 4271.50 and float(aba["B6"].value) == 40 and float(aba["B7"].value) == 5
    assert "MAX(F12/$B$6,G12/$B$7)" in aba["K12"].value and aba["L12"].value == "=MAX(0,(K12-E12)*D12)" and aba["M12"].value == "=ROUND(L12*H12,2)"
    assert aba["B9"].value == "=IF(B5>=B8,1,0)" and aba["X13"].value == "=SUM(X12:X12)"
    entradas = [aba[c] for c in ("B5", "B6", "B7", "B8", "C12", "D12", "E12", "F12", "G12", "H12")]
    assert all(not c.protection.locked and c.font.color is not None and c.font.color.rgb.endswith("0000FF") for c in entradas)
    assert all(wb[nome].protection.sheet for nome in wb.sheetnames) and all(wb[a][c].protection.locked for a, c in esperados)
    assert "planilha_proposta.pdf, p. " in aba["AA12"].value and apoio.FONTE_FICTICIA in aba["C6"].value
    memoria = list(wb["Memória de Cálculo"].iter_rows(min_row=2, values_only=True))
    assert len(memoria) == len(dossie.resultado.memoria) and all(linha[4] for linha in memoria)
    assert wb["Resumo"]["A2"].value.endswith("MINUTA, sem aprovação")


def test_planilha_tributaria_tem_formulas_vivas_entradas_destravadas_e_origem(dossie_do):
    dossie = dossie_do("tributario")
    wb, esperados = xlsx.montar(dossie)
    assert wb.sheetnames == ["Resumo", "Carga tributária", "Memória de Cálculo"]
    assert len(esperados) >= 30 and all(str(wb[aba][celula].value).startswith("=") for aba, celula in esperados)
    aba = wb["Carga tributária"]
    assert float(aba["B5"].value) == 42715.00 and aba["B6"].value == 2027
    tributos = {aba[f"A{n}"].value: (aba[f"B{n}"].value, aba[f"C{n}"].value) for n in range(9, 14)}
    assert {t: (float(b) if b is not None else None, float(c)) for t, (b, c) in tributos.items()} == {
        "ISS": (0.05, 0.05), "PIS": (0.0065, 0.0), "COFINS": (0.03, 0.0), "CBS": (None, 0.09), "IBS": (None, 0.01),
    }  # fmt: skip
    formulas = [c.value for linha in aba.iter_rows() for c in linha if isinstance(c.value, str) and c.value.startswith("=")]
    assert any(f.startswith("=SUMIF(") and '"Insumo tributado"' in f for f in formulas) and any(f.startswith("=ROUND(") for f in formulas)
    naturezas = [c for linha in aba.iter_rows() for c in linha if c.value in ("Folha", "Insumo tributado", "Outro custo")]
    assert len(naturezas) == 11 and all(not c.protection.locked for c in naturezas)  # trocar a natureza muda o crédito
    assert all(wb[nome].protection.sheet for nome in wb.sheetnames) and all(wb[a][c].protection.locked for a, c in esperados)
    textos = "\n".join(str(c.value) for linha in aba.iter_rows() for c in linha if c.value)
    assert "planilha_proposta.pdf, p. " in textos and apoio.FONTE_FICTICIA in textos


@pytest.mark.skipif(SOFFICE is None, reason="LibreOffice não instalado: sem recálculo independente da planilha")
def test_o_libreoffice_recalcula_a_planilha_6x1_e_chega_aos_numeros_do_motor(dossie_do, tmp_path):
    dossie = dossie_do("6x1")
    _, esperados = xlsx.montar(dossie)
    wb = _recalcular(xlsx.gerar(dossie), tmp_path)
    _conferir_com_o_motor(wb, esperados)
    resumo = wb["Resumo"]
    assert [round(float(resumo[f"B{n}"].value), 2) for n in range(5, 13)] == [42715.00, 51258.00, 8543.00, 102516.00, 0.20, 10, 12, 2]
    assert wb["Dimensionamento"]["W12"].value == "contratação"


@pytest.mark.skipif(SOFFICE is None, reason="LibreOffice não instalado: sem recálculo independente da planilha")
def test_o_libreoffice_recalcula_todos_os_ramos_do_dimensionamento(dossie_do, tmp_path):
    """Um contrato de mentira com cinco grupos, um para cada ramo da fórmula: contratação;
    horas extras adotadas; horas extras comparadas e recusadas (dias e limite); sem impacto."""
    dossie = dossie_do("6x1")
    entrada, modelo = dossie.entrada, dossie.entrada["postos"][0]

    def valor(original, novo):
        return dataclasses.replace(original, valor=D(novo))

    def horas_extras(hora_normal: str, limite: str):
        from app.motor.base import Origem, Valor
        from app.motor.dimensionamento_6x1 import ParametrosHorasExtras

        premissa = Origem.de_premissa("premissa de teste")
        return ParametrosHorasExtras(
            valor_hora_normal=Valor(D(hora_normal), premissa), adicional_percentual=Valor(D("50"), premissa),
            semanas_por_mes=Valor(D("4.345"), premissa), fator_de_custo=Valor(D("1.8"), premissa),
            limite_semanal_por_trabalhador=Valor(D(limite), premissa),
        )  # fmt: skip

    def grupo(identificador, escala, postos, trabalhadores, horas, dias, custo, he=None):
        return dataclasses.replace(
            modelo, identificador=identificador, funcao=f"Função {identificador}", escala=Escala(escala),
            quantidade_postos=valor(modelo.quantidade_postos, postos), trabalhadores_por_posto=valor(modelo.trabalhadores_por_posto, trabalhadores),
            horas_cobertura_semana=valor(modelo.horas_cobertura_semana, horas), dias_cobertura_semana=valor(modelo.dias_cobertura_semana, dias),
            custo_mensal_por_empregado=valor(modelo.custo_mensal_por_empregado, custo), horas_extras=he, empregados_na_planilha=None,
        )  # fmt: skip

    postos = [
        grupo("P01", "6x1", "10", "1", "44", "6", "4271.50"),  # contratação, sem comparar
        grupo("P02", "5x2", "4", "1", "44", "5", "3900.37", horas_extras("7.50", "10")),  # horas extras adotadas
        grupo("P03", "6x1", "3", "1", "44", "6", "5120.99", horas_extras("9.10", "10")),  # hora extra não resolve o sexto dia
        grupo("P04", "5x2", "2", "1", "56", "5", "4800.00", horas_extras("8.00", "10")),  # passa do limite semanal
        grupo("P05", "12x36", "6", "2", "84", "7", "6033.33", horas_extras("11.00", "10")),  # escala fora do alcance: sem impacto
    ]
    nova_entrada = {**entrada, "postos": postos}
    resultado = calcular_dimensionamento(**nova_entrada)
    assert [linha.cenario_adotado.value if linha.cenario_adotado else None for linha in resultado.linhas] == [
        "contratacao", "horas_extras", "contratacao", "contratacao", None,
    ]  # fmt: skip
    variado = dataclasses.replace(dossie, entrada=nova_entrada, resultado=resultado)
    workbook, esperados = xlsx.montar(variado)
    saida = io.BytesIO()
    workbook.save(saida)
    wb = _recalcular(saida.getvalue(), tmp_path)
    _conferir_com_o_motor(wb, esperados)
    aba = wb["Dimensionamento"]
    assert [aba[f"W{n}"].value for n in range(12, 17)] == ["contratação", "horas extras", "contratação", "contratação", "—"]
    assert [int(aba[f"V{n}"].value) for n in (13, 14, 15)] == [1, 0, 0]
    assert abs(D(str(aba["X17"].value)) - resultado.acrescimo_mensal) < D("0.005")
    assert abs(D(str(wb["Resumo"]["B7"].value)) - resultado.acrescimo_mensal) < D("0.005")
    assert abs(D(str(wb["Resumo"]["B11"].value)) - resultado.trabalhadores_depois) < D("0.005")


@pytest.mark.skipif(SOFFICE is None, reason="LibreOffice não instalado: sem recálculo independente da planilha")
def test_o_libreoffice_recalcula_a_planilha_antes_da_exigibilidade(db, caso_6x1_calculando, analista, cofre, tmp_path):
    """Data de referência anterior à exigibilidade: a fórmula tem de dar zero, como o motor."""
    caso = caso_6x1_calculando
    parametros = apoio.parametros_6x1(servico_calculo.ler_documentos(caso)) | {"data_referencia": "2026-10-01"}
    calculo = servico_calculo.calcular(db, caso, parametros, analista, apoio.HOJE)
    textos = {tipo: SimpleNamespace(conteudo_md="Texto de teste.", versao=1) for tipo in TEXTOS_PADRAO}
    dossie = montar_dossie(caso, calculo, textos, {}, cofre, apoio.HOJE)
    _, esperados = xlsx.montar(dossie)
    wb = _recalcular(xlsx.gerar(dossie), tmp_path)
    _conferir_com_o_motor(wb, esperados)
    aba = wb["Dimensionamento"]
    assert int(aba["B9"].value) == 0 and float(aba["X12"].value) == 0 and aba["W12"].value == "—"
    assert float(wb["Resumo"]["B7"].value) == 0 and float(wb["Resumo"]["B11"].value) == 10


@pytest.mark.skipif(SOFFICE is None, reason="LibreOffice não instalado: sem recálculo independente da planilha")
def test_o_libreoffice_recalcula_a_planilha_tributaria_e_chega_aos_numeros_do_motor(dossie_do, tmp_path):
    dossie = dossie_do("tributario")
    _, esperados = xlsx.montar(dossie)
    wb = _recalcular(xlsx.gerar(dossie), tmp_path)
    _conferir_com_o_motor(wb, esperados)
    resumo = wb["Resumo"]
    assert [round(float(resumo[f"B{n}"].value), 2) for n in range(5, 9)] == [42715.00, 45347.40, 2632.40, 31588.80]
    assert round(float(resumo["B10"].value), 4) == 0.0865 and round(float(resumo["B11"].value), 4) == 0.1481


# ================================================================== telas do dossiê e da entrega


@pytest.mark.parametrize(
    ("sufixo", "titulo", "cartoes"),
    [
        ("6x1", "Dossiê de revisão 6x1", ("R$ 8.543,00", "R$ 102.516,00", "Trabalhadores a acrescentar", "R$ 51.258,00")),
        ("tributario", "Dossiê de revisão tributária", ("R$ 2.632,40", "R$ 31.588,80", "Carga tributária efetiva depois", "14,81%", "R$ 45.347,40")),
    ],
)
def test_tela_do_dossie_e_aprovacao_gera_o_pacote(navegador, db, caso_do, ate_a_revisao, sufixo, titulo, cartoes):
    caso = ate_a_revisao(caso_do(sufixo))
    n = navegador("analista")
    tela = n.get(f"/casos/{caso.id}/dossie").text
    for trecho in (titulo, *cartoes, "27/02/2027", "Aprovado"):
        assert trecho in tela, trecho
    assert "Retroativo" not in tela and "Dossiê de repactuação" not in tela
    minuta = n.get(f"/casos/{caso.id}/minuta/{pacote.NOME_RESUMO}")
    assert minuta.status_code == 200 and "MINUTA" in _paginas(minuta.content)[0]
    resposta = n.post(f"/casos/{caso.id}/aprovar", {"senha": SENHA, "chance": "media", "observacao": "Exemplo conferido."})
    assert resposta.headers["location"] == f"/casos/{caso.id}/dossie#entrega"
    db.expire_all()
    assert caso.status is S.ENTREGUE
    entrega = db.scalar(select(producao.Entrega).where(producao.Entrega.caso_id == caso.id))
    with zipfile.ZipFile(io.BytesIO(n.get(f"/entregas/{entrega.id}/pacote.zip").content)) as z:
        assert z.namelist() == ["01_Dossie_Protocolo.pdf", "02_Planilha_Custos.xlsx", "03_Requerimento.docx", "04_Resumo_Diretoria.pdf", "LEIA-ME.txt"]
        paginas = _paginas(z.read("01_Dossie_Protocolo.pdf"))
    assert all("MINUTA" not in p for p in paginas) and "CRC-AP 001234/O" in " ".join(paginas) and titulo.upper() in paginas[0].upper()
