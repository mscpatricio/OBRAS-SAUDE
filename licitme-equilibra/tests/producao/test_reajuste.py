"""P5 · Reajuste Expresso em produção: cálculo por índice, ofício de requerimento e minuta de
apostilamento — do contrato validado ao pacote aprovado.

As regras são as dos outros produtos: o número só sai do motor (regra 2.5), o número-índice só
da base curada conferida, a norma só da lista permitida, e a planilha entregue tem fórmulas
que o LibreOffice recalcula e que têm de chegar aos números do motor.

EXEMPLO FICTÍCIO (não é a série do IBGE): índice de 10/2025 = 7.000,00 e de 10/2026 =
7.350,00 → fator 1,05. Contrato de R$ 42.715,00 por mês → R$ 44.850,75; acréscimo de
R$ 2.135,75 por mês e R$ 25.629,00 por ano; efeitos em 10/11/2026 e apostilamento provável em
10/01/2027 → 2 meses → retroativo de R$ 4.271,50."""

from __future__ import annotations

import copy
import io
import json
import shutil
import subprocess
import zipfile
from datetime import date
from decimal import Decimal

import pytest
from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader
from sqlalchemy import select

from app.base_curada import indices as base_indices
from app.db.models import Aprovacao, Auditoria, Calculo, Entrega, Indice, Norma, Texto
from app.dominio.enums import NomeIndice, Produto, ResultadoAuditoria, StatusCaso, TipoAuditoria, TipoDocumento, TipoTexto
from app.entregaveis import docx as gerador_docx
from app.entregaveis import pacote, pdf, xlsx
from app.entregaveis.dossie import montar_dossie
from app.motor.base import TipoOrigem
from app.redator import marcadores as mk
from app.redator import redator
from app.servicos import calculo as servico_calculo
from app.servicos import producao
from app.servicos.calculo import ErroDeCalculoDoCaso
from app.servicos.calculo_reajuste import REAJUSTE, nome_do_indice, texto_da_conferencia
from app.servicos.casos import ErroDeCaso, abrir_caso
from tests.conftest import FIXTURES, SENHA
from tests.producao import apoio

D = Decimal
T = TipoTexto
S = StatusCaso
SOFFICE = shutil.which("soffice") or shutil.which("libreoffice")
NORMAS = apoio.NORMAS_DE_TESTE + apoio.NORMAS_DO_REAJUSTE
TEXTOS = (T.NOTA_TECNICA, T.REQUERIMENTO, T.RESUMO, T.APOSTILAMENTO)
ARQUIVOS = ["01_Dossie_Protocolo.pdf", "02_Planilha_Custos.xlsx", "03_Requerimento.docx", "04_Resumo_Diretoria.pdf", "05_Minuta_Apostilamento.docx"]


def _fixo(tipo: TipoTexto) -> str:
    return json.loads((FIXTURES / "respostas_ia" / f"redator.reajuste.{tipo.value}.json").read_text("utf-8"))["markdown"]


def _paginas(conteudo: bytes) -> list[str]:
    return [" ".join((pagina.extract_text() or "").split()) for pagina in PdfReader(io.BytesIO(conteudo)).pages]


def _ler(caso):
    return servico_calculo.ler_documentos(caso)


def _calcular(db, caso, analista, **trocas):
    p = apoio.parametros_reajuste(_ler(caso)) | trocas
    return servico_calculo.calcular(db, caso, p, analista, apoio.HOJE)


@pytest.fixture
def base(db, caso_reajuste_calculado):
    apoio.cadastrar_normas(db, normas=NORMAS)
    return producao.base_do_caso(db, caso_reajuste_calculado, apoio.HOJE)


@pytest.fixture
def dossie(db, caso_reajuste_calculado, ate_a_revisao, cofre):
    def _dossie(**opcoes):
        caso = ate_a_revisao(caso_reajuste_calculado)
        b = producao.base_do_caso(db, caso, apoio.HOJE)
        return montar_dossie(caso, b.calculo, producao.textos_atuais(db, caso), b.normas, cofre, apoio.HOJE, **opcoes)

    return _dossie


# ================================================================== leitura e proposta da tela


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("IPCA", NomeIndice.IPCA),
        ("Índice Nacional de Preços ao Consumidor Amplo (IPCA), do IBGE", NomeIndice.IPCA),
        ("igp-m/FGV", NomeIndice.IGPM),
        ("INPC-IBGE", NomeIndice.INPC),
        ("IPCA ou, na falta dele, o INPC", None),  # dois índices: sem palpite
        ("índice setorial a definir", None),
        (None, None),
    ],
)
def test_indice_escrito_no_contrato_e_reconhecido_sem_palpite(texto, esperado):
    assert nome_do_indice(texto) is esperado


def test_o_modulo_do_p5_e_o_reajuste_com_quatro_textos(db, caso_reajuste_calculando):
    modulo = servico_calculo.modulo_do_produto(Produto.P5)
    assert modulo is REAJUSTE and (modulo.nome, modulo.sufixo, modulo.titulo) == ("reajuste", "reajuste", "Dossiê de reajuste")
    assert modulo.tipos_de_texto == TEXTOS and modulo.anexos_obrigatorios == (TipoDocumento.CONTRATO,)
    assert servico_calculo.tipos_de_texto(caso_reajuste_calculando) == TEXTOS
    # os outros produtos continuam com três textos e quatro arquivos
    for produto in (Produto.P2, Produto.P3, Produto.P4):
        tipos = servico_calculo.modulo_do_produto(produto).tipos_de_texto
        assert tipos == (T.NOTA_TECNICA, T.REQUERIMENTO, T.RESUMO)
        assert pacote.nomes_dos_tipos(tipos) == ARQUIVOS[:4]
    assert pacote.nomes_dos_tipos(TEXTOS) == ARQUIVOS


def test_a_tela_propoe_valor_indice_data_base_meses_e_inicio_dos_efeitos(caso_reajuste_calculando):
    leitura = _ler(caso_reajuste_calculando)
    assert leitura.valor_mensal.valor == "42715.00" and leitura.data_orcamento.valor == "2025-11-10"
    assert leitura.indice_sugerido is NomeIndice.IPCA and leitura.indices == [NomeIndice.IPCA]
    assert leitura.competencias(NomeIndice.IPCA) == [date(2025, 10, 1), date(2026, 10, 1)]
    assert servico_calculo.parametros_propostos(leitura) == {
        "valor_fonte": "contrato", "valor_informado": None, "valor_descricao": "", "indice": "IPCA",
        "data_base_fonte": "contrato", "data_base_data": None, "data_base_descricao": "",
        # mês anterior à data-base e o mesmo mês doze meses depois: a convenção da Gestão Contínua
        "competencia_inicial": "2025-10", "competencia_final": "2026-10",
        "inicio_dos_efeitos": "2026-11-10", "data_provavel_aditivo": None,
    }  # fmt: skip


def test_sem_contrato_validado_o_calculo_nao_e_montado(db, config, cliente, novo_orgao, analista):
    caso = abrir_caso(
        db, cliente=cliente, contrato=apoio.criar_contrato(db, cliente, novo_orgao), produto=Produto.P5, analista=analista, usuario=analista, hoje=apoio.HOJE
    )
    with pytest.raises(ErroDeCaso, match="[Cc]ontrato"):
        _ler(caso)


# ================================================================== cálculo


def test_calculo_do_exemplo_sai_do_motor_com_a_origem_de_cada_numero(db, caso_reajuste_calculado):
    caso = caso_reajuste_calculado
    calculo = servico_calculo.ultimo_calculo(db, caso)
    assert calculo.modulo == "reajuste" and set(calculo.entrada_json["documentos"]) == {"contrato"}
    r = servico_calculo.refazer(calculo)
    assert (r.indice, r.competencia_inicial, r.competencia_final, r.meses_de_variacao) == (NomeIndice.IPCA, date(2025, 10, 1), date(2026, 10, 1), 12)
    assert (r.fator, r.variacao_percentual) == (D("1.05"), D("5.00"))
    assert (r.valor_atual, r.valor_novo, r.acrescimo_mensal, r.acrescimo_anual) == (D("42715.00"), D("44850.75"), D("2135.75"), D("25629.00"))
    assert (r.data_base, r.data_minima_dos_efeitos, r.anualidade_cumprida) == (date(2025, 11, 10), date(2026, 11, 10), True)
    assert (r.inicio_dos_efeitos, r.data_provavel_aditivo, r.meses_retroativos, r.retroativo) == (date(2026, 11, 10), date(2027, 1, 10), D(2), D("4271.50"))
    assert r.alertas == () and calculo.saida_json["conferencia"] == []
    assert (caso.valor_pedido_mensal, caso.valor_pedido_anual) == (D("2135.75"), D("25629.00"))

    origem = {linha.codigo: linha.origem for linha in r.memoria}
    assert origem["VALOR_ATUAL"].tipo is TipoOrigem.DOCUMENTO and "contrato.pdf" in origem["VALOR_ATUAL"].descrever()
    assert origem["DATA_BASE"].tipo is TipoOrigem.DOCUMENTO
    for codigo, mes in (("INDICE_INICIAL", "10/2025"), ("INDICE_FINAL", "10/2026")):
        texto = origem[codigo].descrever()
        assert origem[codigo].tipo is TipoOrigem.BASE_CURADA
        assert f"IPCA de {mes}" in texto and apoio.FONTE_FICTICIA in texto and "11/12/2026" in texto
    assert origem["RETRO_INICIO"].tipo is TipoOrigem.PREMISSA and origem["RETRO_FIM"].tipo is TipoOrigem.PREMISSA
    assert origem["VALOR_NOVO"].tipo is TipoOrigem.FORMULA
    assert servico_calculo.pendencias_do_calculo(calculo, _ler(caso)) == []


@pytest.mark.parametrize(
    ("trocas", "mensagem"),
    [
        ({"indice": ""}, "Escolha o índice do reajuste."),
        ({"competencia_inicial": None}, "Informe a competência do índice inicial."),
        ({"competencia_final": "2026-09"}, "Não há número-índice conferido do IPCA de 09/2026"),
        ({"indice": "INPC"}, "Não há número-índice conferido do INPC de 10/2025"),
        ({"inicio_dos_efeitos": None}, "Informe a data de início dos efeitos do reajuste."),
        ({"data_provavel_aditivo": None}, "Informe a data provável do apostilamento."),
        ({"data_provavel_aditivo": "2026-12-10"}, "A data provável do apostilamento não pode estar no passado."),
        ({"valor_fonte": "premissa", "valor_informado": "45000.00", "valor_descricao": "aditivo"}, "Informe o valor mensal vigente e de onde ele vem"),
        ({"data_base_fonte": "premissa", "data_base_data": None, "data_base_descricao": "Cláusula sétima"}, "Informe a data-base do reajuste e de onde ela vem"),
        ({"competencia_inicial": "2026-10", "competencia_final": "2025-10"}, "A competência do índice final deve ser posterior à do inicial."),
    ],
)
def test_parametro_faltando_ou_sem_base_para_o_calculo(db, caso_reajuste_calculando, analista, trocas, mensagem):
    with pytest.raises(ErroDeCalculoDoCaso, match=mensagem.replace(".", r"\.")):
        _calcular(db, caso_reajuste_calculando, analista, **trocas)
    assert db.scalars(select(Calculo)).all() == []


def test_numero_indice_cadastrado_e_nao_conferido_nao_entra_na_conta(db, caso_reajuste_calculando, analista):
    apoio.cadastrar_indices(db, analista, indices=((date(2026, 11, 1), "7400.00"),), conferir=False)
    leitura = _ler(caso_reajuste_calculando)
    assert len(leitura.aguardando) == 1 and date(2026, 11, 1) not in leitura.competencias(NomeIndice.IPCA)
    with pytest.raises(ErroDeCalculoDoCaso, match="Ele está cadastrado, aguardando conferência"):
        _calcular(db, caso_reajuste_calculando, analista, competencia_final="2026-11")


def test_valor_vigente_e_data_base_informados_pelo_analista_viram_premissa_com_a_fonte(db, caso_reajuste_calculando, analista):
    calculo = _calcular(
        db, caso_reajuste_calculando, analista,
        valor_fonte="premissa", valor_informado="43000.00", valor_descricao="Primeiro termo de apostilamento, de 15/12/2025",
        data_base_fonte="premissa", data_base_data="2025-10-01", data_base_descricao="Cláusula sétima do contrato", inicio_dos_efeitos="2026-10-01",
    )  # fmt: skip
    r = servico_calculo.refazer(calculo)
    assert (r.valor_atual, r.valor_novo, r.acrescimo_mensal) == (D("43000.00"), D("45150.00"), D("2150.00"))
    assert (r.data_base, r.data_minima_dos_efeitos) == (date(2025, 10, 1), date(2026, 10, 1))
    origem = {linha.codigo: linha.origem for linha in r.memoria}
    assert origem["VALOR_ATUAL"].tipo is TipoOrigem.PREMISSA and "Primeiro termo de apostilamento, de 15/12/2025" in origem["VALOR_ATUAL"].descrever()
    assert origem["DATA_BASE"].tipo is TipoOrigem.PREMISSA and "Cláusula sétima do contrato" in origem["DATA_BASE"].descrever()
    # valor sem documento do caso: ponto de atenção para o analista e alerta na auditoria
    assert calculo.saida_json["conferencia"] == [{"tipo": "valor_sem_documento"}]
    assert "junte o termo" in texto_da_conferencia(calculo.saida_json["conferencia"][0])


def test_indice_diferente_do_contrato_e_do_cadastro_e_ponto_de_atencao(db, caso_reajuste_calculando, analista):
    caso = caso_reajuste_calculando
    caso.contrato.indice_reajuste = NomeIndice.IPCA
    db.commit()
    apoio.cadastrar_indices(db, analista, nome=NomeIndice.INPC)
    calculo = _calcular(db, caso, analista, indice="INPC")
    assert calculo.saida_json["conferencia"] == [
        {"tipo": "indice_do_contrato", "contrato": "IPCA", "usado": "INPC"},
        {"tipo": "indice_do_cadastro", "cadastro": "IPCA", "usado": "INPC"},
    ]
    assert texto_da_conferencia(calculo.saida_json["conferencia"][0]) == "O contrato validado indica o índice IPCA, mas o cálculo usou INPC."
    assert servico_calculo.pendencias_do_calculo(calculo, _ler(caso)) == []  # alerta, não bloqueio


def test_anualidade_nao_cumprida_impede_concluir_o_calculo(db, caso_reajuste_calculando, analista):
    caso = caso_reajuste_calculando
    calculo = _calcular(db, caso, analista, inicio_dos_efeitos="2026-11-01")
    assert calculo.saida_json["resumo"]["anualidade_cumprida"] is False
    faltas = servico_calculo.pendencias_do_calculo(calculo, _ler(caso))
    assert len(faltas) == 1 and "Anualidade não cumprida" in faltas[0] and "01/11/2026" in faltas[0] and "10/11/2026" in faltas[0]
    with pytest.raises(ErroDeCaso, match="Anualidade não cumprida"):
        servico_calculo.concluir_calculo(db, caso, analista, apoio.HOJE)
    assert caso.status is S.CALCULANDO


def test_indice_que_nao_subiu_nao_gera_pedido(db, caso_reajuste_calculando, analista):
    caso = caso_reajuste_calculando
    apoio.cadastrar_indices(db, analista, indices=((date(2026, 9, 1), "6900.00"),))
    calculo = _calcular(db, caso, analista, competencia_final="2026-09")
    assert D(calculo.saida_json["resumo"]["acrescimo_mensal"]) < 0
    faltas = servico_calculo.pendencias_do_calculo(calculo, _ler(caso))
    assert any("não há reajuste a pedir" in f for f in faltas)


def test_variacao_de_menos_de_doze_meses_e_alerta_do_motor(db, caso_reajuste_calculando, analista):
    apoio.cadastrar_indices(db, analista, indices=((date(2026, 1, 1), "7100.00"),))
    calculo = _calcular(db, caso_reajuste_calculando, analista, competencia_inicial="2026-01")
    assert calculo.saida_json["alertas"] == ["A variação do índice cobre 9 meses, menos que os 12 da anualidade."]


def test_indice_alterado_ou_desconferido_depois_do_calculo_exige_calcular_de_novo(db, caso_reajuste_calculado, analista):
    caso = caso_reajuste_calculado
    calculo = servico_calculo.ultimo_calculo(db, caso)
    # um mês novo na série não invalida o cálculo já feito
    apoio.cadastrar_indices(db, analista, indices=((date(2026, 11, 1), "7400.00"),))
    assert servico_calculo.pendencias_do_calculo(calculo, _ler(caso)) == []
    # o número usado mudou (e voltou a aguardar conferência): o cálculo fica vencido
    final = db.scalar(select(Indice).where(Indice.competencia == date(2026, 10, 1)))
    base_indices.salvar_indice(db, final, nome=NomeIndice.IPCA, competencia=final.competencia, numero=D("7360.00"), fonte=apoio.FONTE_FICTICIA, usuario=analista)
    mensagem = "Os números-índice usados mudaram na base curada depois do cálculo (ou não estão mais conferidos): calcule de novo."
    assert servico_calculo.pendencias_do_calculo(calculo, _ler(caso)) == [mensagem]
    # conferido de novo com outro número, continua vencido; com o número original e a mesma data, volta a valer
    base_indices.conferir_indice(db, final, analista, apoio.HOJE)
    assert servico_calculo.pendencias_do_calculo(calculo, _ler(caso)) == [mensagem]
    base_indices.salvar_indice(db, final, nome=NomeIndice.IPCA, competencia=final.competencia, numero=D("7350.00"), fonte=apoio.FONTE_FICTICIA, usuario=analista)
    base_indices.conferir_indice(db, final, analista, apoio.HOJE)
    assert servico_calculo.pendencias_do_calculo(calculo, _ler(caso)) == []


def test_entrada_gravada_adulterada_nao_e_aceita_como_base_curada(db, caso_reajuste_calculado):
    calculo = servico_calculo.ultimo_calculo(db, caso_reajuste_calculado)
    entrada = copy.deepcopy(calculo.entrada_json)
    entrada["motor"]["indice_final"]["numero"]["valor"] = "7700.00"
    calculo.entrada_json = entrada
    db.commit()
    assert any("números-índice usados mudaram" in f for f in servico_calculo.pendencias_do_calculo(calculo, _ler(caso_reajuste_calculado)))


# ================================================================== marcadores e textos


def test_marcadores_do_reajuste_saem_do_motor_com_origem(base):
    m = base.marcadores
    esperado = {
        "acrescimo_mensal": "R$ 2.135,75", "acrescimo_anual": "R$ 25.629,00", "percentual_reajuste": "5,00%", "fator_reajuste": "1,050000",
        "valor_mensal_atual": "R$ 42.715,00", "valor_mensal_novo": "R$ 44.850,75", "valor_anual_atual": "R$ 512.580,00",
        "valor_anual_novo": "R$ 538.209,00", "indice_nome": "IPCA", "indice_competencia_inicial": "10/2025",
        "indice_competencia_final": "10/2026", "indice_numero_inicial": "7.000,00", "indice_numero_final": "7.350,00",
        "meses_de_variacao": "12", "data_base": "10/11/2025", "data_minima_efeitos": "10/11/2026", "inicio_efeitos": "10/11/2026",
        "data_provavel_apostilamento": "10/01/2027", "meses_retroativos": "2", "retroativo": "R$ 4.271,50",
    }  # fmt: skip
    assert {nome: m[nome].valor for nome in esperado} == esperado
    assert all(m[nome].do_motor and m[nome].origem.startswith("memória de cálculo: ") for nome in esperado)
    assert m["contrato_clausula_reajuste"].valor == "IPCA" and "contrato.pdf" in m["contrato_clausula_reajuste"].origem
    assert m["contrato_data_orcamento"].valor == "10/11/2025" and m["data_limite_protocolo"].valor == "27/02/2027"
    assert [nome for nome, _ in mk.DESTAQUES["reajuste"]] == ["acrescimo_mensal", "acrescimo_anual", "retroativo", "valor_mensal_novo"]
    assert mk._indice(D("7350")) == "7.350" and mk._indice(D("1234567.8901")) == "1.234.567,8901"


@pytest.mark.parametrize("tipo", TEXTOS)
def test_textos_de_demonstracao_passam_na_conferencia(base, tipo):
    texto = _fixo(tipo)
    assert redator.validar_texto(tipo, texto, base.marcadores, base.normas) == []
    final = mk.substituir(texto, base.marcadores, base.normas)
    assert "{{" not in final and "R$ 44.850,75" in final


@pytest.mark.parametrize(
    ("troca", "problema"),
    [
        (("{{valor_mensal_novo}}", "o novo valor"), "A minuta do apostilamento não traz o novo valor mensal ({{valor_mensal_novo}})."),
        (("{{inicio_efeitos}}", "a data combinada"), "A minuta do apostilamento não traz a data de início dos efeitos ({{inicio_efeitos}})."),
        (("{{percentual_reajuste}}", "5,00%"), "Número escrito fora de marcador"),
        (("{{norma:L14133-ART-136-I}}", "{{norma:LEI-INVENTADA}}"), "Norma fora da lista permitida: {{norma:LEI-INVENTADA}}."),
    ],
)
def test_conferencia_da_minuta_de_apostilamento(base, troca, problema):
    texto = _fixo(T.APOSTILAMENTO).replace(*troca)
    assert any(p.startswith(problema) for p in redator.validar_texto(T.APOSTILAMENTO, texto, base.marcadores, base.normas))


def test_minuta_de_apostilamento_sem_norma_e_recusada(base):
    texto = "{{orgao_nome}} registra o reajuste: o valor mensal passa a {{valor_mensal_novo}}, com efeitos a partir de {{inicio_efeitos}}."
    assert redator.validar_texto(T.APOSTILAMENTO, texto, base.marcadores, base.normas) == ["A minuta do apostilamento não cita nenhuma norma da base curada."]


def test_o_pedido_a_ia_usa_as_instrucoes_e_os_marcadores_do_reajuste(db, base, caso_reajuste_calculado):
    contexto = redator.Contexto(
        base.marcadores, base.normas, producao.fatos_do_caso(caso_reajuste_calculado, base.calculo), Produto.P5.rotulo, base.modulo.sufixo
    )
    for tipo in TEXTOS:
        ia = apoio.IAFalsa(json.dumps({"markdown": _fixo(tipo)}))
        texto, _ = redator.redigir(ia, "modelo-de-teste", tipo, contexto)
        pedido = ia.pedidos[0]
        assert texto == _fixo(tipo) and pedido["referencia"] == f"redator:reajuste:{tipo.value}"
        assert "{{indice_numero_final}}" in pedido["mensagem"] and "{{norma:L14133-ART-136-I}}" in pedido["mensagem"]
        assert redator.instrucoes(tipo, "reajuste") in pedido["mensagem"] and "Reajuste Expresso" in pedido["mensagem"]
    assert "TERMO DE APOSTILAMENTO" in redator.instrucoes(T.APOSTILAMENTO, "reajuste")
    assert redator.ROTULOS[T.APOSTILAMENTO] == "Minuta do termo de apostilamento"


def test_outros_produtos_nao_aceitam_a_minuta_de_apostilamento(db, caso_calculado, analista, redigir):
    apoio.cadastrar_normas(db)
    servico_calculo.concluir_calculo(db, caso_calculado, analista, apoio.HOJE)
    with pytest.raises(ErroDeCaso, match="Este produto não leva esse texto."):
        producao.salvar_texto(db, caso_calculado, T.APOSTILAMENTO, "Texto qualquer.", analista, apoio.HOJE)
    with pytest.raises(ErroDeCaso, match="Este produto não leva esse texto."):
        producao.iniciar_redacao(db, caso_calculado, analista, apoio.HOJE, tipos=[T.APOSTILAMENTO])
    redigir(caso_calculado, analista)
    assert list(producao.textos_atuais(db, caso_calculado)) == [T.NOTA_TECNICA, T.REQUERIMENTO, T.RESUMO]


# ================================================================== auditoria


def test_caso_de_exemplo_passa_nas_duas_auditorias(db, caso_reajuste_calculado, ate_a_revisao):
    caso = ate_a_revisao(caso_reajuste_calculado)
    assert list(producao.textos_atuais(db, caso)) == list(TEXTOS)
    auditorias = {a.tipo: a for a in db.scalars(select(Auditoria))}
    assert auditorias[TipoAuditoria.DETERMINISTICA].resultado is ResultadoAuditoria.APROVADO
    assert auditorias[TipoAuditoria.DETERMINISTICA].achados_json == []
    assert auditorias[TipoAuditoria.IA].resultado is ResultadoAuditoria.APROVADO


def test_sem_a_minuta_de_apostilamento_a_auditoria_reprova(db, caso_reajuste_calculado, analista, redigir, auditar):
    caso = caso_reajuste_calculado
    apoio.cadastrar_normas(db, normas=NORMAS)
    servico_calculo.concluir_calculo(db, caso, analista, apoio.HOJE)
    redigir(caso, analista, [T.NOTA_TECNICA, T.REQUERIMENTO, T.RESUMO])
    auditar(caso, analista)
    db.expire_all()
    assert caso.status is not S.REVISAO_HUMANA
    achados = db.scalar(select(Auditoria).where(Auditoria.tipo == TipoAuditoria.DETERMINISTICA).order_by(Auditoria.id.desc())).achados_json
    assert [a["titulo"] for a in achados if a["gravidade"] == "bloqueante"] == ["Falta o texto: Minuta do termo de apostilamento."]


@pytest.mark.parametrize("tipo", [T.REQUERIMENTO, T.APOSTILAMENTO])
def test_numero_digitado_no_texto_reprova(db, caso_reajuste_calculado, analista, redigir, auditar, tipo):
    caso = caso_reajuste_calculado
    apoio.cadastrar_normas(db, normas=NORMAS)
    servico_calculo.concluir_calculo(db, caso, analista, apoio.HOJE)
    redigir(caso, analista)
    producao.salvar_texto(db, caso, tipo, _fixo(tipo).replace("{{valor_mensal_novo}}", "R$ 44.900,00"), analista, apoio.HOJE)
    auditar(caso, analista)
    db.expire_all()
    assert caso.status is not S.REVISAO_HUMANA
    achados = db.scalar(select(Auditoria).where(Auditoria.tipo == TipoAuditoria.DETERMINISTICA).order_by(Auditoria.id.desc())).achados_json
    assert any(a["gravidade"] == "bloqueante" and "Número escrito fora de marcador" in a["titulo"] for a in achados)


@pytest.mark.parametrize("campo", ["valor_novo", "acrescimo_mensal", "retroativo"])
def test_resultado_gravado_adulterado_reprova(db, caso_reajuste_calculado, ate_a_revisao, campo):
    from app.auditor import checagens

    caso = ate_a_revisao(caso_reajuste_calculado)
    calculo = servico_calculo.ultimo_calculo(db, caso)
    saida = copy.deepcopy(calculo.saida_json)
    saida["resumo"][campo] = "99999.99"
    calculo.saida_json = saida
    db.commit()
    base = producao.base_do_caso(db, caso, apoio.HOJE)
    achados = checagens.checar(db, caso, calculo, producao.textos_atuais(db, caso), base.marcadores, base.normas, apoio.HOJE)
    assert checagens.reprovado(achados)
    assert any(a["titulo"] == "O resultado gravado difere do que o motor produz com a mesma entrada." for a in achados)


def test_somas_conferidas_em_codigo_apanham_resultado_incoerente(db, caso_reajuste_calculado):
    import dataclasses

    from app.auditor import checagens

    caso = caso_reajuste_calculado
    calculo = servico_calculo.ultimo_calculo(db, caso)
    r = servico_calculo.refazer(calculo)
    assert checagens._somas_do_reajuste(caso, calculo, r) == []
    for troca, titulo in (
        ({"acrescimo_mensal": D("2000.00")}, "Valor reajustado − valor vigente difere do acréscimo mensal."),
        ({"valor_novo": D("45000.00")}, "O valor reajustado difere do valor vigente multiplicado pelo fator."),
        ({"acrescimo_anual": D("25000.00")}, "O acréscimo anual difere de doze vezes o acréscimo mensal."),
        ({"retroativo": D("5000.00")}, "O retroativo difere do acréscimo mensal multiplicado pelos meses retroativos."),
    ):
        achados = checagens._somas_do_reajuste(caso, calculo, dataclasses.replace(r, **troca))
        assert any(a["titulo"] == titulo and a["gravidade"] == "bloqueante" for a in achados), titulo


def test_alertas_da_auditoria_valor_do_cadastro_premissa_e_menos_de_doze_meses(db, caso_reajuste_calculando, analista):
    from app.auditor import checagens

    caso = caso_reajuste_calculando
    caso.contrato.valor_mensal = D("40000.00")
    db.commit()
    apoio.cadastrar_indices(db, analista, indices=((date(2026, 1, 1), "7100.00"),))
    calculo = _calcular(
        db, caso, analista, competencia_inicial="2026-01",
        valor_fonte="premissa", valor_informado="43000.00", valor_descricao="Primeiro termo de apostilamento, de 15/12/2025",
    )  # fmt: skip
    achados = checagens._somas_do_reajuste(caso, calculo, servico_calculo.refazer(calculo))
    assert all(a["gravidade"] == "alerta" for a in achados)
    titulos = " | ".join(a["titulo"] for a in achados)
    assert "O valor mensal vigente foi informado pelo analista" in titulos
    assert "A variação do índice cobre 9 meses" in titulos
    assert "O valor mensal no cadastro do contrato (40000.00) difere do valor mensal vigente usado no cálculo (43000.00)." in titulos


# ================================================================== entregáveis


def test_dossie_de_reajuste_em_pdf_traz_demonstrativo_e_minuta_de_apostilamento(dossie):
    d = dossie()
    assert d.titulo == "Dossiê de reajuste" and d.fundamento == "variação do IPCA de 10/2025 a 10/2026, com data-base em 10/11/2025"
    paginas = _paginas(pdf.gerar_dossie(d))
    total = len(paginas)
    assert all(f"Página {i} de {total}" in p and "MINUTA" in p for i, p in enumerate(paginas, start=1))
    tudo = " ".join(paginas)
    for trecho in (
        "DOSSIÊ DE REAJUSTE", "Demonstrativo do reajuste", "Minuta do termo de apostilamento", "IPCA inicial 10/2025 7.000,00",
        "IPCA final 10/2026 7.350,00", "1,050000", "R$ 2.135,75", "R$ 25.629,00", "R$ 44.850,75", "Retroativo (2 meses) R$ 4.271,50",
        "Lei nº 14.133/2021, art. 136, I", "Lei nº 10.192/2001, art. 3º", "Ficam mantidas as demais cláusulas", apoio.FONTE_FICTICIA,
        "Sugestão de texto para o órgão contratante adaptar", "Anexo I — Contrato", "27/02/2027",
    ):  # fmt: skip
        assert trecho in tudo, trecho
    assert "{{" not in tudo and "Anexo II" not in tudo
    # o sumário aponta a página certa da minuta de apostilamento
    sumario = next(p for p in paginas if "Sumário" in p)
    pagina = next(i for i, p in enumerate(paginas, start=1) if "Sugestão de texto para o órgão contratante adaptar" in p)
    assert f"Minuta do termo de apostilamento {pagina}" in sumario
    assert [titulo for titulo, _ in pdf.secoes(d)][4:6] == ["Memória de cálculo", "Minuta do termo de apostilamento"]


def test_resumo_da_diretoria_cabe_em_uma_pagina(dossie):
    paginas = _paginas(pdf.gerar_resumo(dossie(chance="alta")))
    assert len(paginas) == 1
    for trecho in ("R$ 2.135,75", "R$ 25.629,00", "RETROATIVO R$ 4.271,50", "PROTOCOLAR ATÉ 27/02/2027", "R$ 44.850,75", "Alta", "antes da prorrogação"):
        assert trecho in paginas[0], trecho


def test_requerimento_minuta_de_apostilamento_e_pacote_com_cinco_arquivos(dossie):
    d = dossie()
    requerimento = Document(io.BytesIO(gerador_docx.gerar(d)))
    texto = "\n".join(p.text for p in requerimento.paragraphs)
    assert "REQUERIMENTO DE REAJUSTE" in texto and "acréscimo mensal de R$ 2.135,75" in texto and "antes da prorrogação" in texto

    minuta = Document(io.BytesIO(gerador_docx.gerar_apostilamento(d)))
    texto = "\n".join(p.text for p in minuta.paragraphs)
    cabecalho = "\n".join(p.text for s in minuta.sections for p in s.header.paragraphs)
    assert "TERMO DE APOSTILAMENTO Nº ____/______" in texto and "CONTRATO Nº 012/2026-SESA" in texto
    assert "passa de R$ 42.715,00 para R$ 44.850,75, com efeitos financeiros a partir de 10/11/2026" in texto
    assert "Lei nº 14.133/2021, art. 136, I" in texto and "Dotação orçamentária" in texto and "Autoridade competente" in texto and "{{" not in texto
    # o ato é do órgão: o cabeçalho é o dele, não o da contratada
    assert "Secretaria de Estado da Saúde do Amapá" in cabecalho and "Minuta sugerida pela contratada" in cabecalho
    assert "MINUTA — sem aprovação" in cabecalho and "Amapá Serviços Gerais" not in cabecalho
    assert minuta.core_properties.title == "Minuta do termo de apostilamento — Contrato nº 012/2026-SESA"

    arquivos = pacote.gerar_arquivos(d)
    assert list(arquivos) == ARQUIVOS
    with zipfile.ZipFile(io.BytesIO(pacote.montar_zip(d, arquivos))) as z:
        assert z.namelist() == [*ARQUIVOS, pacote.NOME_LEIA_ME] and z.testzip() is None
        leia_me = z.read(pacote.NOME_LEIA_ME).decode("utf-8")
    assert "05_Minuta_Apostilamento.docx" in leia_me and "quem assina é a autoridade do órgão" in leia_me
    assert "Cálculo do reajuste pelo índice, com fórmulas." in leia_me and "Protocole até 27/02/2027" in leia_me


def test_planilha_do_reajuste_tem_formulas_vivas_entradas_destravadas_e_origem(dossie):
    d = dossie()
    wb, esperados = xlsx.montar(d)
    assert wb.sheetnames == ["Resumo", "Reajuste", "Memória de Cálculo"]
    assert len(esperados) >= 12 and all(str(wb[aba][celula].value).startswith("=") for aba, celula in esperados)
    aba = wb["Reajuste"]
    assert (float(aba["B5"].value), float(aba["B6"].value), float(aba["B7"].value)) == (42715.00, 7000.00, 7350.00)
    assert (aba["B8"].value, aba["B10"].value, aba["B11"].value, aba["B19"].value) == ("=B7/B6", "=ROUND(B5*B8,2)", "=B10-B5", "=ROUND(B11*B18,2)")
    assert aba["B14"].value == date(2025, 11, 10) and aba["B15"].value == "=EDATE(B14,12)" and aba["B16"].value == date(2026, 11, 10)
    for celula in ("B5", "B6", "B7", "B14", "B16", "B17", "B18"):
        assert not aba[celula].protection.locked, celula
    assert all(wb[nome].protection.sheet for nome in wb.sheetnames) and all(wb[a][c].protection.locked for a, c in esperados)
    textos = "\n".join(str(c.value) for linha in aba.iter_rows() for c in linha if c.value)
    assert "contrato.pdf, p. " in textos and apoio.FONTE_FICTICIA in textos and "IPCA de 10/2026" in textos


@pytest.mark.skipif(SOFFICE is None, reason="LibreOffice não instalado: sem recálculo independente da planilha")
def test_o_libreoffice_recalcula_a_planilha_do_reajuste_e_chega_aos_numeros_do_motor(dossie, tmp_path):
    d = dossie()
    _, esperados = xlsx.montar(d)
    origem = tmp_path / "planilha.xlsx"
    origem.write_bytes(xlsx.gerar(d))
    subprocess.run(
        [SOFFICE, "--headless", "--norestore", f"-env:UserInstallation=file://{tmp_path}/perfil",
         "--convert-to", "xlsx", "--outdir", str(tmp_path / "recalculada"), str(origem)],
        check=True, capture_output=True, timeout=180,
    )  # fmt: skip
    wb = load_workbook(tmp_path / "recalculada" / "planilha.xlsx", data_only=True)
    for (aba, celula), esperado in esperados.items():
        valor = wb[aba][celula].value
        assert valor is not None, f"{aba}!{celula} não foi calculada"
        assert abs(D(str(valor)) - esperado) < D("0.005"), f"{aba}!{celula}: {valor} ≠ {esperado}"
    resumo = wb["Resumo"]
    assert [round(float(resumo[f"B{n}"].value), 2) for n in range(5, 11)] == [42715.00, 44850.75, 2135.75, 25629.00, 0.05, 4271.50]
    minima = wb["Reajuste"]["B15"].value  # data-base + 12 meses, pela planilha
    assert (minima.date() if hasattr(minima, "date") else minima) == date(2026, 11, 10)


# ================================================================== telas


def test_tela_de_calculo_do_reajuste_calcula_e_mostra_o_resultado(navegador, db, caso_reajuste_calculando):
    caso = caso_reajuste_calculando
    n = navegador("analista")
    tela = n.get(f"/casos/{caso.id}/calculo").text
    for trecho in (
        "Cálculo do reajuste", "R$ 42.715,00", "10/11/2025", 'value="2025-10"', 'value="2026-10"', 'value="2026-11-10"',
        '<option value="IPCA" selected>', "O contrato diz: “IPCA”", "de 10/2025 a 10/2026", "nenhum número desta tela vem da IA",
    ):  # fmt: skip
        assert trecho in tela, trecho
    assert "Resultado do motor" not in tela

    sem_data = {k: v for k, v in apoio.formulario_reajuste(_ler(caso)).items() if k != "data_provavel_aditivo"}
    resposta = n.post(f"/casos/{caso.id}/calculo", sem_data)
    assert resposta.status_code == 422 and "Informe a data provável do apostilamento." in resposta.text

    resposta = n.post(f"/casos/{caso.id}/calculo", apoio.formulario_reajuste(_ler(caso)))
    assert resposta.status_code == 303 and resposta.headers["location"] == f"/casos/{caso.id}/calculo#resultado"
    tela = " ".join(n.get(f"/casos/{caso.id}/calculo").text.split())
    for trecho in ("Resultado do motor", "R$ 2.135,75", "R$ 25.629,00", "R$ 44.850,75", "R$ 4.271,50", "IPCA de 10/2025 (inicial)", "5%", "Concluir o cálculo"):
        assert trecho in tela, trecho
    assert "O cálculo não pode ser concluído" not in tela and "Pontos de atenção" not in tela


def test_tela_de_calculo_aceita_valor_informado_em_formato_brasileiro_e_mostra_o_ponto_de_atencao(navegador, db, caso_reajuste_calculando):
    caso = caso_reajuste_calculando
    n = navegador("analista")
    form = apoio.formulario_reajuste(_ler(caso)) | {
        "valor_fonte": "premissa", "valor_informado": "R$ 43.000,00", "valor_descricao": "Primeiro termo de apostilamento, de 15/12/2025",
        "inicio_dos_efeitos": "2026-11-01",
    }  # fmt: skip
    assert n.post(f"/casos/{caso.id}/calculo", form).status_code == 303
    calculo = db.scalar(select(Calculo))
    assert D(calculo.saida_json["resumo"]["valor_atual"]) == D("43000.00")
    tela = " ".join(n.get(f"/casos/{caso.id}/calculo").text.split())
    assert "Pontos de atenção" in tela and "junte o termo (aditivo ou apostilamento) que o comprova" in tela
    assert "O cálculo não pode ser concluído" in tela and "Anualidade não cumprida" in tela and "Concluir o cálculo" not in tela
    assert 'value="43000,00"' in tela and "Primeiro termo de apostilamento, de 15/12/2025" in tela  # o que o analista informou volta à tela


def test_tela_de_calculo_sem_indice_conferido_diz_onde_cadastrar(navegador, db, config, cliente, novo_orgao, analista):
    caso = apoio.caso_em_calculo(db, config, cliente, novo_orgao, analista, documentos=("contrato.pdf",), produto=Produto.P5)
    n = navegador("analista")
    tela = n.get(f"/casos/{caso.id}/calculo").text
    assert "Não há número-índice conferido na base curada" in tela and 'href="/indices"' in tela
    resposta = n.post(f"/casos/{caso.id}/calculo", apoio.formulario_reajuste(_ler(caso)) | {"competencia_inicial": "2025-10", "competencia_final": "2026-10"})
    assert resposta.status_code == 422 and "Não há número-índice conferido do IPCA de 10/2025 na base curada" in resposta.text


def test_aceite_do_reajuste_pelas_telas_do_calculo_ao_zip(navegador, db, caso_reajuste_calculando, usuarios):
    """O caminho inteiro do P5 pelas telas: cálculo por índice, quatro textos, as duas
    auditorias, aprovação do analista e o pacote com o ofício e a minuta de apostilamento."""
    caso = caso_reajuste_calculando
    analista = usuarios["analista"]
    apoio.cadastrar_normas(db, normas=NORMAS)
    n = navegador("analista")
    assert n.post(f"/casos/{caso.id}/calculo", apoio.formulario_reajuste(_ler(caso))).status_code == 303
    assert n.post(f"/casos/{caso.id}/calculo/concluir").headers["location"] == f"/casos/{caso.id}/dossie"
    db.expire_all()
    assert caso.status is S.REDIGINDO and caso.tarefa is None and caso.tarefa_erro is None
    textos = db.scalars(select(Texto).order_by(Texto.id)).all()
    assert [t.tipo for t in textos] == list(TEXTOS)

    tela = n.get(f"/casos/{caso.id}/dossie").text
    for trecho in ("Dossiê de reajuste", "Minuta do termo de apostilamento", "R$ 2.135,75", "R$ 25.629,00", "R$ 4.271,50", "R$ 44.850,75", "27/02/2027"):
        assert trecho in tela, trecho

    assert n.post(f"/casos/{caso.id}/auditoria").status_code == 303
    db.expire_all()
    assert caso.status is S.REVISAO_HUMANA, caso.tarefa_erro
    tela = n.get(f"/casos/{caso.id}/dossie").text
    assert "Minuta do termo de apostilamento (DOCX)" in tela and f"/casos/{caso.id}/minuta/{pacote.NOME_APOSTILAMENTO}" in tela
    minuta = n.get(f"/casos/{caso.id}/minuta/{pacote.NOME_APOSTILAMENTO}")
    assert minuta.status_code == 200 and "TERMO DE APOSTILAMENTO" in "\n".join(p.text for p in Document(io.BytesIO(minuta.content)).paragraphs)

    resposta = n.post(f"/casos/{caso.id}/aprovar", {"senha": SENHA, "chance": "alta", "observacao": "Exemplo conferido."})
    assert resposta.headers["location"] == f"/casos/{caso.id}/dossie#entrega"
    db.expire_all()
    assert caso.status is S.ENTREGUE
    aprovacao = db.scalar(select(Aprovacao))
    assert aprovacao.analista_id == analista.id and aprovacao.registro_profissional == "CRC-AP 001234/O" and aprovacao.data_hora is not None
    entrega = db.scalar(select(Entrega))
    assert [a["nome"] for a in entrega.arquivos_json] == ARQUIVOS
    with zipfile.ZipFile(io.BytesIO(n.get(f"/entregas/{entrega.id}/pacote.zip").content)) as z:
        assert z.namelist() == [*ARQUIVOS, "LEIA-ME.txt"] and z.testzip() is None
        paginas = _paginas(z.read("01_Dossie_Protocolo.pdf"))
        apostilamento = Document(io.BytesIO(z.read("05_Minuta_Apostilamento.docx")))
    tudo = " ".join(paginas)
    assert all("MINUTA" not in p for p in paginas) and "CRC-AP 001234/O" in tudo and "DOSSIÊ DE REAJUSTE" in tudo.upper()
    cabecalho = "\n".join(p.text for s in apostilamento.sections for p in s.header.paragraphs)
    assert "MINUTA — sem aprovação" not in cabecalho and "Minuta sugerida pela contratada" in cabecalho


def test_minuta_de_apostilamento_nao_existe_nos_outros_produtos(navegador, db, caso_em_revisao):
    n = navegador("analista")
    tela = n.get(f"/casos/{caso_em_revisao.id}/dossie").text
    assert "Minuta do termo de apostilamento" not in tela and pacote.NOME_APOSTILAMENTO not in tela
    assert n.get(f"/casos/{caso_em_revisao.id}/minuta/{pacote.NOME_APOSTILAMENTO}").status_code == 409
    assert db.scalars(select(Norma)).first() is not None


def test_numero_indice_sai_igual_qualquer_que_seja_o_banco():
    """O PostgreSQL devolve o número com oito casas; o SQLite, como foi digitado. O dossiê
    mostra o mesmo texto nos dois, e o valor da conta não muda."""
    from decimal import Decimal

    from app.servicos.calculo_reajuste import numero_canonico

    for bruto, esperado in (("7000.00000000", "7000.00"), ("7000", "7000.00"), ("7734.33000000", "7734.33"), ("1234.56700000", "1234.567"), ("7350.5", "7350.50")):
        canonico = numero_canonico(Decimal(bruto))
        assert str(canonico) == esperado and canonico == Decimal(bruto)
