"""Marcadores e redator — regras 1 e 2: a IA não escreve número nem norma.

O texto é um modelo com marcadores; o valor de cada marcador sai do motor (ou de campo
validado, ou do cadastro) e o dispositivo de cada norma sai da base curada. A mesma
conferência vale para o que a IA devolve e para o que o analista edita."""

from __future__ import annotations

import json

import pytest

from app.dominio.enums import TipoTexto
from app.ia.cliente import ErroIA
from app.redator import marcadores as mk
from app.redator import redator
from app.servicos import producao
from tests.conftest import FIXTURES
from app.servicos.calculo import TEXTOS_PADRAO
from tests.producao import apoio

T = TipoTexto


def _fixo(tipo: TipoTexto) -> str:
    return json.loads((FIXTURES / "respostas_ia" / f"redator.{tipo.value}.json").read_text("utf-8"))["markdown"]


@pytest.fixture
def base(db, caso_calculado):
    apoio.cadastrar_normas(db)
    return producao.base_do_caso(db, caso_calculado, apoio.HOJE)


def test_marcadores_do_exemplo_saem_do_motor_com_origem(base):
    m = base.marcadores
    assert m["acrescimo_mensal"].valor == "R$ 3.043,20" and m["acrescimo_mensal"].do_motor
    assert m["acrescimo_anual"].valor == "R$ 36.518,40"
    assert m["percentual_repactuacao"].valor == "7,12%"
    assert m["valor_mensal_atual"].valor == "R$ 42.715,00" and m["valor_mensal_novo"].valor == "R$ 45.758,20"
    assert m["data_base_cct"].valor == "01/01/2027" and m["data_limite_protocolo"].valor == "27/02/2027"
    assert m["posto_1_quantidade"].valor == "10" and m["posto_1_custo_novo"].valor == "R$ 4.575,82"
    assert m["alteracao_1_rubrica"].valor == "Salário-base" and m["alteracao_1_valor_novo"].valor == "R$ 1.720,00"
    assert m["contrato_numero"].valor == "012/2026-SESA" and not m["contrato_numero"].do_motor
    assert all(x.origem for x in m.values())
    assert m["acrescimo_mensal"].origem == "memória de cálculo: ACRESCIMO_MENSAL"
    assert "cct.pdf" in m["cct_registro_mediador"].origem


def test_substituir_troca_marcadores_e_normas_e_recusa_o_que_nao_conhece(base):
    texto = "Acréscimo de {{acrescimo_mensal}}, conforme {{ norma:L14133-ART-135 }}."
    assert mk.substituir(texto, base.marcadores, base.normas) == "Acréscimo de R$ 3.043,20, conforme Lei nº 14.133/2021, art. 135."
    assert mk.usados(texto) == ["acrescimo_mensal", "norma:L14133-ART-135"] and mk.normas_citadas(texto) == ["L14133-ART-135"]
    for ruim, mensagem in (
        ("{{inventado}}", "Marcador desconhecido"),
        ("{{norma:L8666-ART-65}}", "Norma fora da lista permitida"),
    ):
        with pytest.raises(mk.ErroDeMarcador, match=mensagem):
            mk.substituir(ruim, base.marcadores, base.normas)
    sem_valor = {**base.marcadores, "cct_registro_mediador": mk.Marcador("cct_registro_mediador", None, "Registro", "cct")}
    with pytest.raises(mk.ErroDeMarcador, match="Marcador sem valor"):
        mk.substituir("{{cct_registro_mediador}}", sem_valor, base.normas)


def test_valor_de_marcador_nao_vira_formatacao(base):
    perigoso = {**base.marcadores, "contrato_objeto": mk.Marcador("contrato_objeto", "Limpeza *urgente* <b>#1</b> [x](y)", "Objeto", "cadastro")}
    final = mk.substituir("{{contrato_objeto}}", perigoso, base.normas, mk.escapar_markdown)
    assert final == r"Limpeza \*urgente\* \<b\>\#1\</b\> \[x\](y)"


@pytest.mark.parametrize("tipo", list(TEXTOS_PADRAO))
def test_textos_fixos_da_ia_simulada_passam_na_conferencia(base, tipo):
    assert redator.validar_texto(tipo, _fixo(tipo), base.marcadores, base.normas) == []


@pytest.mark.parametrize(
    ("tipo", "troca", "problema"),
    [
        (T.REQUERIMENTO, ("{{acrescimo_mensal}}", "R$ 3.043,20"), "Número escrito fora de marcador"),
        (T.REQUERIMENTO, ("{{norma:L14133-ART-135}}", "art. 135 da Lei 14.133"), "Número escrito fora de marcador"),
        (T.REQUERIMENTO, ("{{norma:L14133-ART-135}}", "{{norma:L8666-ART-65}}"), "Norma fora da lista permitida"),
        (T.REQUERIMENTO, ("{{retroativo}}", "{{retroativo_total}}"), "Marcador desconhecido"),
        (T.REQUERIMENTO, ("{{acrescimo_mensal}}", "{{acrescimo_anual}}"), "Pedido genérico"),
        (T.REQUERIMENTO, ("e antes da prorrogação", "do contrato"), "antes da prorrogação"),
        (T.REQUERIMENTO, ("Nestes termos", "<script>x</script> Nestes termos"), "HTML"),
        (T.REQUERIMENTO, ("Nestes termos", "[clique](https://exemplo.invalid) Nestes termos"), "imagens nem links"),
        (T.REQUERIMENTO, ("{{retroativo}}", "{{ retroativo }"), "Número escrito fora de marcador"),
        (T.NOTA_TECNICA, ("## Metodologia", "## Como foi feito"), "Faltam seções na nota técnica: Metodologia"),
        (T.RESUMO, ("Estamos pedindo", "Estamos pedindo " + "muito " * 300), "não cabe em uma página"),
    ],
)
def test_conferencia_do_texto_aponta_cada_problema(base, tipo, troca, problema):
    texto = _fixo(tipo)
    assert troca[0] in texto
    problemas = redator.validar_texto(tipo, texto.replace(*troca), base.marcadores, base.normas)
    assert any(problema in p for p in problemas), problemas


def test_nota_tecnica_exige_secoes_na_ordem_e_ao_menos_uma_norma(base):
    nota = _fixo(T.NOTA_TECNICA)
    trocada = nota.replace("## Fatos", "## X").replace("## Objeto", "## Fatos").replace("## X", "## Objeto")
    assert any("fora de ordem" in p for p in redator.validar_texto(T.NOTA_TECNICA, trocada, base.marcadores, base.normas))
    sem_norma = mk.PADRAO.sub(lambda a: "a lei" if a.group(1).startswith("norma:") else a.group(0), nota)
    assert any("não cita nenhuma norma" in p for p in redator.validar_texto(T.NOTA_TECNICA, sem_norma, base.marcadores, base.normas))
    assert redator.validar_texto(T.RESUMO, "   ", base.marcadores, base.normas) == ["Texto vazio."]


def test_marcador_sem_valor_reprova_o_texto(base):
    sem_registro = {**base.marcadores, "cct_registro_mediador": mk.Marcador("cct_registro_mediador", None, "Registro no Mediador", "cct")}
    problemas = redator.validar_texto(T.REQUERIMENTO, _fixo(T.REQUERIMENTO), sem_registro, base.normas)
    assert problemas == ["Marcador sem valor: {{cct_registro_mediador}} (Registro no Mediador)."]


# ------------------------------------------------------------------ a chamada à IA


def _contexto(db, caso, base) -> redator.Contexto:
    return redator.Contexto(base.marcadores, base.normas, producao.fatos_do_caso(caso, base.calculo), caso.produto.rotulo)


def test_o_pedido_a_ia_leva_so_a_lista_permitida_e_nenhum_dado_pessoal(db, caso_calculado, base):
    ia = apoio.IAFalsa(json.dumps({"markdown": _fixo(T.RESUMO)}))
    texto, prompt_hash = redator.redigir(ia, "modelo-x", T.RESUMO, _contexto(db, caso_calculado, base))
    assert texto == _fixo(T.RESUMO).strip() and len(prompt_hash) == 64
    pedido = ia.pedidos[0]
    assert pedido["modelo"] == "modelo-x" and pedido["referencia"] == "redator:resumo"
    mensagem = pedido["mensagem"]
    for codigo, dispositivo in apoio.NORMAS_DE_TESTE:
        assert f"{{{{norma:{codigo}}}}} — {dispositivo}" in mensagem
    assert "{{acrescimo_mensal}}" in mensagem and "contrato.pdf, p. " in mensagem
    assert "folha" not in mensagem.lower() and "cpf" not in mensagem.lower()
    sistema = pedido["sistema"].lower()
    assert "marcador" in sistema and "norma" in sistema


def test_fatos_do_caso_vem_so_de_documentos_validados_do_calculo(db, caso_calculado, base):
    fatos = producao.fatos_do_caso(caso_calculado, base.calculo)
    assert len(fatos) > 20
    assert all(f.split(" — ")[0].split(",")[0] in ("contrato.pdf", "planilha_proposta.pdf", "cct.pdf") for f in fatos)


def test_resposta_invalida_ganha_uma_segunda_chance_com_os_problemas(db, caso_calculado, base):
    ruim = _fixo(T.RESUMO).replace("{{acrescimo_mensal}}", "R$ 3.043,20")
    ia = apoio.IAFalsa(json.dumps({"markdown": ruim}), json.dumps({"markdown": _fixo(T.RESUMO)}))
    texto, _ = redator.redigir(ia, "m", T.RESUMO, _contexto(db, caso_calculado, base))
    assert "{{acrescimo_mensal}}" in texto and len(ia.pedidos) == 2
    assert "RECUSADA" in ia.pedidos[1]["mensagem"] and "Número escrito fora de marcador" in ia.pedidos[1]["mensagem"]


def test_duas_respostas_invalidas_viram_erro_e_nada_e_aproveitado(db, caso_calculado, base):
    ia = apoio.IAFalsa(json.dumps({"markdown": "O acréscimo é de R$ 3.043,20."}))
    with pytest.raises(ErroIA, match="não entregou um texto válido em 2 tentativas"):
        redator.redigir(ia, "m", T.RESUMO, _contexto(db, caso_calculado, base))
    with pytest.raises(ErroIA, match="JSON fora do formato"):
        redator.redigir(apoio.IAFalsa('{"texto": "x"}'), "m", T.RESUMO, _contexto(db, caso_calculado, base))


def test_sem_norma_conferida_o_redator_nem_chama_a_ia(db, caso_calculado):
    base = producao.base_do_caso(db, caso_calculado, apoio.HOJE)  # nenhuma norma cadastrada
    ia = apoio.IAFalsa("{}")
    with pytest.raises(ErroIA, match="Não há norma conferida"):
        redator.redigir(ia, "m", T.RESUMO, _contexto(db, caso_calculado, base))
    assert ia.pedidos == []
