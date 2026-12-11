"""Prontidão: o relatório do que falta para o primeiro dossiê real — serviço, tela e comando."""

from __future__ import annotations

import smtplib
from datetime import timedelta
from zoneinfo import ZoneInfo

import pytest
from cryptography.fernet import Fernet

from app import cli
from app.config import Config, obter_config
from app.db.models import Base, Evento, Usuario
from app.db.session import criar_fabrica, criar_motor
from app.dominio.enums import Perfil
from app.ia.cliente import ErroIA
from app.radar import pncp
from app.servicos import prontidao
from app.servicos.prontidao import ATENCAO, FALHA, OK
from tests.producao.apoio import cadastrar_aliquotas, cadastrar_indices, cadastrar_jornada, cadastrar_normas


FUSO = ZoneInfo("America/Belem")


def _item(itens, nome):
    achados = [i for i in itens if i.nome == nome]
    assert len(achados) == 1, f"{nome}: {[i.nome for i in itens]}"
    return achados[0]


# ------------------------------------------------------------------ serviço


def test_banco_vazio_aponta_o_que_falta(db, config, usuarios):
    itens = prontidao.itens_locais(db, config)

    assert _item(itens, "Cifra dos documentos (FERNET_KEY)").situacao == OK
    assert _item(itens, "Sessão (SECRET_KEY)").situacao == OK
    assert _item(itens, "Geração de PDF (WeasyPrint)").situacao == OK
    # a IA simulada e o PNCP gravado servem para testar, não para um caso real
    assert _item(itens, "IA (Anthropic)").situacao == ATENCAO
    assert _item(itens, "Radar (PNCP)").situacao == ATENCAO
    # o banco de teste é criado direto dos modelos, sem as migrações
    assert _item(itens, "Migrações").situacao == ATENCAO
    normas = _item(itens, "Normas")
    assert normas.situacao == FALHA and "redator não escreve" in normas.detalhe and normas.onde == "/normas"
    for produto in ("P2 · Repactuação", "P3 · Impacto do fim da escala 6x1", "P4 · Reequilíbrio tributário", "P5 · Reajuste Expresso"):
        item = _item(itens, produto)
        assert item.situacao == ATENCAO and "normas conferidas" in item.detalhe
    assert _item(itens, "Administrador").situacao == OK
    assert _item(itens, "Quem aprova o dossiê").situacao == OK
    assert _item(itens, "lgpd-excluir").situacao == ATENCAO
    assert prontidao.resumo(itens)[FALHA] == 1


def test_base_curada_conferida_libera_os_produtos(db, config, usuarios, hoje):
    analista = usuarios["analista"]
    cadastrar_normas(db, hoje=hoje)
    cadastrar_jornada(db, analista, hoje=hoje)
    cadastrar_aliquotas(db, analista, hoje=hoje)
    cadastrar_indices(db, analista, hoje=hoje)

    itens = prontidao.itens_locais(db, config)

    # as normas de teste não cobrem a lista inteira do roteiro: segue o aviso, sem falha
    normas = _item(itens, "Normas")
    assert normas.situacao == ATENCAO and "ainda não cadastrada" in normas.detalhe
    for produto in ("P2 · Repactuação", "P3 · Impacto do fim da escala 6x1", "P4 · Reequilíbrio tributário", "P5 · Reajuste Expresso"):
        assert _item(itens, produto).situacao == OK, produto
    assert "IPCA até 10/2026" in _item(itens, "Índices").detalhe
    assert prontidao.resumo(itens)[FALHA] == 0


def test_indice_cadastrado_sem_conferencia_nao_libera_o_reajuste(db, config, usuarios, hoje):
    cadastrar_normas(db, hoje=hoje)
    cadastrar_indices(db, usuarios["analista"], conferir=False, hoje=hoje)

    itens = prontidao.itens_locais(db, config)

    indices = _item(itens, "Índices")
    assert indices.situacao == ATENCAO and "aguardam conferência" in indices.detalhe
    reajuste = _item(itens, "P5 · Reajuste Expresso")
    assert reajuste.situacao == ATENCAO and "doze meses" in reajuste.detalhe


def test_sem_quem_aprove_e_falha(db, config):
    db.add(Usuario(nome="Só Comercial", email="comercial@licitme.test", perfil=Perfil.COMERCIAL, senha_hash="x"))
    db.commit()

    itens = prontidao.itens_locais(db, config)

    assert _item(itens, "Administrador").situacao == FALHA
    aprovador = _item(itens, "Quem aprova o dossiê")
    assert aprovador.situacao == FALHA and "CRC/Corecon" in aprovador.detalhe


def test_configuracao_de_producao_incompleta_e_falha(db, tmp_path):
    config = Config(_env_file=None, ambiente="producao", database_url=f"sqlite:///{tmp_path}/x.db", fernet_key="", secret_key="", pncp_modo="gravado")

    itens = prontidao.itens_locais(db, config)

    # produção exige PostgreSQL (a suíte também roda nele: aí o banco está certo)
    assert _item(itens, "Banco de dados").situacao == (OK if db.get_bind().dialect.name == "postgresql" else FALHA)
    assert _item(itens, "Cifra dos documentos (FERNET_KEY)").situacao == FALHA
    assert _item(itens, "Sessão (SECRET_KEY)").situacao == FALHA
    ia = _item(itens, "IA (Anthropic)")
    assert ia.situacao == FALHA and "ANTHROPIC_API_KEY" in ia.detalhe
    assert _item(itens, "Radar (PNCP)").situacao == FALHA
    assert _item(itens, "Fila de processamento").situacao == ATENCAO


def test_ia_real_sem_chave_e_falha(config, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    sem_chave = config.model_copy(update={"ia_modo": "anthropic", "anthropic_api_key": ""})
    item = prontidao._ia(sem_chave)
    assert item.situacao == FALHA and "ANTHROPIC_API_KEY está vazia" in item.detalhe
    assert prontidao._ia(sem_chave.model_copy(update={"anthropic_api_key": "chave-de-teste"})).situacao == OK


def test_fila_rq_sem_redis_e_falha(config):
    item = prontidao._fila(config.model_copy(update={"fila_modo": "rq", "redis_url": "redis://127.0.0.1:1/0"}))
    assert item.situacao == FALHA and "Redis" in item.detalhe


def test_rotina_registrada_aparece_e_envelhece(db, config, usuarios):
    prontidao.registrar_rotina(db, "lgpd-excluir")
    db.commit()
    assert _item(prontidao.itens_locais(db, config), "lgpd-excluir").situacao == OK

    evento = db.query(Evento).filter_by(acao=prontidao.ACAO_DA_ROTINA).one()
    assert evento.detalhes_json == {"rotina": "lgpd-excluir"}
    depois = config.hoje() + timedelta(days=10)
    item = _item(prontidao._rotinas(db, depois, False, FUSO), "lgpd-excluir")
    assert item.situacao == ATENCAO and "Última execução" in item.detalhe
    # em produção, a exclusão da LGPD parada é falha
    assert _item(prontidao._rotinas(db, depois, True, FUSO), "lgpd-excluir").situacao == FALHA


# ------------------------------------------------------------------ serviços externos (com dublês)


class _IaQueResponde:
    def __init__(self, falha_em: str | None = None):
        self.modelos, self.falha_em = [], falha_em

    def gerar_json(self, **pedido) -> str:
        self.modelos.append(pedido["modelo"])
        if pedido["modelo"] == self.falha_em:
            raise ErroIA(f"Modelo de IA não encontrado: {pedido['modelo']}.")
        return '{"resposta": "pronto"}'


def test_verificar_ia_chama_cada_modelo_uma_vez(config):
    ia = _IaQueResponde()
    itens = prontidao.verificar_ia(config, ia)

    distintos = {config.ia_modelo_classificacao, config.ia_modelo_extracao, config.ia_modelo_redacao, config.ia_modelo_auditoria}
    assert sorted(ia.modelos) == sorted(distintos)
    assert all(i.situacao == OK for i in itens)
    # extração e auditoria usam o mesmo modelo por padrão: um item só, com os dois usos
    assert any("extração, auditoria" in i.nome for i in itens)


def test_verificar_ia_relata_o_modelo_que_falhou(config):
    itens = prontidao.verificar_ia(config, _IaQueResponde(falha_em=config.ia_modelo_redacao))
    falhas = [i for i in itens if i.situacao == FALHA]
    assert len(falhas) == 1 and config.ia_modelo_redacao in falhas[0].nome and "não encontrado" in falhas[0].detalhe


def test_verificar_ia_nao_finge_teste_com_ia_simulada(config):
    (item,) = prontidao.verificar_ia(config)
    assert item.situacao == FALHA and "simulado" in item.detalhe


class _FontePncp:
    def __init__(self, erro: Exception | None = None):
        self.erro, self.fechada, self.pedidos = erro, False, []

    def pagina(self, caminho, cnpj, inicio, fim, pagina):
        self.pedidos.append((caminho, inicio, fim, pagina))
        if self.erro:
            raise self.erro
        return {"data": [{}, {}]}

    def fechar(self):
        self.fechada = True


def test_verificar_pncp(config, hoje):
    fonte = _FontePncp()
    item = prontidao.verificar_pncp(config, hoje, fonte)
    assert item.situacao == OK and "2 contratos" in item.detalhe
    assert fonte.pedidos == [(pncp.POR_PUBLICACAO, hoje - timedelta(days=10), hoje, 1)]

    item = prontidao.verificar_pncp(config, hoje, _FontePncp(pncp.PncpIndisponivel("O PNCP não respondeu depois de 3 tentativas: HTTP 500.")))
    assert item.situacao == FALHA and "HTTP 500" in item.detalhe
    # sem fonte própria, o modo gravado não é teste de verdade
    assert prontidao.verificar_pncp(config, hoje).situacao == FALHA


class _Smtp:
    eventos: list[str] = []

    def __init__(self, host, porta, timeout):
        _Smtp.eventos = [f"conectar {host}:{porta}"]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        _Smtp.eventos.append("sair")

    def ehlo(self):
        pass

    def starttls(self):
        _Smtp.eventos.append("tls")

    def login(self, usuario, senha):
        if senha == "errada":
            raise smtplib.SMTPAuthenticationError(535, b"recusado")
        _Smtp.eventos.append(f"login {usuario}")

    def noop(self):
        _Smtp.eventos.append("noop")


def test_verificar_smtp_nao_envia_mensagem(config):
    assert prontidao.verificar_smtp(config).situacao == FALHA  # nada configurado

    com_smtp = config.model_copy(
        update={"smtp_host": "smtp.licitme.test", "smtp_remetente": "alertas@licitme.test", "smtp_usuario": "alertas", "smtp_senha": "certa"}
    )
    item = prontidao.verificar_smtp(com_smtp, _Smtp)
    assert item.situacao == OK and "Nenhuma mensagem foi enviada" in item.detalhe
    assert _Smtp.eventos == ["conectar smtp.licitme.test:587", "tls", "login alertas", "noop", "sair"]

    item = prontidao.verificar_smtp(com_smtp.model_copy(update={"smtp_senha": "errada"}), _Smtp)
    assert item.situacao == FALHA and "recusou" in item.detalhe


# ------------------------------------------------------------------ tela


def test_tela_de_prontidao(navegador, db, usuarios, hoje):
    pagina = navegador("comercial").get("/prontidao")
    assert pagina.status_code == 200
    assert "Sem norma conferida o redator não escreve nenhum texto" in pagina.text
    assert "Há falha que impede a produção" in pagina.text
    assert "python -m app.cli verificar --tudo" in pagina.text
    assert 'href="/prontidao"' in pagina.text  # item no menu

    cadastrar_normas(db, hoje=hoje)
    pagina = navegador("analista").get("/prontidao")
    assert "Há falha que impede a produção" not in pagina.text


def test_tela_exige_login(navegador):
    assert navegador().get("/prontidao").status_code == 303


# ------------------------------------------------------------------ comando


@pytest.fixture
def banco_cli(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path}/cli.db"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("FERNET_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("SECRET_KEY", "chave-de-teste")
    monkeypatch.setenv("IA_MODO", "simulada")
    monkeypatch.setenv("PNCP_MODO", "gravado")
    monkeypatch.setenv("FILA_MODO", "local")
    monkeypatch.setenv("AMBIENTE", "desenvolvimento")
    for variavel in ("SMTP_HOST", "WHATSAPP_URL"):
        monkeypatch.delenv(variavel, raising=False)
    obter_config.cache_clear()
    motor = criar_motor(url)
    Base.metadata.create_all(motor)
    yield criar_fabrica(motor)
    motor.dispose()
    obter_config.cache_clear()


def test_comando_verificar_sai_com_erro_enquanto_houver_falha(banco_cli, capsys):
    with pytest.raises(SystemExit) as saida:
        cli.main(["verificar"])
    assert saida.value.code == 1
    texto = capsys.readouterr().out
    assert "Servidor" in texto and "Base curada" in texto and "Equipe" in texto
    assert "[ FALHA ] Normas:" in texto and "[ FALHA ] Administrador:" in texto
    assert "[  OK   ] Cifra dos documentos (FERNET_KEY):" in texto
    assert "com falha." in texto


def test_comando_verificar_passa_com_o_minimo_e_testa_o_que_foi_pedido(banco_cli, capsys, hoje_do_cli):
    with banco_cli() as db:
        admin = Usuario(nome="Ana", email="ana@licitme.test", perfil=Perfil.ADMIN, senha_hash="x", registro_profissional="CRC-AP 001234/O")
        db.add(admin)
        db.commit()
        cadastrar_normas(db, hoje=hoje_do_cli)

    cli.main(["verificar"])
    texto = capsys.readouterr().out
    assert " 0 com falha." in texto and "Serviços externos" not in texto

    # pedir o teste da IA com a IA simulada é falha: não há chamada real para testar
    with pytest.raises(SystemExit):
        cli.main(["verificar", "--ia"])
    assert "Serviços externos" in capsys.readouterr().out


@pytest.fixture
def hoje_do_cli(banco_cli):
    return obter_config().hoje()


def test_rotina_pelo_comando_fica_registrada(banco_cli, capsys):
    cli.main(["lgpd-excluir"])
    cli.main(["gestao-mensal"])
    with banco_cli() as db:
        rotinas = [e.detalhes_json["rotina"] for e in db.query(Evento).filter_by(acao=prontidao.ACAO_DA_ROTINA).order_by(Evento.id)]
        assert rotinas == ["lgpd-excluir", "gestao-mensal"]
        itens = prontidao.itens_locais(db, obter_config())
    assert _item(itens, "lgpd-excluir").situacao == OK
    assert _item(itens, "gestao-mensal").situacao == OK
    assert _item(itens, "gestao-diaria").situacao == ATENCAO
