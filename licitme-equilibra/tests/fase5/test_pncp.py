"""Radar: leitura do formato do PNCP, cliente HTTP, sincronização, busca e importação."""

from __future__ import annotations

import json
from datetime import date, timedelta
from decimal import Decimal

import httpx
import pytest
from sqlalchemy import func, select

from app.config import Config
from app.db.models import Contrato, ContratoPncp, Evento, Orgao
from app.dominio.enums import CategoriaContrato, Esfera
from app.radar import pncp
from tests.conftest import FIXTURES
from tests.fase5.conftest import CNPJ_CLIENTE, CNPJ_ORGAO_A, CNPJ_ORGAO_B, HOJE

D = Decimal


def _json(objeto) -> str:
    """Grava como a API grava: os valores em reais como números JSON."""
    return json.dumps(objeto, default=float)


REGISTROS_A = pncp.ler_json((FIXTURES / "pncp" / f"contratos_{CNPJ_ORGAO_A}.json").read_bytes())["data"]


# ------------------------------------------------------------------ leitura


def test_interpreta_o_formato_da_api_sem_passar_dinheiro_por_float():
    c = pncp.interpretar(REGISTROS_A[0])
    assert c.numero_controle == f"{CNPJ_ORGAO_A}-2-000012/2026" and c.orgao_cnpj == CNPJ_ORGAO_A
    assert c.esfera == "E" and c.uf == "AP" and c.municipio == "Macapá"
    assert c.fornecedor_ni == CNPJ_CLIENTE and c.numero == "012/2026" and c.ano == 2026 and c.sequencial == 12
    assert c.valor_global == D("512580.0") and isinstance(c.valor_global, D) and c.valor_parcela == D("42715.0")
    assert (c.data_assinatura, c.vigencia_inicio, c.vigencia_fim) == (date(2026, 6, 25), date(2026, 7, 1), date(2027, 6, 30))
    assert c.publicado_em == date(2026, 7, 3)  # vem como data e hora
    assert pncp.interpretar(REGISTROS_A[3]).valor_global == D("35480.55")


def test_registro_incompleto_ou_com_float_e_recusado():
    with pytest.raises(pncp.ErroPncp, match="sem número de controle"):
        pncp.interpretar(REGISTROS_A[4])  # sem fornecedor
    with pytest.raises(pncp.ErroPncp, match="float"):
        pncp.interpretar(dict(REGISTROS_A[0], valorGlobal=1.5))
    estranho = dict(REGISTROS_A[0], dataVigenciaFim="31/12/2027", valorGlobal="abc", numeroParcelas="12", valorParcela=-5)
    c = pncp.interpretar(estranho)
    assert c.vigencia_fim is None and c.valor_global is None and c.numero_parcelas is None and c.valor_parcela is None


def test_janelas_respeitam_o_limite_de_365_dias():
    j = list(pncp.janelas(date(2025, 1, 1), date(2026, 12, 11)))
    assert j[0] == (date(2025, 1, 1), date(2026, 1, 1)) and j[1] == (date(2026, 1, 2), date(2026, 12, 11))
    assert all((fim - ini).days <= 365 for ini, fim in j)
    assert list(pncp.janelas(HOJE, HOJE)) == [(HOJE, HOJE)]
    with pytest.raises(pncp.ErroPncp):
        list(pncp.janelas(HOJE, HOJE - timedelta(days=1)))


def test_meses_de_vigencia():
    assert pncp.meses_de_vigencia(date(2026, 7, 1), date(2027, 6, 30)) == 12
    assert pncp.meses_de_vigencia(date(2026, 3, 15), date(2026, 9, 14)) == 6
    assert pncp.meses_de_vigencia(date(2026, 3, 15), date(2026, 9, 10)) == 5
    assert pncp.meses_de_vigencia(date(2026, 3, 1), date(2026, 3, 20)) is None
    assert pncp.meses_de_vigencia(None, date(2026, 3, 20)) is None


def test_campos_vazios_e_ilegiveis_viram_nulo():
    r = dict(REGISTROS_A[0], processo="   ", dataAssinatura=None, valorParcela=True, valorInicial="NaN", unidadeOrgao=None)
    c = pncp.interpretar(r)
    assert c.processo is None and c.data_assinatura is None and c.valor_parcela is None and c.valor_inicial is None
    assert c.unidade_nome is None and c.uf is None


# ------------------------------------------------------------------ cliente HTTP


def _cliente(manipulador, **kw) -> pncp.ClientePncp:
    return pncp.ClientePncp("https://pncp.exemplo/api/consulta/", transporte=httpx.MockTransport(manipulador), esperar=lambda _s: None, **kw)


def test_cliente_monta_a_consulta_e_le_decimal():
    vistos = []

    def manipulador(req: httpx.Request) -> httpx.Response:
        vistos.append(req)
        corpo = {"data": REGISTROS_A[:1], "totalRegistros": 1, "totalPaginas": 1, "numeroPagina": 1, "paginasRestantes": 0, "empty": False}
        return httpx.Response(200, content=_json(corpo))

    c = _cliente(manipulador, tamanho_pagina=50)
    corpo = c.pagina(pncp.POR_PUBLICACAO, CNPJ_ORGAO_A, date(2026, 1, 1), date(2026, 12, 11), 1)
    req = vistos[0]
    assert req.url.path == "/api/consulta/v1/contratos"
    assert dict(req.url.params) == {"dataInicial": "20260101", "dataFinal": "20261211", "cnpjOrgao": CNPJ_ORGAO_A, "pagina": "1", "tamanhoPagina": "50"}
    assert corpo["data"][0]["valorGlobal"] == D("512580.0") and isinstance(corpo["data"][0]["valorGlobal"], D)
    c.fechar()


def test_cliente_204_e_vazio_e_erro_da_api_nao_e_repetido():
    chamadas = []

    def manipulador(req: httpx.Request) -> httpx.Response:
        chamadas.append(req)
        if req.url.params["pagina"] == "1":
            return httpx.Response(204)
        return httpx.Response(422, json={"message": "Período maior que 365 dias.", "path": "/v1/contratos"})

    c = _cliente(manipulador)
    assert c.pagina(pncp.POR_PUBLICACAO, CNPJ_ORGAO_A, HOJE, HOJE, 1) is None
    with pytest.raises(pncp.ErroPncp, match=r"recusou a consulta \(422\): Período maior que 365 dias"):
        c.pagina(pncp.POR_PUBLICACAO, CNPJ_ORGAO_A, HOJE, HOJE, 2)
    assert len(chamadas) == 2  # o 422 não foi repetido


def test_cliente_repete_falha_passageira_e_desiste_na_terceira():
    tentativas = {"n": 0}

    def instavel(req: httpx.Request) -> httpx.Response:
        tentativas["n"] += 1
        if tentativas["n"] == 1:
            raise httpx.ReadTimeout("tempo esgotado", request=req)
        if tentativas["n"] == 2:
            return httpx.Response(503)
        return httpx.Response(200, json={"data": [], "paginasRestantes": 0})

    assert _cliente(instavel).pagina(pncp.POR_PUBLICACAO, CNPJ_ORGAO_A, HOJE, HOJE, 1) == {"data": [], "paginasRestantes": 0}
    assert tentativas["n"] == 3
    with pytest.raises(pncp.ErroPncp, match="não respondeu depois de 3 tentativas: HTTP 500"):
        _cliente(lambda req: httpx.Response(500)).pagina(pncp.POR_PUBLICACAO, CNPJ_ORGAO_A, HOJE, HOJE, 1)
    with pytest.raises(pncp.ErroPncp, match="não é JSON"):
        _cliente(lambda req: httpx.Response(200, content=b"<html>")).pagina(pncp.POR_PUBLICACAO, CNPJ_ORGAO_A, HOJE, HOJE, 1)
    with pytest.raises(pncp.ErroPncp, match="formato inesperado"):
        _cliente(lambda req: httpx.Response(200, json=[1])).pagina(pncp.POR_PUBLICACAO, CNPJ_ORGAO_A, HOJE, HOJE, 1)
    with pytest.raises(pncp.ErroPncp, match="sem detalhe"):
        _cliente(lambda req: httpx.Response(400, content=b"x")).pagina(pncp.POR_PUBLICACAO, CNPJ_ORGAO_A, HOJE, HOJE, 1)
    with pytest.raises(pncp.ErroPncp, match="entre 10 e 500"):
        pncp.ClientePncp("https://pncp.exemplo", tamanho_pagina=501)


def test_fonte_segue_o_modo_da_configuracao(config):
    assert isinstance(pncp.criar_fonte(config), pncp.PncpGravado)
    real = pncp.criar_fonte(config.model_copy(update={"pncp_modo": "api"}))
    assert isinstance(real, pncp.ClientePncp)
    real.fechar()
    with pytest.raises(RuntimeError, match="proibido"):
        Config(_env_file=None, ambiente="producao", pncp_modo="gravado").pncp_gravado()
    with pytest.raises(RuntimeError, match="api ou gravado"):
        Config(_env_file=None, pncp_modo="outro").pncp_gravado()


# ------------------------------------------------------------------ respostas gravadas


def test_gravado_filtra_pelo_periodo_e_pagina_como_a_api():
    f = pncp.PncpGravado(FIXTURES / "pncp", tamanho_pagina=2)
    p1 = f.pagina(pncp.POR_PUBLICACAO, CNPJ_ORGAO_A, date(2025, 12, 11), HOJE, 1)
    assert (p1["totalRegistros"], p1["totalPaginas"], p1["paginasRestantes"], len(p1["data"])) == (5, 3, 2, 2)
    assert len(f.pagina(pncp.POR_PUBLICACAO, CNPJ_ORGAO_A, date(2025, 12, 11), HOJE, 3)["data"]) == 1
    with pytest.raises(pncp.ErroPncp, match="Página 4 inexistente"):
        f.pagina(pncp.POR_PUBLICACAO, CNPJ_ORGAO_A, date(2025, 12, 11), HOJE, 4)
    assert f.pagina(pncp.POR_PUBLICACAO, CNPJ_ORGAO_A, date(2026, 7, 1), date(2026, 7, 31), 1)["totalRegistros"] == 1
    assert f.pagina(pncp.POR_PUBLICACAO, CNPJ_ORGAO_A, date(2026, 12, 1), HOJE, 1) is None
    assert f.pagina(pncp.POR_PUBLICACAO, "00000000000191", date(2026, 1, 1), HOJE, 1) is None  # órgão sem arquivo
    with pytest.raises(pncp.ErroPncp, match="365 dias"):
        f.pagina(pncp.POR_PUBLICACAO, CNPJ_ORGAO_A, date(2025, 1, 1), HOJE, 1)
    todos = list(pncp.contratos_do_orgao(f, CNPJ_ORGAO_A, date(2025, 12, 11), HOJE))
    assert len(todos) == 5 and sum(c is None for c, _ in todos) == 1  # o defeituoso vem com o motivo


# ------------------------------------------------------------------ sincronização


def test_sincroniza_os_orgaos_monitorados(db, fonte, orgaos_monitorados):
    a, b = orgaos_monitorados
    resultados = pncp.sincronizar_monitorados(db, fonte, HOJE)
    por_orgao = {r.orgao_id: r for r in resultados}
    assert (por_orgao[a.id].novos, por_orgao[a.id].ignorados, por_orgao[a.id].erro) == (4, 1, None)
    assert (por_orgao[b.id].novos, por_orgao[b.id].ignorados) == (2, 0)
    assert por_orgao[a.id].inicio == date(2025, 12, 11) and a.pncp_sincronizado_ate == HOJE
    assert db.scalar(select(func.count(ContratoPncp.id))) == 6
    limpeza = db.scalar(select(ContratoPncp).where(ContratoPncp.numero == "012/2026"))
    assert limpeza.valor_global == D("512580") and limpeza.fornecedor_ni == CNPJ_CLIENTE and limpeza.orgao_cnpj == CNPJ_ORGAO_A
    assert db.scalar(select(func.count(Evento.id)).where(Evento.acao == "PNCP_SINCRONIZADO")) == 2

    # de novo: nada duplica; a segunda rodada consulta só o que foi atualizado desde a última
    de_novo = pncp.sincronizar_orgao(db, fonte, a, HOJE)
    assert (de_novo.novos, de_novo.atualizados, de_novo.inicio) == (0, 0, HOJE - timedelta(days=pncp.DIAS_DE_SOBREPOSICAO))
    assert db.scalar(select(func.count(ContratoPncp.id))) == 6


def test_sincronizacao_seguinte_traz_novos_e_atualiza_os_alterados(db, orgaos_monitorados, tmp_path):
    a, _b = orgaos_monitorados
    arquivo = tmp_path / f"contratos_{CNPJ_ORGAO_A}.json"
    arquivo.write_text(_json({"data": REGISTROS_A[:2]}))
    f = pncp.PncpGravado(tmp_path)
    assert pncp.sincronizar_orgao(db, f, a, date(2026, 12, 1)).novos == 2

    alterado = dict(REGISTROS_A[0], valorGlobal=D("530000.0"), dataVigenciaFim="2027-12-31", dataAtualizacaoGlobal="2026-12-09T10:00:00")
    novo = dict(REGISTROS_A[3], dataPublicacaoPncp="2026-12-10T09:00:00", dataAtualizacaoGlobal="2026-12-10T09:00:00")
    arquivo.write_text(_json({"data": [alterado, REGISTROS_A[1], novo]}))
    r = pncp.sincronizar_orgao(db, f, a, HOJE)
    assert (r.novos, r.atualizados, r.erro) == (1, 1, None)
    limpeza = db.scalar(select(ContratoPncp).where(ContratoPncp.numero == "012/2026"))
    assert limpeza.valor_global == D("530000") and limpeza.vigencia_fim == date(2027, 12, 31)


def test_falha_no_meio_nao_grava_nada_e_nao_avanca_a_data(db, orgaos_monitorados):
    a, b = orgaos_monitorados

    class Instavel:
        def pagina(self, caminho, cnpj, inicio, fim, pagina):
            if cnpj == CNPJ_ORGAO_B:
                return pncp.PncpGravado(FIXTURES / "pncp").pagina(caminho, cnpj, inicio, fim, pagina)
            if pagina == 2:
                raise pncp.ErroPncp("O PNCP não respondeu depois de 3 tentativas: HTTP 503.")
            return {"data": REGISTROS_A[:2], "paginasRestantes": 1}

    resultados = {r.orgao_id: r for r in pncp.sincronizar_monitorados(db, Instavel(), HOJE)}
    assert "não respondeu" in resultados[a.id].erro and resultados[b.id].erro is None  # um órgão não derruba o outro
    db.refresh(a)
    assert a.pncp_sincronizado_ate is None
    assert db.scalar(select(func.count(ContratoPncp.id)).where(ContratoPncp.orgao_cnpj == CNPJ_ORGAO_A)) == 0
    assert db.scalar(select(func.count(ContratoPncp.id)).where(ContratoPncp.orgao_cnpj == CNPJ_ORGAO_B)) == 2


def test_orgao_sem_cnpj_numerico_nao_e_consultado(db, fonte):
    orgao = Orgao(nome="Órgão antigo sem CNPJ", monitorado_pncp=True)
    db.add(orgao)
    db.commit()
    assert "não tem CNPJ" in pncp.sincronizar_orgao(db, fonte, orgao, HOJE).erro


# ------------------------------------------------------------------ busca e importação


def test_busca_por_fornecedor_na_copia_local(db, fonte, orgaos_monitorados):
    pncp.sincronizar_monitorados(db, fonte, HOJE)
    vigentes = pncp.contratos_do_fornecedor(db, "11.222.333/0001-81", HOJE)
    assert [c.numero for c in vigentes] == ["004/2026", "012/2026", "007/2026"]  # por fim de vigência
    assert len(pncp.contratos_do_fornecedor(db, CNPJ_CLIENTE, HOJE, so_vigentes=False)) == 4  # com o encerrado
    assert pncp.contratos_do_fornecedor(db, "00.000.000/0001-91", HOJE) == []


def test_importa_contrato_do_pncp_para_a_carteira(db, fonte, orgaos_monitorados, cliente, usuarios):
    pncp.sincronizar_monitorados(db, fonte, HOJE)
    publicado = db.scalar(select(ContratoPncp).where(ContratoPncp.numero == "007/2026"))
    dados = pncp.DadosDeImportacao(
        CategoriaContrato.MAO_OBRA_DEDICADA, Esfera.MUNICIPAL, "007/2026", publicado.vigencia_inicio, publicado.vigencia_fim, D("18000.00")
    )
    contrato = pncp.importar_contrato(db, publicado, cliente, dados, usuarios["comercial"])
    assert contrato.id_pncp == publicado.numero_controle and contrato.orgao.cnpj == CNPJ_ORGAO_B
    assert contrato.valor_global == D("216000.00") and contrato.valor_mensal == D("18000.00")
    assert contrato.unidade == "Secretaria Municipal de Exemplo" and contrato.data_assinatura == date(2026, 10, 28)
    assert db.scalar(select(func.count(Evento.id)).where(Evento.acao == "CONTRATO_IMPORTADO_PNCP")) == 1
    with pytest.raises(pncp.ErroPncp, match="já foi importado"):
        pncp.importar_contrato(db, publicado, cliente, dados, usuarios["comercial"])

    # contrato de outro fornecedor não entra na carteira deste cliente
    alheio = db.scalar(select(ContratoPncp).where(ContratoPncp.numero == "009/2026"))
    with pytest.raises(pncp.ErroPncp, match="outro fornecedor"):
        pncp.importar_contrato(db, alheio, cliente, dados, usuarios["comercial"])


def test_importacao_cria_o_orgao_quando_ele_nao_esta_cadastrado(db, fonte, cliente, usuarios):
    for registro in REGISTROS_A[:2]:
        db.add(ContratoPncp(**pncp.interpretar(registro).__dict__))
    db.commit()
    publicado, outro = db.scalars(select(ContratoPncp).order_by(ContratoPncp.id)).all()
    dados = pncp.DadosDeImportacao(CategoriaContrato.MAO_OBRA_DEDICADA, Esfera.ESTADUAL, "012/2026", date(2026, 7, 1), date(2027, 6, 30))
    contrato = pncp.importar_contrato(db, publicado, cliente, dados, usuarios["admin"])
    assert contrato.orgao.cnpj == CNPJ_ORGAO_A and contrato.valor_mensal is None
    assert db.scalar(select(func.count(Orgao.id))) == 1
    with pytest.raises(pncp.ErroPncp, match="já tem um contrato com este número"):
        pncp.importar_contrato(db, outro, cliente, dados, usuarios["admin"])
    invertido = pncp.DadosDeImportacao(CategoriaContrato.SAUDE, Esfera.ESTADUAL, "004/2026", date(2027, 1, 1), date(2026, 1, 1))
    with pytest.raises(pncp.ErroPncp, match="anterior ao início"):
        pncp.importar_contrato(db, outro, cliente, invertido, usuarios["admin"])
    assert db.scalar(select(func.count(Contrato.id))) == 1


def test_importacao_recusa_orgao_homonimo_com_outro_cnpj(db, cliente, usuarios):
    db.add(Orgao(nome="Secretaria de Estado de Exemplo do Amapa (ficticia)"))  # mesmo nome, sem CNPJ
    db.add(ContratoPncp(**pncp.interpretar(REGISTROS_A[0]).__dict__))
    db.commit()
    publicado = db.scalar(select(ContratoPncp))
    dados = pncp.DadosDeImportacao(CategoriaContrato.MAO_OBRA_DEDICADA, Esfera.ESTADUAL, "012/2026", date(2026, 7, 1), date(2027, 6, 30))
    with pytest.raises(pncp.ErroPncp, match="Já existe um órgão chamado"):
        pncp.importar_contrato(db, publicado, cliente, dados, usuarios["admin"])


# ---------------------------------------------------------------- janela que o PNCP não aguenta


def _registro_real(n: int) -> dict:
    """Registro no formato que a API devolveu em 11/12/2026 (campos usados pelo radar)."""
    return {
        "numeroControlePNCP": f"{CNPJ_ORGAO_A}-2-{n:06d}/2026",
        "orgaoEntidade": {"cnpj": CNPJ_ORGAO_A, "razaoSocial": "Órgão de exemplo", "esferaId": "E"},
        "unidadeOrgao": {"nomeUnidade": "Unidade", "ufSigla": "AP", "municipioNome": "Macapá"},
        "niFornecedor": "11222333000181",
        "nomeRazaoSocialFornecedor": "Fornecedor de exemplo",
        "valorInicial": D("4700.0000"),
        "dataAssinatura": "2026-08-31",
        "dataPublicacaoPncp": "2026-09-01T00:30:09",
    }


def test_janela_que_nao_responde_e_dividida_ao_meio_sem_repetir_registro():
    """Visto no PNCP real: a consulta por atualização devolve 500 quando a janela é longa.
    A janela é dividida até responder, e cada contrato sai uma vez só."""
    consultas = []

    class Fonte:
        def pagina(self, caminho, cnpj_orgao, inicio, fim, pagina):
            consultas.append((inicio, fim, pagina))
            dias = (fim - inicio).days + 1
            if dias > 10:
                # a primeira página até responde; a consulta cai na segunda
                if pagina == 1:
                    return {"data": [_registro_real(900 + dias)], "paginasRestantes": 1}
                raise pncp.PncpIndisponivel("O PNCP não respondeu depois de 3 tentativas: HTTP 500.")
            return {"data": [_registro_real(inicio.toordinal())], "paginasRestantes": 0}

    de, ate = date(2026, 11, 1), date(2026, 11, 30)  # 30 dias → 15 + 15 → 8 + 7 + 8 + 7
    lidos = list(pncp.contratos_do_orgao(Fonte(), CNPJ_ORGAO_A, de, ate, pncp.POR_ATUALIZACAO))
    assert [m for _, m in lidos] == [None] * 4
    controles = [c.numero_controle for c, _ in lidos]
    assert len(set(controles)) == 4 and not any("-0009" in c for c in controles)  # nada da janela que falhou
    janelas_boas = [(i, f) for i, f, _ in consultas if (f - i).days + 1 <= 10]
    assert janelas_boas[0][0] == de and janelas_boas[-1][1] == ate
    for (_, fim), (inicio, _) in zip(janelas_boas, janelas_boas[1:], strict=False):
        assert inicio == fim + timedelta(days=1)  # as metades cobrem o período sem buraco nem sobreposição


def test_janela_de_um_dia_que_nao_responde_propaga_o_erro():
    class Fonte:
        def pagina(self, *a):
            raise pncp.PncpIndisponivel("O PNCP não respondeu depois de 3 tentativas: HTTP 500.")

    with pytest.raises(pncp.PncpIndisponivel, match="HTTP 500"):
        list(pncp.contratos_do_orgao(Fonte(), CNPJ_ORGAO_A, HOJE - timedelta(days=3), HOJE))


def test_registro_no_formato_real_e_lido_com_data_e_hora_e_valor_decimal():
    bruto = pncp.ler_json(_json(_registro_real(1)))
    c = pncp.interpretar(bruto)
    assert c.publicado_em == date(2026, 9, 1) and c.data_assinatura == date(2026, 8, 31)
    assert c.valor_inicial == Decimal("4700.00") and isinstance(c.valor_inicial, Decimal)
