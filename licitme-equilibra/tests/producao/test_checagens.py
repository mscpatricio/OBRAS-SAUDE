"""Checagens determinísticas da auditoria (código puro, sem IA).

Somas, valores que casam com o motor, normas da base, prazo, anexos, impedimento. Qualquer
bloqueante reprova e o caso não chega à revisão humana."""

from __future__ import annotations

import copy
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.auditor import checagens
from app.db.models import Impedimento, Norma
from app.dominio.enums import StatusDocumento, TipoDocumento, TipoTexto
from app.servicos import calculo as servico_calculo
from app.servicos import producao
from app.servicos.calculo import TEXTOS_PADRAO
from tests.producao import apoio

T = TipoTexto


def _titulos(achados, gravidade=checagens.BLOQUEANTE) -> list[str]:
    return [a["titulo"] for a in achados if a["gravidade"] == gravidade]


def test_caso_do_exemplo_passa_sem_achado(db, caso_redigido):
    assert producao.checar_agora(db, caso_redigido, apoio.HOJE) == []


# ------------------------------------------------------------------ textos e números


@pytest.mark.parametrize("tipo", list(TEXTOS_PADRAO))
def test_numero_digitado_em_qualquer_texto_reprova(db, caso_redigido, analista, tipo):
    """O aceite da fase: adulterar um número no texto faz a auditoria reprovar."""
    original = producao.textos_atuais(db, caso_redigido)[tipo].conteudo_md
    adulterado = original.replace("{{acrescimo_mensal}}", "R$ 3.943,20", 1)
    assert adulterado != original
    producao.salvar_texto(db, caso_redigido, tipo, adulterado, analista, apoio.HOJE)
    achados = producao.checar_agora(db, caso_redigido, apoio.HOJE)
    assert checagens.reprovado(achados)
    assert any(a["codigo"] == "textos" and "Número escrito fora de marcador" in a["titulo"] and "3.943,20" in a["titulo"] for a in achados)


def test_texto_faltando_reprova(db, caso_calculado, analista):
    apoio.cadastrar_normas(db)
    servico_calculo.concluir_calculo(db, caso_calculado, analista, apoio.HOJE)
    faltas = _titulos(producao.checar_agora(db, caso_calculado, apoio.HOJE))
    assert faltas == ["Falta o texto: Nota técnica.", "Falta o texto: Requerimento.", "Falta o texto: Resumo para a diretoria."]


# ------------------------------------------------------------------ normas


def test_norma_fora_da_base_nao_conferida_ou_fora_de_vigencia_reprova(db, caso_redigido, analista):
    requerimento = producao.textos_atuais(db, caso_redigido)[T.REQUERIMENTO].conteudo_md
    producao.salvar_texto(
        db, caso_redigido, T.REQUERIMENTO, requerimento.replace("{{norma:CF-ART-37-XXI}}", "{{norma:L8666-ART-65}}"), analista, apoio.HOJE
    )
    normas = {n.codigo: n for n in db.scalars(select(Norma))}
    normas["L14133-ART-135"].conferido_em = None
    normas["L14133-ART-131-PU"].vigente_ate = date(2026, 12, 10)
    db.commit()
    faltas = _titulos(producao.checar_agora(db, caso_redigido, apoio.HOJE))
    assert "Norma fora da base curada — Requerimento: {{norma:L8666-ART-65}}." in faltas
    assert "Norma ainda não conferida na fonte oficial — Nota técnica: {{norma:L14133-ART-135}}." in faltas
    assert "Norma fora de vigência na data de hoje — Requerimento: {{norma:L14133-ART-131-PU}}." in faltas
    assert not any("Norma fora da lista permitida" in f for f in faltas)  # sem achado em dobro


# ------------------------------------------------------------------ prazo


def test_dias_uteis_nao_contam_fim_de_semana():
    sexta = date(2026, 12, 11)
    assert checagens.dias_uteis_ate(sexta, sexta) == 0
    assert checagens.dias_uteis_ate(sexta, date(2026, 12, 14)) == 1  # sábado e domingo não contam
    assert checagens.dias_uteis_ate(sexta, date(2026, 12, 18)) == 5


@pytest.mark.parametrize(
    ("hoje", "gravidade", "trecho"),
    [
        (date(2027, 2, 19), None, ""),  # 5 dias úteis até 27/02 (sábado): sem alerta
        (date(2027, 2, 22), checagens.ALERTA, "ALERTA VERMELHO: restam 4 dia(s) útil(eis)"),
        (date(2027, 2, 27), checagens.ALERTA, "restam 0 dia(s)"),
        (date(2027, 2, 28), checagens.BLOQUEANTE, "Data-limite de protocolo vencida em 27/02/2027."),
    ],
)
def test_prazo_alerta_vermelho_e_bloqueio(db, caso_redigido, hoje, gravidade, trecho):
    do_prazo = [a for a in producao.checar_agora(db, caso_redigido, hoje) if a["codigo"] == "prazo"]
    if gravidade is None:
        assert do_prazo == []
    else:
        assert len(do_prazo) == 1 and do_prazo[0]["gravidade"] == gravidade and trecho in do_prazo[0]["titulo"]


def test_caso_sem_data_limite_reprova(db, caso_redigido):
    caso_redigido.data_limite_protocolo = None
    db.commit()
    assert "O caso não tem data-limite de protocolo." in _titulos(producao.checar_agora(db, caso_redigido, apoio.HOJE))


# ------------------------------------------------------------------ cálculo


def test_resultado_gravado_adulterado_reprova(db, caso_redigido):
    calculo = servico_calculo.ultimo_calculo(db, caso_redigido)
    saida = copy.deepcopy(calculo.saida_json)
    saida["resumo"]["acrescimo_mensal"] = "9999.99"
    calculo.saida_json = saida
    db.commit()
    achados = producao.checar_agora(db, caso_redigido, apoio.HOJE)
    achado = next(a for a in achados if "difere do que o motor produz" in a["titulo"])
    assert achado["gravidade"] == checagens.BLOQUEANTE and "resumo" in achado["detalhe"]


def test_calculo_de_outra_versao_do_motor_ou_que_nao_refaz_reprova(db, caso_redigido):
    calculo = servico_calculo.ultimo_calculo(db, caso_redigido)
    calculo.versao_motor = "0.1.0"
    db.commit()
    assert any("motor 0.1.0" in t for t in _titulos(producao.checar_agora(db, caso_redigido, apoio.HOJE)))
    calculo.entrada_json = {**calculo.entrada_json, "motor": {}}
    db.commit()
    assert "O cálculo gravado não pôde ser refeito pelo motor." in _titulos(producao.checar_agora(db, caso_redigido, apoio.HOJE))


def test_campo_alterado_depois_do_calculo_reprova(db, caso_redigido):
    planilha = servico_calculo.ler_documentos(caso_redigido).planilha
    next(c for c in planilha.campos if c.campo.endswith(".quantidade")).valor = "11"
    db.commit()
    assert "Os documentos mudaram depois do cálculo: calcule de novo." in _titulos(producao.checar_agora(db, caso_redigido, apoio.HOJE))


def test_valor_do_cadastro_diferente_da_planilha_e_alerta(db, caso_redigido):
    caso_redigido.contrato.valor_mensal = Decimal("40000.00")
    db.commit()
    achados = producao.checar_agora(db, caso_redigido, apoio.HOJE)
    assert not checagens.reprovado(achados)
    assert any("difere do total da planilha" in t for t in _titulos(achados, checagens.ALERTA))


# ------------------------------------------------------------------ anexos e impedimento


def test_anexo_obrigatorio_faltando_ou_excluido_reprova(db, caso_redigido):
    docs = {d.tipo: d for d in caso_redigido.documentos}
    docs[TipoDocumento.CCT].status = StatusDocumento.EXTRAIDO
    docs[TipoDocumento.CONTRATO].excluido_em = docs[TipoDocumento.CONTRATO].criado_em
    db.commit()
    faltas = _titulos(producao.checar_agora(db, caso_redigido, apoio.HOJE))
    assert f"Anexo obrigatório faltando: {TipoDocumento.CCT.rotulo}." in faltas
    assert any("já foi excluído (LGPD)" in f for f in faltas)


def test_cct_sem_registro_no_mediador_e_alerta_e_o_marcador_fica_sem_valor(db, caso_redigido):
    cct = next(d for d in caso_redigido.documentos if d.tipo is TipoDocumento.CCT)
    next(c for c in cct.campos if c.campo == "registro_mediador").valor = None
    db.commit()
    achados = producao.checar_agora(db, caso_redigido, apoio.HOJE)
    assert "A CCT não traz o número de registro no Mediador (MTE)." in _titulos(achados, checagens.ALERTA)
    # os textos que citam o registro passam a ter marcador sem valor: aí é bloqueio
    assert any("Marcador sem valor: {{cct_registro_mediador}}" in t for t in _titulos(achados))


def test_impedimento_ativo_reprova(db, caso_redigido):
    db.add(Impedimento(membro_equipe="Fulano de Tal", orgao_id=caso_redigido.contrato.orgao_id, motivo="Cônjuge é servidor", inicio=apoio.HOJE))
    db.commit()
    faltas = _titulos(producao.checar_agora(db, caso_redigido, apoio.HOJE))
    assert any(f.startswith("Impedimento de conflito de interesse ativo: Secretaria de Estado da Saúde do Amapá") for f in faltas)
