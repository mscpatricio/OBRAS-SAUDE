"""Fase 3 — exclusão automática dos brutos (LGPD) e fila de processamento com Redis de verdade."""

from __future__ import annotations

import shutil
import socket
import subprocess
import time
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app import cli
from app.config import obter_config
from app.db.models import Caso, Documento, Evento
from app.dominio.enums import Produto, StatusCaso, StatusDocumento, TipoDocumento
from app.ia.cliente import criar_cliente
from app.ingestao import pipeline, tarefas
from app.ingestao.fila import NOME_DA_FILA, executar
from app.motor.base import somar_meses
from app.servicos import documentos as servico
from app.servicos.casos import abrir_caso, mudar_status
from app.servicos.cofre import Cofre
from app.servicos.lgpd import data_de_exclusao, excluir_brutos_vencidos
from tests.conftest import FIXTURES
from tests.ingestao.apoio import TEXTO_NOTA, pdf_de_texto

S, SD, T = StatusCaso, StatusDocumento, TipoDocumento


@pytest.fixture
def analista(usuarios):
    return usuarios["analista"]


@pytest.fixture
def novo_caso(db, cliente, novo_contrato, analista, hoje):
    def _novo(numero="012/2025") -> Caso:
        caso = abrir_caso(db, cliente=cliente, contrato=novo_contrato(numero=numero, orgao=f"Órgão {numero}"), produto=Produto.P2, analista=analista, usuario=analista, hoje=hoje)
        servico.registrar_termo(db, caso, referencia="Termo assinado, pasta 1", assinado_em=hoje, usuario=analista, hoje=hoje)
        return caso

    return _novo


@pytest.fixture
def com_documentos(db, config, analista, hoje):
    """Envia e processa (IA simulada) os arquivos de exemplo pedidos num caso."""
    cofre = Cofre.da_config(config)

    def _enviar(caso: Caso, *nomes: str) -> list[Documento]:
        docs = []
        for nome in nomes:
            doc = servico.receber_documento(
                db, caso, nome=nome, conteudo=(FIXTURES / nome).read_bytes(), tipo=None, usuario=analista, cofre=cofre, hoje=hoje, limite_bytes=25 * 1024 * 1024
            )
            pipeline.processar(db, doc.id, cofre=cofre, ia=criar_cliente(config), config=config)
            docs.append(doc)
        return docs

    return _enviar


def _encerrar(db, caso: Caso, analista, hoje, ha_dias: int | None = None) -> None:
    """Leva o caso a INDEFERIDO (status final) e, se pedido, recua a data do encerramento."""
    caso.status = S.PROTOCOLADO
    db.commit()
    mudar_status(db, caso, S.INDEFERIDO, analista, hoje)
    if ha_dias is not None:
        caso.encerrado_em = datetime.now(UTC) - timedelta(days=ha_dias)
        db.commit()


# ------------------------------------------------------------------ encerramento do caso


def test_caso_ganha_data_de_encerramento_ao_chegar_a_um_status_final(db, novo_caso, analista, hoje):
    caso = novo_caso()
    assert caso.encerrado_em is None and data_de_exclusao(caso) is None
    caso.status = S.PROTOCOLADO
    db.commit()
    mudar_status(db, caso, S.DEFERIDO, analista, hoje)
    assert caso.encerrado_em is None  # deferido ainda tem aditivo e êxito pela frente
    mudar_status(db, caso, S.ADITIVO_PUBLICADO, analista, hoje)
    mudar_status(db, caso, S.EXITO_COBRADO, analista, hoje)
    assert caso.encerrado_em is not None
    assert data_de_exclusao(caso) == somar_meses(caso.encerrado_em.date(), 12)


# ------------------------------------------------------------------ exclusão automática


def test_brutos_saem_doze_meses_depois_do_encerramento_e_os_campos_ficam(db, novo_caso, com_documentos, analista, hoje):
    """Regra 7: rotina diária que apaga os documentos de casos encerrados há mais de 12 meses."""
    antigo, recente, aberto = novo_caso("1/2024"), novo_caso("2/2025"), novo_caso("3/2026")
    (contrato,) = com_documentos(antigo, "contrato.pdf")
    (do_recente,) = com_documentos(recente, "cct.pdf")
    (do_aberto,) = com_documentos(aberto, "planilha_proposta.pdf")
    _encerrar(db, antigo, analista, hoje, ha_dias=400)
    _encerrar(db, recente, analista, hoje, ha_dias=300)

    assert excluir_brutos_vencidos(db, hoje) == 1
    db.expire_all()
    assert contrato.arquivo_cifrado is None and contrato.texto_cifrado is None and contrato.excluido_em is not None
    assert len(contrato.campos) == 13 and contrato.extraido_json["numero"]["valor"] == "012/2026-SESA"  # o extraído fica
    assert contrato.hash_sha256  # e a prova de integridade também
    for doc in (do_recente, do_aberto):
        assert doc.arquivo_cifrado is not None and doc.excluido_em is None

    evento = db.scalars(select(Evento).where(Evento.acao == "DOCUMENTO_EXCLUIDO_LGPD")).one()
    assert evento.usuario_id is None and evento.entidade_id == contrato.id
    assert evento.detalhes_json["caso_id"] == antigo.id and evento.detalhes_json["sha256"] == contrato.hash_sha256
    assert excluir_brutos_vencidos(db, hoje) == 0  # rodar de novo não repete nada


def test_exclusao_respeita_o_dia_exato_dos_doze_meses(db, novo_caso, com_documentos, analista, hoje):
    caso = novo_caso()
    com_documentos(caso, "contrato.pdf")
    _encerrar(db, caso, analista, hoje)
    limite = data_de_exclusao(caso)
    assert limite == somar_meses(caso.encerrado_em.date(), 12)
    assert excluir_brutos_vencidos(db, limite) == 0  # no dia em que completa 12 meses ainda não
    assert excluir_brutos_vencidos(db, limite + timedelta(days=1)) == 1


def test_depois_da_exclusao_o_arquivo_nao_abre_mais(db, navegador, novo_caso, com_documentos, analista, hoje):
    caso = novo_caso()
    (doc,) = com_documentos(caso, "contrato.pdf")
    _encerrar(db, caso, analista, hoje, ha_dias=400)
    excluir_brutos_vencidos(db, hoje)

    n = navegador("analista")
    assert n.get(f"/documentos/{doc.id}/arquivo").status_code == 404
    assert n.get(f"/documentos/{doc.id}/pagina/1.png").status_code == 404
    pagina = n.get(f"/documentos/{doc.id}").text
    assert "O arquivo bruto deste documento foi excluído" in pagina and "Número do contrato" in pagina
    assert "Baixar o arquivo original" not in pagina
    assert "bruto excluído (LGPD)" in n.get(f"/casos/{caso.id}").text


def test_folha_validada_e_mascarada_na_exclusao_e_a_nao_validada_perde_os_campos(db, novo_caso, com_documentos, analista, hoje):
    """Nenhum nome de empregado sobrevive à exclusão, mesmo que ninguém tenha concluído o vínculo."""
    validada, largada = novo_caso("1/2024"), novo_caso("2/2024")
    (folha_validada,) = com_documentos(validada, "folha.pdf")
    for campo in [c for c in folha_validada.campos if c.pendente]:
        servico.validar_campo(db, campo, digitado="", nao_consta=True, usuario=analista, hoje=hoje)
    assert folha_validada.status is SD.VALIDADO and folha_validada.mascarado_em is None
    (folha_largada,) = com_documentos(largada, "folha.pdf")
    assert folha_largada.status is SD.EXTRAIDO
    _encerrar(db, validada, analista, hoje, ha_dias=400)
    _encerrar(db, largada, analista, hoje, ha_dias=400)

    assert excluir_brutos_vencidos(db, hoje) == 2
    db.expire_all()
    assert folha_validada.mascarado_em is not None and len(folha_validada.campos) == 41
    assert [c.valor for c in folha_validada.campos if c.pessoal][0] == "A. B. M. L."
    assert folha_largada.campos == [] and folha_largada.extraido_json is None
    for folha in (folha_validada, folha_largada):
        assert folha.arquivo_cifrado is None and folha.texto_cifrado is None
        assert "Monteiro" not in str(folha.extraido_json) and all("Monteiro" not in (c.valor or "") for c in folha.campos)


def test_rotina_pela_linha_de_comando(db, config, novo_caso, com_documentos, analista, hoje, monkeypatch, capsys):
    caso = novo_caso()
    com_documentos(caso, "contrato.pdf", "cct.pdf")
    _encerrar(db, caso, analista, hoje, ha_dias=400)
    monkeypatch.setenv("DATABASE_URL", config.database_url)
    obter_config.cache_clear()
    try:
        cli.main(["lgpd-excluir"])
        assert "Documentos brutos excluídos: 2" in capsys.readouterr().out
        cli.main(["lgpd-excluir"])
        assert "Documentos brutos excluídos: 0" in capsys.readouterr().out
    finally:
        obter_config.cache_clear()


# ------------------------------------------------------------------ fila


def test_executar_sem_chave_de_cifra_marca_falha_em_vez_de_estourar(db, aplicacao, config, novo_caso, analista, hoje):
    caso = novo_caso()
    doc = servico.receber_documento(
        db, caso, nome="n.pdf", conteudo=pdf_de_texto(TEXTO_NOTA), tipo=None, usuario=analista, cofre=Cofre.da_config(config), hoje=hoje, limite_bytes=10**7
    )
    sem_chave = config.model_copy(update={"fernet_key": ""})
    executar(aplicacao.state.fabrica, sem_chave, doc.id)
    db.refresh(doc)
    assert doc.status is SD.FALHOU and "FERNET_KEY não está configurada" in doc.erro


@pytest.fixture
def redis_de_teste(tmp_path):
    """Sobe um redis-server só para o teste, numa porta livre."""
    if shutil.which("redis-server") is None:
        pytest.skip("redis-server não instalado")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        porta = s.getsockname()[1]
    processo = subprocess.Popen(
        ["redis-server", "--port", str(porta), "--bind", "127.0.0.1", "--save", "", "--appendonly", "no", "--dir", str(tmp_path)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"redis://127.0.0.1:{porta}/0"
    try:
        from redis import Redis

        conexao = Redis.from_url(url)
        for _ in range(50):
            try:
                conexao.ping()
                break
            except Exception:
                time.sleep(0.1)
        else:
            pytest.fail("o redis-server de teste não subiu")
        yield url
    finally:
        processo.terminate()
        processo.wait(timeout=10)


def test_modo_rq_enfileira_no_redis_e_o_worker_processa(navegador, db, aplicacao, config, novo_caso, redis_de_teste, monkeypatch):
    """Produção: o upload só enfileira; quem lê, classifica e extrai é o worker do RQ."""
    from redis import Redis
    from rq import Queue, SimpleWorker

    caso = novo_caso()
    aplicacao.state.config.fila_modo = "rq"
    aplicacao.state.config.redis_url = redis_de_teste
    n = navegador("analista")
    n.post(f"/casos/{caso.id}/documentos", {"tipo": ""}, files=[("arquivos", ("contrato.pdf", (FIXTURES / "contrato.pdf").read_bytes(), "application/pdf"))])

    doc = db.scalars(select(Documento)).one()
    assert doc.status is SD.NA_FILA  # a requisição não processou nada
    conexao = Redis.from_url(redis_de_teste)
    fila = Queue(NOME_DA_FILA, connection=conexao)
    assert fila.count == 1 and fila.jobs[0].func_name == "app.ingestao.tarefas.processar_documento"
    assert fila.jobs[0].args == (doc.id,)  # na fila vai só o número do documento, nunca o conteúdo
    assert 'hx-trigger="every 2s"' in n.get(f"/casos/{caso.id}").text

    # o worker lê a configuração do ambiente, como em produção
    for nome, valor in {
        "DATABASE_URL": config.database_url, "FERNET_KEY": config.fernet_key, "IA_MODO": "simulada",
        "IA_SIMULADA_DIR": config.ia_simulada_dir, "REDIS_URL": redis_de_teste,
    }.items():  # fmt: skip
        monkeypatch.setenv(nome, valor)
    obter_config.cache_clear()
    tarefas._fabrica.cache_clear()
    try:
        assert SimpleWorker([fila], connection=conexao).work(burst=True)
    finally:
        obter_config.cache_clear()
        tarefas._fabrica.cache_clear()

    assert fila.count == 0 and fila.failed_job_registry.count == 0
    db.refresh(doc)
    db.refresh(caso)
    assert doc.status is SD.EXTRAIDO and doc.tipo is T.CONTRATO and len(doc.campos) == 13
    assert caso.status is S.VALIDACAO_CAMPOS
