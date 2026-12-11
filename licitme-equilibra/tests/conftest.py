"""Infraestrutura de teste: aplicação com SQLite temporário e um "navegador" que cuida do CSRF."""

from __future__ import annotations

import os
import re
from datetime import date, timedelta
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.config import Config
from app.db.models import Base, Cliente, Contrato, Orgao, Usuario
from app.dominio.enums import CategoriaContrato, Esfera, Perfil
from app.dominio.validadores import chave_orgao, digitos_verificadores_cnpj
from app.main import criar_app
from app.servicos.auth import gerar_hash

FIXTURES = Path(__file__).parent / "fixtures"
SENHA = "senha-de-teste-123"
CNPJ_VALIDO = "11.222.333/0001-81"


@pytest.fixture
def config(tmp_path) -> Config:
    """SQLite temporário por teste. Para rodar a suíte no PostgreSQL (banco descartável!):
    EQUILIBRA_TESTE_DATABASE_URL=postgresql+psycopg://usuario@host/banco_de_teste pytest"""
    url = os.environ.get("EQUILIBRA_TESTE_DATABASE_URL") or f"sqlite:///{tmp_path}/teste.db"
    return Config(
        _env_file=None,
        database_url=url,
        secret_key="chave-de-teste",
        fernet_key=Fernet.generate_key().decode(),
        ia_modo="simulada",
        ia_simulada_dir=str(FIXTURES / "respostas_ia"),
        fila_modo="local",
        # o radar nunca consulta o PNCP nos testes: lê respostas gravadas (dados fictícios)
        pncp_modo="gravado",
        pncp_gravado_dir=str(FIXTURES / "pncp"),
    )


@pytest.fixture
def aplicacao(config):
    app = criar_app(config)
    Base.metadata.drop_all(app.state.motor)
    Base.metadata.create_all(app.state.motor)
    yield app
    app.state.motor.dispose()


@pytest.fixture
def db(aplicacao):
    with aplicacao.state.fabrica() as sessao:
        yield sessao


@pytest.fixture
def hoje(config) -> date:
    return config.hoje()


@pytest.fixture
def usuarios(db) -> dict[str, Usuario]:
    """Um usuário de cada perfil, todos com a senha SENHA."""
    hash_senha = gerar_hash(SENHA)
    criados = {}
    for perfil in Perfil:
        u = Usuario(
            nome=f"{perfil.value.capitalize()} Teste",
            email=f"{perfil.value}@licitme.test",
            perfil=perfil,
            senha_hash=hash_senha,
            registro_profissional="CRC-AP 001234/O" if perfil is Perfil.ANALISTA else None,
        )
        db.add(u)
        criados[perfil.value] = u
    db.commit()
    return criados


class Navegador:
    """TestClient que envia o token CSRF como um navegador enviaria."""

    def __init__(self, app):
        self.http = TestClient(app, follow_redirects=False)

    def get(self, url: str, **kw):
        return self.http.get(url, **kw)

    def csrf(self) -> str:
        pagina = self.http.get("/login", follow_redirects=True).text
        return re.search(r'name="csrf_token" value="([^"]+)"', pagina).group(1)

    def post(self, url: str, dados: dict | None = None, **kw):
        return self.http.post(url, data={**(dados or {}), "csrf_token": self.csrf()}, **kw)

    def entrar(self, perfil: str):
        resposta = self.post("/login", {"email": f"{perfil}@licitme.test", "senha": SENHA})
        assert resposta.status_code == 303, resposta.text
        return self


@pytest.fixture
def navegador(aplicacao, usuarios):
    def _novo(perfil: str | None = None) -> Navegador:
        n = Navegador(aplicacao)
        return n.entrar(perfil) if perfil else n

    return _novo


@pytest.fixture
def cliente(db) -> Cliente:
    c = Cliente(razao_social="Amapá Serviços Gerais Ltda", cnpj=CNPJ_VALIDO)
    db.add(c)
    db.commit()
    return c


def cnpj_de_teste(n: int) -> str:
    """CNPJ válido e distinto para cada n."""
    base = f"{90000000 + n:08d}0001"
    return base + digitos_verificadores_cnpj(base)


@pytest.fixture
def novo_orgao(db):
    """Devolve o órgão com esse nome, criando-o (com CNPJ válido) se ainda não existir."""

    def _novo(nome="Secretaria de Estado da Saúde", sigla=None) -> Orgao:
        orgao = db.scalar(select(Orgao).where(Orgao.nome_chave == chave_orgao(nome)))
        if orgao is None:
            orgao = Orgao(nome=nome, sigla=sigla, cnpj=cnpj_de_teste(db.scalar(select(func.count(Orgao.id))) + 1))
            db.add(orgao)
            db.commit()
        return orgao

    return _novo


@pytest.fixture
def novo_contrato(db, cliente, hoje, novo_orgao):
    def _novo(orgao="Secretaria de Estado da Saúde", numero="012/2025", fim_em_dias=200, **extra) -> Contrato:
        c = Contrato(
            cliente_id=cliente.id,
            orgao_id=novo_orgao(orgao).id,
            esfera=Esfera.ESTADUAL,
            numero=numero,
            objeto="Serviços continuados de limpeza e conservação",
            categoria=CategoriaContrato.MAO_OBRA_DEDICADA,
            inicio_vigencia=hoje - timedelta(days=165),
            fim_vigencia=hoje + timedelta(days=fim_em_dias),
            **extra,
        )
        db.add(c)
        db.commit()
        return c

    return _novo
