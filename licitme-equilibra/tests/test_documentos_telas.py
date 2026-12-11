"""Fase 3 — telas dos documentos: permissões, upload, lado a lado e log de acessos."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.db.models import CampoExtraido, Caso, Documento, Evento
from app.dominio.enums import Produto, StatusCaso, StatusDocumento, TipoDocumento
from app.servicos.casos import abrir_caso
from tests.conftest import FIXTURES
from tests.ingestao.apoio import pdf_de_texto

S, SD, T = StatusCaso, StatusDocumento, TipoDocumento


@pytest.fixture
def caso(db, cliente, novo_contrato, usuarios, hoje) -> Caso:
    analista = usuarios["analista"]
    return abrir_caso(db, cliente=cliente, contrato=novo_contrato(), produto=Produto.P2, analista=analista, usuario=analista, hoje=hoje)


def _arquivo(nome: str, conteudo: bytes | None = None, mime="application/pdf"):
    return ("arquivos", (nome, conteudo if conteudo is not None else (FIXTURES / nome).read_bytes(), mime))


def _registrar_termo(n, caso, hoje):
    r = n.post(f"/casos/{caso.id}/termo", {"referencia": "Termo assinado por João Lima, pasta 12", "assinado_em": hoje.isoformat()})
    assert r.status_code == 303
    return r


def _enviar(n, caso, *arquivos, tipo=""):
    return n.post(f"/casos/{caso.id}/documentos", {"tipo": tipo}, files=list(arquivos))


def _acoes(db, doc_id: int) -> list[str]:
    db.expire_all()
    return [e.acao for e in db.scalars(select(Evento).where(Evento.entidade == "documento", Evento.entidade_id == doc_id).order_by(Evento.id))]


@pytest.fixture
def com_contrato(navegador, db, caso, hoje):
    """Navegador do analista e o contrato de exemplo já enviado e processado."""
    n = navegador("analista")
    _registrar_termo(n, caso, hoje)
    assert _enviar(n, caso, _arquivo("contrato.pdf")).status_code == 303
    doc = db.scalars(select(Documento)).one()
    return n, doc


# ------------------------------------------------------------------ tela do caso


def test_tela_do_caso_pede_o_termo_antes_de_oferecer_o_envio(navegador, db, caso, hoje):
    n = navegador("analista")
    pagina = n.get(f"/casos/{caso.id}").text
    assert "Termo de confidencialidade do cliente" in pagina and 'name="arquivos"' not in pagina

    _registrar_termo(n, caso, hoje)
    pagina = n.get(f"/casos/{caso.id}").text
    assert "Termo assinado por João Lima, pasta 12" in pagina and "registrado por Analista Teste" in pagina
    assert 'name="arquivos"' in pagina and 'enctype="multipart/form-data"' in pagina
    assert "Nenhum documento enviado." in pagina
    assert "IA simulada" in pagina  # ninguém confunde a demonstração com extração real


def test_envio_sem_termo_e_recusado_tambem_pela_rota(navegador, db, caso):
    n = navegador("analista")
    assert _enviar(n, caso, _arquivo("contrato.pdf")).status_code == 303
    assert db.scalar(select(Documento)) is None
    assert "Registre o termo de confidencialidade" in n.get(f"/casos/{caso.id}").text


def test_termo_com_data_invalida_volta_com_aviso(navegador, db, caso):
    n = navegador("analista")
    n.post(f"/casos/{caso.id}/termo", {"referencia": "Termo do cliente", "assinado_em": "ontem"})
    assert "Informe a data de assinatura do termo." in n.get(f"/casos/{caso.id}").text
    db.refresh(caso)
    assert not caso.termo_registrado


def test_upload_processa_em_segundo_plano_e_o_caso_chega_a_validacao(com_contrato, db, caso):
    n, doc = com_contrato
    assert doc.status is SD.EXTRAIDO and doc.tipo is T.CONTRATO and doc.paginas == 2 and len(doc.campos) == 13
    db.refresh(caso)
    assert caso.status is S.VALIDACAO_CAMPOS
    pagina = n.get(f"/casos/{caso.id}").text
    assert "1 documento(s) recebido(s) e cifrado(s)" in pagina
    assert f'href="/documentos/{doc.id}"' in pagina and "contrato.pdf" in pagina
    assert "13</span> campos extraídos" in pagina and "76,9%" in pagina  # 10 de 13
    assert "3 campo(s) aguardando validação." in pagina and "Concluir validação" not in pagina
    assert "hx-trigger" not in pagina.split('id="lista-documentos"')[1].split(">")[0]  # nada em andamento: sem consulta periódica


def test_varios_arquivos_de_uma_vez_e_os_recusados_sao_explicados(navegador, db, caso, hoje):
    n = navegador("analista")
    _registrar_termo(n, caso, hoje)
    _enviar(
        n, caso,
        _arquivo("contrato.pdf"),
        _arquivo("planilha.xlsx", b"PK\x03\x04 conteudo", "application/pdf"),  # extensão e MIME não enganam
        _arquivo("copia-do-contrato.pdf", (FIXTURES / "contrato.pdf").read_bytes()),
        _arquivo("cct.pdf"),
    )  # fmt: skip
    assert sorted(d.nome_arquivo for d in db.scalars(select(Documento))) == ["cct.pdf", "contrato.pdf"]
    pagina = n.get(f"/casos/{caso.id}").text
    assert "2 documento(s) recebido(s)" in pagina
    assert "planilha.xlsx: Formato não aceito" in pagina and "copia-do-contrato.pdf: Este mesmo arquivo já foi enviado" in pagina


def test_envio_sem_arquivo_e_com_tipo_invalido(navegador, db, caso, hoje):
    n = navegador("analista")
    _registrar_termo(n, caso, hoje)
    assert n.post(f"/casos/{caso.id}/documentos", {"tipo": ""}).status_code == 303
    assert "Escolha ao menos um arquivo." in n.get(f"/casos/{caso.id}").text
    assert _enviar(n, caso, _arquivo("contrato.pdf"), tipo="boleto").status_code == 400
    assert db.scalar(select(Documento)) is None


def test_tipo_informado_no_envio_vale_sobre_a_ia(navegador, db, caso, hoje):
    n = navegador("analista")
    _registrar_termo(n, caso, hoje)
    _enviar(n, caso, _arquivo("edital.pdf", pdf_de_texto("EDITAL DE PREGAO ELETRONICO 10/2026")), tipo="edital")
    doc = db.scalars(select(Documento)).one()
    assert doc.tipo is T.EDITAL and doc.tipo_confianca is None and doc.status is SD.SEM_EXTRACAO
    assert "ainda não têm extração de campos" in n.get(f"/documentos/{doc.id}").text


def test_sem_chave_de_cifra_o_sistema_nao_recebe_documentos(navegador, db, caso, hoje, aplicacao):
    """Regra 7: sem FERNET_KEY nada é gravado — nem em claro."""
    n = navegador("analista")
    _registrar_termo(n, caso, hoje)
    aplicacao.state.config.fernet_key = ""
    _enviar(n, caso, _arquivo("contrato.pdf"))
    assert db.scalar(select(Documento)) is None
    assert "FERNET_KEY não está configurada" in n.get(f"/casos/{caso.id}").text


def test_requisicao_grande_demais_e_cortada_antes_de_ser_lida(navegador, caso, hoje, aplicacao):
    n = navegador("analista")
    _registrar_termo(n, caso, hoje)
    aplicacao.state.config.upload_max_mb = 1
    grande = b"%PDF-" + b"0" * (6 * 1024 * 1024)
    assert _enviar(n, caso, _arquivo("grande.pdf", grande)).status_code == 413


def test_arquivo_acima_do_limite_e_recusado_com_aviso(navegador, db, caso, hoje, aplicacao):
    n = navegador("analista")
    _registrar_termo(n, caso, hoje)
    aplicacao.state.config.upload_max_mb = 1
    _enviar(n, caso, _arquivo("grande.pdf", b"%PDF-" + b"0" * (2 * 1024 * 1024)))
    assert db.scalar(select(Documento)) is None
    assert "grande.pdf: O arquivo passa do limite de 1 MB." in n.get(f"/casos/{caso.id}").text


def test_fila_indisponivel_deixa_o_documento_em_falha_com_explicacao(navegador, db, caso, hoje, aplicacao):
    n = navegador("analista")
    _registrar_termo(n, caso, hoje)
    aplicacao.state.config.fila_modo = "rq"
    aplicacao.state.config.redis_url = "redis://127.0.0.1:1/0"  # porta sem ninguém
    _enviar(n, caso, _arquivo("contrato.pdf"))
    doc = db.scalars(select(Documento)).one()
    assert doc.status is SD.FALHOU and "fila de processamento (Redis) está indisponível" in doc.erro
    assert doc.arquivo_cifrado is not None  # o arquivo ficou guardado: basta reprocessar

    aplicacao.state.config.fila_modo = "local"
    assert n.post(f"/documentos/{doc.id}/reprocessar").status_code == 303
    db.refresh(doc)
    assert doc.status is SD.EXTRAIDO


def test_trecho_da_lista_avisa_quando_o_processamento_termina(com_contrato, db, caso):
    n, doc = com_contrato
    resposta = n.get(f"/casos/{caso.id}/documentos")
    assert resposta.status_code == 200 and resposta.headers["HX-Refresh"] == "true"
    assert resposta.text.lstrip().startswith("<div") or "<html" not in resposta.text  # é só o trecho

    doc.status = SD.PROCESSANDO
    db.commit()
    resposta = n.get(f"/casos/{caso.id}/documentos")
    assert "HX-Refresh" not in resposta.headers and 'hx-trigger="every 2s"' in resposta.text and "Processando" in resposta.text


# ------------------------------------------------------------------ permissões


ROTAS_GET = ["/documentos/{d}", "/documentos/{d}/visor", "/documentos/{d}/pagina/1.png", "/documentos/{d}/arquivo", "/documentos/{d}/situacao", "/casos/{c}/documentos"]
ROTAS_POST = ["/documentos/{d}/reprocessar", "/documentos/{d}/preencher", "/documentos/{d}/mascarar", "/documentos/{d}/remover", "/documentos/{d}/tipo", "/campos/{f}", "/casos/{c}/documentos", "/casos/{c}/concluir-validacao", "/casos/{c}/termo"]


@pytest.mark.parametrize("perfil", ["comercial", "financeiro"])
def test_comercial_e_financeiro_nao_abrem_nem_operam_documentos(com_contrato, navegador, db, caso, perfil):
    """Regra 7: acesso por perfil. Só admin e analista chegam aos documentos."""
    _, doc = com_contrato
    campo_id = doc.campos[0].id
    n = navegador(perfil)
    for rota in ROTAS_GET:
        assert n.get(rota.format(d=doc.id, c=caso.id)).status_code == 403, rota
    for rota in ROTAS_POST:
        assert n.post(rota.format(d=doc.id, c=caso.id, f=campo_id), {"tipo": "cct", "valor": "1"}).status_code == 403, rota
    db.expire_all()
    assert db.get(Documento, doc.id).status is SD.EXTRAIDO and not db.get(CampoExtraido, campo_id).validado
    assert "DOCUMENTO_VISUALIZADO" not in _acoes(db, doc.id) and "DOCUMENTO_BAIXADO" not in _acoes(db, doc.id)

    # veem o caso e a lista, sem link para o conteúdo e sem formulário de envio
    pagina = n.get(f"/casos/{caso.id}").text
    assert "contrato.pdf" in pagina and f'href="/documentos/{doc.id}"' not in pagina
    assert 'name="arquivos"' not in pagina and "Concluir validação" not in pagina


def test_sem_login_ninguem_chega_aos_documentos(com_contrato, navegador, caso):
    _, doc = com_contrato
    anonimo = navegador()
    for rota in ROTAS_GET:
        resposta = anonimo.get(rota.format(d=doc.id, c=caso.id))
        assert resposta.status_code in (303, 401) and b"%PDF" not in resposta.content, rota


def test_post_sem_csrf_e_recusado(com_contrato, db):
    n, doc = com_contrato
    assert n.http.post(f"/documentos/{doc.id}/remover").status_code == 403
    assert n.http.post(f"/campos/{doc.campos[0].id}", data={"valor": "x"}).status_code == 403
    db.expire_all()
    assert db.get(Documento, doc.id) is not None


def test_admin_tambem_opera_documentos(com_contrato, navegador):
    _, doc = com_contrato
    assert navegador("admin").get(f"/documentos/{doc.id}").status_code == 200


def test_documento_inexistente_da_404(navegador):
    n = navegador("analista")
    assert n.get("/documentos/999").status_code == 404 and n.post("/campos/999", {"valor": "1"}).status_code == 404


# ------------------------------------------------------------------ validação lado a lado


def test_tela_de_validacao_mostra_campos_de_um_lado_e_a_pagina_do_outro(com_contrato):
    n, doc = com_contrato
    pagina = n.get(f"/documentos/{doc.id}").text
    assert "Validação de campos" in pagina and "IA simulada" in pagina
    assert "Número do contrato" in pagina and 'value="012/2026-SESA"' in pagina
    assert 'value="42.715,00"' in pagina and 'value="01/03/2026"' in pagina  # formato brasileiro na tela
    assert pagina.count("Aceito automaticamente") == 10 and pagina.count(">Pendente<") == 3
    assert "A IA não encontrou este dado no documento" in pagina  # matriz de riscos
    assert f'src="/documentos/{doc.id}/pagina/1.png"' in pagina and "Página <strong>1</strong> de 2" in pagina
    assert "ver na p. 2" in pagina
    assert doc.hash_sha256[:16] in pagina


def test_visor_troca_de_pagina_e_destaca_o_trecho_do_campo(com_contrato, db):
    n, doc = com_contrato
    campo = next(c for c in doc.campos if c.campo == "valor_mensal")
    visor = n.get(f"/documentos/{doc.id}/visor?pagina={campo.pagina}&campo={campo.id}").text
    assert visor.lstrip().startswith("{#") is False and 'id="visor"' in visor and "<html" not in visor
    assert f'/documentos/{doc.id}/pagina/{campo.pagina}.png?campo={campo.id}' in visor
    assert "de 2" in n.get(f"/documentos/{doc.id}/visor?pagina=99").text  # página fora do intervalo é ajustada

    simples = n.get(f"/documentos/{doc.id}/pagina/{campo.pagina}.png")
    destacada = n.get(f"/documentos/{doc.id}/pagina/{campo.pagina}.png?campo={campo.id}")
    assert simples.status_code == destacada.status_code == 200
    assert simples.headers["content-type"] == "image/png" and simples.content.startswith(b"\x89PNG")
    assert destacada.content != simples.content  # o trecho de origem saiu marcado
    assert simples.headers["cache-control"] == "private, no-store"
    # campo de outro documento ou de outra página não destaca nada
    assert n.get(f"/documentos/{doc.id}/pagina/2.png?campo={campo.id}").content == n.get(f"/documentos/{doc.id}/pagina/2.png").content
    assert n.get(f"/documentos/{doc.id}/pagina/3.png").status_code == 404


def test_validar_campo_pela_tela_com_htmx(com_contrato, db):
    n, doc = com_contrato
    campo = next(c for c in doc.campos if c.campo == "data_orcamento_estimado")
    htmx = {"headers": {"HX-Request": "true"}}

    resposta = n.post(f"/campos/{campo.id}", {"valor": "10 de novembro", "acao": "salvar"}, **htmx)
    assert resposta.status_code == 422
    assert "data fora do formato" in resposta.text and 'value="10 de novembro"' in resposta.text  # o que foi digitado não se perde
    assert 'aria-invalid="true"' in resposta.text

    resposta = n.post(f"/campos/{campo.id}", {"valor": "10/11/2025", "acao": "salvar"}, **htmx)
    assert resposta.status_code == 200 and "<html" not in resposta.text
    assert f'id="campo-{campo.id}"' in resposta.text and "Confirmado por Analista Teste" in resposta.text
    assert 'id="resumo-validacao" hx-swap-oob="true"' in resposta.text  # os contadores acompanham
    db.refresh(campo)
    assert campo.validado and campo.valor == "2025-11-10"

    riscos = next(c for c in doc.campos if c.campo == "matriz_riscos")
    resposta = n.post(f"/campos/{riscos.id}", {"valor": "", "acao": "nao_consta"}, **htmx)
    assert "Não consta por Analista Teste" in resposta.text


def test_validar_campo_sem_javascript_volta_para_a_tela_do_documento(com_contrato, db):
    n, doc = com_contrato
    campo = next(c for c in doc.campos if c.campo == "clausula_prorrogacao")
    resposta = n.post(f"/campos/{campo.id}", {"valor": "Cláusula Terceira, § único", "acao": "salvar"})
    assert resposta.status_code == 303 and resposta.headers["location"] == f"/documentos/{doc.id}#campo-{campo.id}"
    pagina = n.get(f"/documentos/{doc.id}").text
    assert "Corrigido por Analista Teste" in pagina and "Valor extraído pela IA: Cláusula Terceira, parágrafo único" in pagina

    n.post(f"/campos/{campo.id}", {"valor": "", "acao": "salvar"})
    assert "Cláusula de prorrogação: informe um valor" in n.get(f"/documentos/{doc.id}").text


# ------------------------------------------------------------------ log de acessos (quem viu, quem baixou)


def test_ver_e_baixar_o_documento_ficam_no_log(com_contrato, db, usuarios):
    """Regra 7: log de eventos imutável — quem viu, baixou."""
    n, doc = com_contrato
    assert "DOCUMENTO_VISUALIZADO" not in _acoes(db, doc.id)
    n.get(f"/documentos/{doc.id}")
    baixado = n.get(f"/documentos/{doc.id}/arquivo")
    assert baixado.status_code == 200 and baixado.content == (FIXTURES / "contrato.pdf").read_bytes()
    assert baixado.headers["content-type"] == "application/pdf"
    assert "attachment" in baixado.headers["content-disposition"] and "contrato.pdf" in baixado.headers["content-disposition"]

    acoes = _acoes(db, doc.id)
    assert acoes.count("DOCUMENTO_VISUALIZADO") == 1 and acoes.count("DOCUMENTO_BAIXADO") == 1
    evento = db.scalars(select(Evento).where(Evento.acao == "DOCUMENTO_BAIXADO")).one()
    assert evento.usuario_id == usuarios["analista"].id and evento.ip
    pagina = n.get(f"/documentos/{doc.id}").text
    assert "Documento baixado" in pagina and "por Analista Teste" in pagina  # o histórico aparece na tela


def test_imagem_da_pagina_pedida_direto_tambem_registra_quem_viu(com_contrato, navegador, db, usuarios):
    _, doc = com_contrato
    admin = navegador("admin")
    for _ in range(3):  # várias páginas na mesma sessão de trabalho: um registro só
        assert admin.get(f"/documentos/{doc.id}/pagina/1.png").status_code == 200
    vistos = db.scalars(select(Evento).where(Evento.acao == "DOCUMENTO_VISUALIZADO", Evento.entidade_id == doc.id)).all()
    assert [e.usuario_id for e in vistos] == [usuarios["admin"].id]


def test_consulta_de_situacao_nao_mostra_conteudo_nem_enche_o_log(com_contrato, db):
    n, doc = com_contrato
    resposta = n.get(f"/documentos/{doc.id}/situacao")
    assert resposta.status_code == 204 and resposta.content == b"" and resposta.headers["HX-Refresh"] == "true"
    doc.status = SD.NA_FILA
    db.commit()
    assert "HX-Refresh" not in n.get(f"/documentos/{doc.id}/situacao").headers
    assert "Esta página se atualiza sozinha" in n.get(f"/documentos/{doc.id}").text
    assert _acoes(db, doc.id).count("DOCUMENTO_VISUALIZADO") == 1  # só a abertura da tela


# ------------------------------------------------------------------ ações do documento


def test_remover_pela_tela_volta_ao_caso(com_contrato, db, caso):
    n, doc = com_contrato
    resposta = n.post(f"/documentos/{doc.id}/remover")
    assert resposta.status_code == 303 and resposta.headers["location"] == f"/casos/{caso.id}#documentos"
    assert db.scalar(select(Documento)) is None
    assert "Documento removido." in n.get(f"/casos/{caso.id}").text


def test_trocar_o_tipo_pela_tela_refaz_a_extracao(com_contrato, db):
    n, doc = com_contrato
    assert n.post(f"/documentos/{doc.id}/tipo", {"tipo": "edital"}).status_code == 303
    db.refresh(doc)
    assert doc.tipo is T.EDITAL and doc.status is SD.SEM_EXTRACAO and doc.campos == []
    assert n.post(f"/documentos/{doc.id}/tipo", {"tipo": "inexistente"}).status_code == 400


def test_acao_recusada_volta_com_o_motivo(com_contrato, db):
    n, doc = com_contrato
    assert n.post(f"/documentos/{doc.id}/mascarar").headers["location"] == f"/documentos/{doc.id}"
    assert "Só a folha de pagamento tem dados pessoais a mascarar." in n.get(f"/documentos/{doc.id}").text
    n.post(f"/documentos/{doc.id}/preencher")
    assert "só se aplica a documento cujo processamento falhou" in n.get(f"/documentos/{doc.id}").text


def test_concluir_validacao_com_pendencia_e_recusado_pela_rota(com_contrato, db, caso):
    n, _ = com_contrato
    assert n.post(f"/casos/{caso.id}/concluir-validacao").status_code == 303
    db.refresh(caso)
    assert caso.status is S.VALIDACAO_CAMPOS
    assert "A validação não pode ser concluída: 3 campo(s) aguardando validação." in n.get(f"/casos/{caso.id}").text
