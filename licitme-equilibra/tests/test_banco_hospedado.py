"""Banco hospedado (Supabase e similares): conexão por pooler e trava contra a API de dados."""

import pytest
from sqlalchemy import text

from app.db import blindagem
from app.db.session import conexao_postgres, criar_motor, pooler_por_transacao
from app.servicos import prontidao


def test_pooler_por_transacao_dispensa_comandos_preparados():
    sessao = "postgresql+psycopg://postgres.abc:s@aws-0-sa-east-1.pooler.supabase.com:5432/postgres"
    transacao = "postgresql+psycopg://postgres.abc:s@aws-0-sa-east-1.pooler.supabase.com:6543/postgres"
    assert not pooler_por_transacao(sessao) and not pooler_por_transacao("postgresql+psycopg://u:s@db:5432/b")
    assert pooler_por_transacao(transacao) and pooler_por_transacao(sessao + "?pgbouncer=true")

    assert conexao_postgres(sessao) == (conexao_postgres(sessao)[0], {})
    for url in (transacao, sessao + "?pgbouncer=true", transacao + "?sslmode=require&pgbouncer=true"):
        final, argumentos = conexao_postgres(url)
        assert argumentos == {"prepare_threshold": None} and "pgbouncer" not in final.query, url
    assert conexao_postgres(transacao + "?sslmode=require&pgbouncer=true")[0].query == {"sslmode": "require"}
    criar_motor(transacao).dispose()  # o motor é montado sem conectar


def test_em_banco_que_nao_e_do_supabase_a_trava_nao_faz_nada(db, config):
    if db.get_bind().dialect.name == "postgresql" and db.scalar(text("SELECT 1 FROM pg_roles WHERE rolname = 'anon'")):
        pytest.skip("este banco de teste tem os papéis do Supabase")
    assert blindagem.tabelas_expostas(db) is None
    assert "nada a fechar" in blindagem.blindar(db)
    assert not [i for i in prontidao.itens_locais(db, config) if "Supabase" in i.nome]


def test_no_supabase_as_tabelas_ficam_fechadas_para_a_api(db, config):
    """Só roda com EQUILIBRA_TESTE_DATABASE_URL apontando para um PostgreSQL em que se possa criar papéis."""
    if db.get_bind().dialect.name != "postgresql":
        pytest.skip("precisa de PostgreSQL")
    try:
        for papel in ("anon", "authenticated", "service_role"):
            if not db.scalar(text("SELECT 1 FROM pg_roles WHERE rolname = :p"), {"p": papel}):
                db.execute(text(f"CREATE ROLE {papel} NOLOGIN"))
        # o que o Supabase faz com toda tabela nova do esquema public
        db.execute(text("GRANT ALL ON ALL TABLES IN SCHEMA public TO anon, authenticated, service_role"))
        db.commit()
    except Exception:
        db.rollback()
        pytest.skip("o usuário do banco de teste não pode criar papéis")

    expostas = blindagem.tabelas_expostas(db)
    assert {"usuarios", "documentos", "campos_extraidos", "eventos"} <= set(expostas)
    item = next(i for i in prontidao.itens_locais(db, config) if i.nome == "API de dados do Supabase")
    assert item.situacao == prontidao.FALHA and "ao alcance da API pública" in item.detalhe

    assert "tabelas fechadas para a API de dados" in blindagem.blindar(db)
    assert blindagem.tabelas_expostas(db) == []
    assert "tabelas fechadas" in blindagem.blindar(db)  # pode rodar de novo
    item = next(i for i in prontidao.itens_locais(db, config) if i.nome == "API de dados do Supabase")
    assert item.situacao == prontidao.OK
    for papel in ("anon", "authenticated", "service_role"):
        with pytest.raises(Exception, match="permission denied"):
            db.execute(text(f"SET LOCAL ROLE {papel}"))
            db.execute(text("SELECT count(*) FROM usuarios"))
        db.rollback()
    # o dono das tabelas (a aplicação) continua lendo e gravando
    assert db.scalar(text("SELECT count(*) FROM usuarios")) == 0


def test_saude_responde_sem_login_e_consulta_o_banco(aplicacao):
    from tests.conftest import Navegador

    resposta = Navegador(aplicacao).get("/saude")
    assert (resposta.status_code, resposta.text) == (200, "ok")
    assert "set-cookie" not in resposta.headers


def test_saude_avisa_quando_o_banco_nao_responde(aplicacao):
    from tests.conftest import Navegador

    def _sem_banco():
        raise RuntimeError("banco fora do ar")

    aplicacao.state.fabrica = _sem_banco
    resposta = Navegador(aplicacao).get("/saude")
    assert (resposta.status_code, resposta.text) == (503, "banco indisponível")
