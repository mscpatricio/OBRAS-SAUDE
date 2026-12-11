"""Carga de séries de índices: IBGE/SIDRA e CSV, sempre como "aguardando conferência"."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal

import httpx
import pytest
from sqlalchemy import select

from app import cli
from app.base_curada import importacao
from app.base_curada import indices as base_indices
from app.base_curada.indices import ErroDeBaseCurada
from app.config import obter_config
from app.db.models import Base, Evento, Indice, Usuario
from app.db.session import criar_fabrica, criar_motor
from app.dominio.enums import NomeIndice, Perfil
from app.servicos import prontidao

HOJE = date(2026, 12, 11)

CABECALHO = {"NC": "Nível Territorial (Código)", "MN": "Unidade de Medida", "V": "Valor", "D2C": "Variável (Código)", "D2N": "Variável", "D3C": "Mês (Código)"}


def _linha(mes: str, valor: str, variavel: str = "2266", descricao: str = "IPCA - Número-índice (base: dezembro de 1993 = 100)") -> dict:
    return {"NC": "1", "MN": "Número-índice", "V": valor, "D2C": variavel, "D2N": descricao, "D3C": mes}


# Números fictícios, só para o teste: não são os publicados pelo IBGE
SIDRA_IPCA = [CABECALHO, _linha("202510", "7000.0000000000000"), _linha("202610", "7350.0000000000000"), _linha("202611", "...")]


def _transporte(corpo, status: int = 200, pedidos: list | None = None) -> httpx.MockTransport:
    def responder(pedido: httpx.Request) -> httpx.Response:
        if pedidos is not None:
            pedidos.append(str(pedido.url))
        return httpx.Response(status, content=json.dumps(corpo).encode())

    return httpx.MockTransport(responder)


# ------------------------------------------------------------------ IBGE


def test_ler_sidra_traz_numero_mes_e_fonte_com_o_endereco_da_consulta():
    pontos = importacao.ler_sidra(NomeIndice.IPCA, SIDRA_IPCA, HOJE)

    assert [(p.competencia, p.numero) for p in pontos] == [(date(2025, 10, 1), Decimal("7000")), (date(2026, 10, 1), Decimal("7350"))]
    assert str(pontos[0].numero) == "7000"  # sem expoente nem zeros à direita
    fonte = pontos[1].fonte
    assert "tabela 1737" in fonte and "11/12/2026" in fonte and fonte.endswith("/t/1737/n1/all/v/2266/p/202610")
    assert len(fonte) <= 500


@pytest.mark.parametrize(
    "corpo, trecho",
    [
        ([], "vazia"),
        ([CABECALHO, _linha("202610", "1.5", variavel="63", descricao="IPCA - Variação mensal")], "não é o número-índice"),
        ([CABECALHO, _linha("202610", "7350.00", variavel="2266", descricao="INPC - Número-índice")], "não é o número-índice do IPCA"),
        ([CABECALHO, _linha("2026", "7350.00")], "mês em formato inesperado"),
        ([CABECALHO, _linha("202611", "...")], "nenhum mês com valor publicado"),
    ],
)
def test_ler_sidra_recusa_o_que_nao_e_o_numero_indice_pedido(corpo, trecho):
    with pytest.raises(ErroDeBaseCurada, match=trecho):
        importacao.ler_sidra(NomeIndice.IPCA, corpo, HOJE)


def test_buscar_no_ibge_consulta_a_tabela_da_serie():
    pedidos: list[str] = []
    pontos = importacao.buscar_no_ibge(NomeIndice.IPCA, 14, HOJE, _transporte(SIDRA_IPCA, pedidos=pedidos))
    assert len(pontos) == 2
    assert pedidos == ["https://apisidra.ibge.gov.br/values/t/1737/n1/all/v/2266/p/last%2014?formato=json"]

    with pytest.raises(ErroDeBaseCurada, match="erro 503"):
        importacao.buscar_no_ibge(NomeIndice.IPCA, 14, HOJE, _transporte({}, status=503))
    with pytest.raises(ErroDeBaseCurada, match="não publica o IGP-M"):
        importacao.buscar_no_ibge(NomeIndice.IGPM, 14, HOJE)
    with pytest.raises(ErroDeBaseCurada, match="1 a 120 meses"):
        importacao.buscar_no_ibge(NomeIndice.IPCA, 0, HOJE)


# ------------------------------------------------------------------ CSV


def test_ler_csv_aceita_os_dois_formatos_de_data_e_de_numero():
    texto = (
        "indice;competencia;numero;fonte\n"
        "IGP-M;2026-10;1.234,567;FGV IBRE, consultado em 05/12/2026 (fictício)\n"
        "igp-m;11/2026;1240.5;FGV IBRE, consultado em 05/12/2026 (fictício)\n"
        ";;;\n"
    )
    pontos = importacao.ler_csv(texto.encode("utf-8-sig"))
    assert [(p.nome, p.competencia, p.numero) for p in pontos] == [
        (NomeIndice.IGPM, date(2026, 10, 1), Decimal("1234.567")),
        (NomeIndice.IGPM, date(2026, 11, 1), Decimal("1240.5")),
    ]
    # separador vírgula também serve, com o número em ponto decimal
    assert importacao.ler_csv("indice,competencia,numero,fonte\nINCC,2026-10,1100.25,FGV (fictício)\n")[0].numero == Decimal("1100.25")


def test_ler_csv_recusa_o_arquivo_inteiro_com_a_lista_dos_erros():
    texto = (
        "indice;competencia;numero;fonte\n"
        "IPCA;2026-10;7350,00;IBGE (fictício)\n"
        "XPTO;2026-10;10;fonte qualquer\n"
        "IPCA;outubro;10;fonte qualquer\n"
        "IPCA;2026-09;zero;fonte qualquer\n"
        "IPCA;2026-08;10;\n"
        "IPCA;10/2026;7350,00;IBGE (fictício)\n"
    )
    with pytest.raises(ErroDeBaseCurada) as erro:
        importacao.ler_csv(texto)
    mensagem = str(erro.value)
    assert "nada foi importado" in mensagem
    for trecho in ("linha 3: índice desconhecido", "linha 4: competência inválida", "linha 5: número-índice inválido", "linha 6: falta a fonte", "linha 7: IPCA de 10/2026 aparece mais de uma vez"):
        assert trecho in mensagem

    with pytest.raises(ErroDeBaseCurada, match="cabeçalho"):
        importacao.ler_csv("nome;mes;valor\nIPCA;2026-10;1\n")
    with pytest.raises(ErroDeBaseCurada, match="grande demais"):
        importacao.ler_csv(b"x" * (importacao.CSV_MAXIMO_BYTES + 1))


# ------------------------------------------------------------------ gravação


def test_importar_grava_sem_conferir_e_nunca_altera_o_que_existe(db, usuarios, config, hoje):
    analista = usuarios["analista"]
    pontos = importacao.ler_sidra(NomeIndice.IPCA, SIDRA_IPCA, hoje)

    primeiro = importacao.importar(db, pontos, analista)
    assert len(primeiro.novos) == 2 and not primeiro.iguais and not primeiro.divergentes
    gravados = db.scalars(select(Indice).order_by(Indice.competencia)).all()
    assert all(i.conferido_em is None and i.conferido_por_id is None for i in gravados)
    assert gravados[0].fonte.startswith("IBGE/SIDRA, tabela 1737")
    assert db.query(Evento).filter_by(acao="INDICE_CADASTRADO", usuario_id=analista.id).count() == 2
    # importado e não conferido: o reajuste continua sem poder ser produzido
    assert next(i for i in prontidao.itens_locais(db, config) if i.nome == "P5 · Reajuste Expresso").situacao == prontidao.ATENCAO

    # a pessoa confere um mês e, depois, alguém importa de novo com um valor diferente
    base_indices.conferir_indice(db, gravados[0], analista, hoje)
    outro = [importacao.Ponto(NomeIndice.IPCA, date(2025, 10, 1), Decimal("7001"), "outra fonte"), pontos[1]]
    segundo = importacao.importar(db, outro, analista)
    assert not segundo.novos and len(segundo.iguais) == 1 and len(segundo.divergentes) == 1
    db.refresh(gravados[0])
    assert gravados[0].valor_numero_indice == Decimal("7000") and gravados[0].conferido_em == hoje  # intacto
    assert "importado 7001, cadastrado 7000" in importacao.texto_das_divergencias(segundo)
    assert "valor diferente do cadastrado (nada foi alterado)" in segundo.resumo()


def test_importar_exige_curador(db, usuarios, hoje):
    with pytest.raises(ErroDeBaseCurada):
        importacao.importar(db, importacao.ler_sidra(NomeIndice.IPCA, SIDRA_IPCA, hoje), usuarios["comercial"])
    assert db.query(Indice).count() == 0


# ------------------------------------------------------------------ telas


def test_tela_importa_do_ibge_e_confere_em_lote(aplicacao, navegador, db, hoje):
    aplicacao.state.transporte_ibge = _transporte(SIDRA_IPCA)
    n = navegador("analista")
    pagina = n.get("/indices").text
    assert "Importar uma série" in pagina and "Buscar no IBGE" in pagina

    resposta = n.post("/indices/importar-ibge", {"ibge_nome": "IPCA", "ibge_meses": "14"})
    assert resposta.status_code == 303
    pagina = n.get("/indices").text
    assert "IPCA do IBGE: 2 cadastrado(s), aguardando conferência" in pagina
    assert "Conferi na fonte os marcados" in pagina and pagina.count('name="ids"') == 2

    # sem marcar nada, nada é conferido
    n.post("/indices/conferir-selecionados", {})
    assert db.query(Indice).filter(Indice.conferido_em.is_not(None)).count() == 0
    assert "Marque na tabela" in n.get("/indices").text

    ids = [str(i) for i in db.scalars(select(Indice.id))]
    n.http.post("/indices/conferir-selecionados", data={"ids": ids, "csrf_token": n.csrf()})
    db.expire_all()
    conferidos = db.scalars(select(Indice)).all()
    assert all(i.conferido_em == hoje for i in conferidos)
    assert {i.conferido_por.email for i in conferidos} == {"analista@licitme.test"}
    assert db.query(Evento).filter_by(acao="INDICE_CONFERIDO").count() == 2
    assert "Conferi na fonte os marcados" not in n.get("/indices").text


def test_tela_mostra_o_erro_do_ibge_e_do_csv(aplicacao, navegador, db):
    aplicacao.state.transporte_ibge = _transporte({}, status=500)
    n = navegador("analista")
    resposta = n.post("/indices/importar-ibge", {"ibge_nome": "INPC", "ibge_meses": "12"})
    assert resposta.status_code == 422 and "O IBGE respondeu com erro 500" in resposta.text

    ruim = "indice;competencia;numero;fonte\nXPTO;2026-10;10;fonte qualquer\n".encode()
    resposta = n.http.post("/indices/importar-csv", data={"csrf_token": n.csrf()}, files={"arquivo": ("serie.csv", ruim, "text/csv")})
    assert resposta.status_code == 422 and "linha 2: índice desconhecido" in resposta.text
    assert db.query(Indice).count() == 0

    bom = "indice;competencia;numero;fonte\nIGP-M;2026-10;1.234,567;FGV IBRE (fictício)\n".encode()
    resposta = n.http.post("/indices/importar-csv", data={"csrf_token": n.csrf()}, files={"arquivo": ("serie.csv", bom, "text/csv")})
    assert resposta.status_code == 303
    assert "Arquivo CSV: 1 cadastrado(s)" in n.get("/indices").text
    assert db.scalars(select(Indice)).one().conferido_em is None


def test_importacao_e_conferencia_em_lote_sao_so_de_curador(aplicacao, navegador, db):
    aplicacao.state.transporte_ibge = _transporte(SIDRA_IPCA)
    n = navegador("comercial")
    assert n.post("/indices/importar-ibge", {"ibge_nome": "IPCA", "ibge_meses": "14"}).status_code == 403
    assert n.post("/indices/conferir-selecionados", {"ids": "1"}).status_code == 403
    assert "Importar uma série" not in n.get("/indices").text
    assert db.query(Indice).count() == 0


# ------------------------------------------------------------------ comando


@pytest.fixture
def banco_cli(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path}/cli.db"
    monkeypatch.setenv("DATABASE_URL", url)
    obter_config.cache_clear()
    motor = criar_motor(url)
    Base.metadata.create_all(motor)
    fabrica = criar_fabrica(motor)
    with fabrica() as db:
        db.add(Usuario(nome="Ana", email="ana@licitme.test", perfil=Perfil.ANALISTA, senha_hash="x", registro_profissional="CRC-AP 001234/O"))
        db.commit()
    yield fabrica
    motor.dispose()
    obter_config.cache_clear()


def test_comando_importa_csv_e_avisa_que_falta_conferir(banco_cli, tmp_path, capsys):
    arquivo = tmp_path / "igpm.csv"
    arquivo.write_text("indice;competencia;numero;fonte\nIGP-M;2026-10;1.234,567;FGV IBRE (fictício)\n", encoding="utf-8")

    cli.main(["importar-indices", "--email", "ana@licitme.test", "--csv", str(arquivo)])
    saida = capsys.readouterr().out
    assert "1 cadastrado(s), aguardando conferência" in saida and "antes de ser conferido" in saida
    with banco_cli() as db:
        assert db.scalars(select(Indice)).one().conferido_em is None

    cli.main(["importar-indices", "--email", "ana@licitme.test", "--csv", str(arquivo)])
    assert "0 cadastrado(s), aguardando conferência; 1 já estava(m) na base" in capsys.readouterr().out


def test_comando_recusa_usuario_desconhecido_e_arquivo_ruim(banco_cli, tmp_path):
    arquivo = tmp_path / "ruim.csv"
    arquivo.write_text("nome;valor\nIPCA;1\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="Usuário não encontrado"):
        cli.main(["importar-indices", "--email", "ninguem@licitme.test", "--csv", str(arquivo)])
    with pytest.raises(SystemExit, match="cabeçalho"):
        cli.main(["importar-indices", "--email", "ana@licitme.test", "--csv", str(arquivo)])
    with pytest.raises(SystemExit, match="Arquivo não encontrado"):
        cli.main(["importar-indices", "--email", "ana@licitme.test", "--csv", str(tmp_path / "nao-existe.csv")])
