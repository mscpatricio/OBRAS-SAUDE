"""Decisões de 12/2026: encerrar caso sem protocolo (para o prazo LGPD começar a contar) e
restringir ao admin o download do original de uma folha já mascarada."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.db.models import Caso, Documento, Evento, Impedimento
from app.dominio.enums import Produto, StatusCaso, StatusDocumento, TipoDocumento
from app.ia.cliente import criar_cliente
from app.ingestao import pipeline
from app.motor.base import somar_meses
from app.servicos import documentos as servico
from app.servicos.casos import (
    ENCERRAVEIS_SEM_PROTOCOLO,
    SUSPENSIVEIS,
    TRANSICOES,
    ErroDeCaso,
    abrir_caso,
    encerrar_caso,
    impedimentos_do_caso,
    mudar_status,
)
from app.servicos.cofre import Cofre
from app.servicos.lgpd import data_de_exclusao, excluir_brutos_vencidos
from tests.conftest import FIXTURES

S, SD, T = StatusCaso, StatusDocumento, TipoDocumento
MOTIVO = "Cliente desistiu do pedido em reunião de 10/12/2026."


@pytest.fixture
def analista(usuarios):
    return usuarios["analista"]


@pytest.fixture
def caso(db, cliente, novo_contrato, analista, hoje) -> Caso:
    caso = abrir_caso(db, cliente=cliente, contrato=novo_contrato(), produto=Produto.P2, analista=analista, usuario=analista, hoje=hoje)
    servico.registrar_termo(db, caso, referencia="Termo assinado, pasta 1", assinado_em=hoje, usuario=analista, hoje=hoje)
    return caso


@pytest.fixture
def folha_mascarada(db, caso, config, analista, hoje) -> Documento:
    cofre = Cofre.da_config(config)
    doc = servico.receber_documento(
        db, caso, nome="folha.pdf", conteudo=(FIXTURES / "folha.pdf").read_bytes(), tipo=None,
        usuario=analista, cofre=cofre, hoje=hoje, limite_bytes=25 * 1024 * 1024,
    )  # fmt: skip
    pipeline.processar(db, doc.id, cofre=cofre, ia=criar_cliente(config), config=config)
    db.refresh(doc)
    for campo in [c for c in doc.campos if c.pendente]:
        servico.validar_campo(db, campo, digitado="130,00" if "horas" in campo.campo else "Sede da SESA", nao_consta=False, usuario=analista, hoje=hoje)
    assert servico.mascarar_folha(db, doc, analista, hoje) == 5
    return doc


# ------------------------------------------------------------------ encerrar sem protocolo


def test_status_novo_e_final_sem_saida_e_fora_das_transicoes_comuns():
    assert S.ENCERRADO_SEM_PROTOCOLO.final and S.ENCERRADO_SEM_PROTOCOLO.rotulo == "Encerrado sem protocolo"
    assert TRANSICOES[S.ENCERRADO_SEM_PROTOCOLO] == frozenset()
    assert all(S.ENCERRADO_SEM_PROTOCOLO not in destinos for destinos in TRANSICOES.values())
    assert S.ENCERRADO_SEM_PROTOCOLO not in SUSPENSIVEIS
    assert ENCERRAVEIS_SEM_PROTOCOLO == {
        S.RASCUNHO, S.AGUARDANDO_DOCUMENTOS, S.EXTRAINDO, S.VALIDACAO_CAMPOS, S.CALCULANDO,
        S.REDIGINDO, S.AUDITANDO, S.REVISAO_HUMANA, S.ENTREGUE,
    }  # fmt: skip


def test_encerrar_exige_motivo_e_registra_quem_quando_e_por_que(db, caso, analista, hoje):
    for curto in ("", "   ", "desistiu"):
        with pytest.raises(ErroDeCaso, match="Informe o motivo"):
            encerrar_caso(db, caso, curto, analista, hoje)
    with pytest.raises(ErroDeCaso, match="no máximo 500"):
        encerrar_caso(db, caso, "x" * 501, analista, hoje)
    assert caso.status is S.AGUARDANDO_DOCUMENTOS and caso.encerrado_em is None

    encerrar_caso(db, caso, f"  {MOTIVO}  ", analista, hoje, ip="10.0.0.9")
    assert caso.status is S.ENCERRADO_SEM_PROTOCOLO and caso.encerrado_em is not None
    evento = db.scalars(select(Evento).where(Evento.acao == "CASO_ENCERRADO_SEM_PROTOCOLO")).one()
    assert evento.usuario_id == analista.id and evento.ip == "10.0.0.9" and evento.entidade_id == caso.id
    assert evento.detalhes_json == {"de": "AGUARDANDO_DOCUMENTOS", "motivo": MOTIVO}

    with pytest.raises(ErroDeCaso, match="não pode ser encerrado sem protocolo"):
        encerrar_caso(db, caso, MOTIVO, analista, hoje)
    with pytest.raises(ErroDeCaso, match="Transição inválida"):
        mudar_status(db, caso, S.EXTRAINDO, analista, hoje)


def test_depois_do_protocolo_o_caso_termina_pela_decisao_do_orgao(db, caso, analista, hoje):
    caso.status = S.PROTOCOLADO
    db.commit()
    with pytest.raises(ErroDeCaso, match="depois do protocolo"):
        encerrar_caso(db, caso, MOTIVO, analista, hoje)
    assert caso.status is S.PROTOCOLADO


def test_so_admin_e_analista_encerram(db, caso, usuarios, hoje):
    for perfil in ("comercial", "financeiro"):
        with pytest.raises(ErroDeCaso, match="Só o admin ou um analista"):
            encerrar_caso(db, caso, MOTIVO, usuarios[perfil], hoje)
    encerrar_caso(db, caso, MOTIVO, usuarios["admin"], hoje)
    assert caso.status is S.ENCERRADO_SEM_PROTOCOLO


def test_caso_suspenso_por_conflito_pode_ser_encerrado(db, caso, analista, hoje):
    """Encerrar é o que resta quando o impedimento não vai cessar; avançar continua proibido."""
    db.add(Impedimento(membro_equipe="Fulano", orgao_id=caso.contrato.orgao_id, motivo="Vínculo", inicio=hoje))
    db.commit()
    assert impedimentos_do_caso(db, caso, hoje)
    with pytest.raises(ErroDeCaso, match="suspenso"):
        mudar_status(db, caso, S.EXTRAINDO, analista, hoje)
    encerrar_caso(db, caso, "Impedimento sem prazo para terminar; cliente avisado.", analista, hoje)
    assert caso.status is S.ENCERRADO_SEM_PROTOCOLO
    assert impedimentos_do_caso(db, caso, hoje) == []  # caso encerrado não fica "suspenso"


def test_encerramento_da_inicio_aos_doze_meses_da_exclusao_dos_brutos(db, caso, folha_mascarada, analista, hoje):
    assert data_de_exclusao(caso) is None
    assert excluir_brutos_vencidos(db, somar_meses(hoje, 60)) == 0  # caso aberto nunca perde os brutos
    encerrar_caso(db, caso, MOTIVO, analista, hoje)
    caso.encerrado_em = datetime(hoje.year, hoje.month, hoje.day, 12, tzinfo=UTC)
    db.commit()
    limite = somar_meses(hoje, 12)
    assert data_de_exclusao(caso) == limite
    assert excluir_brutos_vencidos(db, limite) == 0  # "há mais de 12 meses": no dia exato ainda não
    assert excluir_brutos_vencidos(db, limite + timedelta(days=1)) == 1
    db.refresh(folha_mascarada)
    assert folha_mascarada.arquivo_cifrado is None and folha_mascarada.excluido_em is not None


def test_encerrar_pela_tela(navegador, db, caso):
    n = navegador("analista")
    pagina = n.get(f"/casos/{caso.id}").text
    assert "Encerrar o caso sem protocolo" in pagina and f'action="/casos/{caso.id}/encerrar"' in pagina

    resposta = n.post(f"/casos/{caso.id}/encerrar", {"motivo": "curto"})
    assert resposta.status_code == 303
    assert "Informe o motivo do encerramento" in n.get(f"/casos/{caso.id}").text
    db.refresh(caso)
    assert caso.status is S.AGUARDANDO_DOCUMENTOS

    assert n.post(f"/casos/{caso.id}/encerrar", {"motivo": MOTIVO}).headers["location"] == f"/casos/{caso.id}"
    pagina = n.get(f"/casos/{caso.id}").text
    db.refresh(caso)
    assert caso.status is S.ENCERRADO_SEM_PROTOCOLO
    assert "Encerrado sem protocolo" in pagina and f"Motivo: {MOTIVO}" in pagina
    assert "Encerrar o caso sem protocolo" not in pagina  # não se encerra duas vezes
    assert "nenhuma (caso encerrado)" in pagina
    # caso encerrado sai da fila de produção, mas aparece no filtro "todos"
    assert f"/casos/{caso.id}" not in n.get("/").text
    assert f"/casos/{caso.id}" in n.get("/?status=todos").text


@pytest.mark.parametrize("perfil", ["comercial", "financeiro"])
def test_comercial_e_financeiro_nao_encerram_pela_tela(navegador, db, caso, perfil):
    n = navegador(perfil)
    assert "Encerrar o caso sem protocolo" not in n.get(f"/casos/{caso.id}").text
    assert n.post(f"/casos/{caso.id}/encerrar", {"motivo": MOTIVO}).status_code == 403
    db.refresh(caso)
    assert caso.status is S.AGUARDANDO_DOCUMENTOS


def test_encerrar_sem_csrf_e_recusado(navegador, db, caso):
    n = navegador("analista")
    assert n.http.post(f"/casos/{caso.id}/encerrar", data={"motivo": MOTIVO}).status_code == 403
    db.refresh(caso)
    assert caso.status is S.AGUARDANDO_DOCUMENTOS


# ------------------------------------------------------------------ folha mascarada


def test_original_da_folha_mascarada_so_o_admin_baixa(navegador, db, folha_mascarada, usuarios):
    doc = folha_mascarada
    analista, admin = navegador("analista"), navegador("admin")

    pagina = analista.get(f"/documentos/{doc.id}").text
    assert "Baixar o arquivo original" not in pagina and "só é baixado pelo admin" in pagina
    assert analista.get(f"/documentos/{doc.id}/arquivo").status_code == 403

    assert "Baixar o arquivo original" in admin.get(f"/documentos/{doc.id}").text
    resposta = admin.get(f"/documentos/{doc.id}/arquivo")
    assert resposta.status_code == 200 and resposta.content == (FIXTURES / "folha.pdf").read_bytes()

    por_acao = {
        e.acao: e.usuario_id
        for e in db.scalars(select(Evento).where(Evento.entidade == "documento", Evento.entidade_id == doc.id))
        if e.acao in ("DOCUMENTO_DOWNLOAD_NEGADO", "DOCUMENTO_BAIXADO")
    }
    assert por_acao == {"DOCUMENTO_DOWNLOAD_NEGADO": usuarios["analista"].id, "DOCUMENTO_BAIXADO": usuarios["admin"].id}


def test_folha_ainda_nao_mascarada_o_analista_baixa(navegador, db, caso, config, analista, hoje):
    cofre = Cofre.da_config(config)
    doc = servico.receber_documento(
        db, caso, nome="folha.pdf", conteudo=(FIXTURES / "folha.pdf").read_bytes(), tipo=None,
        usuario=analista, cofre=cofre, hoje=hoje, limite_bytes=25 * 1024 * 1024,
    )  # fmt: skip
    pipeline.processar(db, doc.id, cofre=cofre, ia=criar_cliente(config), config=config)
    assert navegador("analista").get(f"/documentos/{doc.id}/arquivo").status_code == 200


def test_folha_mascarada_nao_volta_a_ter_nomes_por_reprocessamento_ou_troca_de_tipo(db, navegador, folha_mascarada, analista, hoje):
    doc = folha_mascarada
    with pytest.raises(servico.ErroDeDocumento, match="já foram mascarados"):
        servico.reprocessar(db, doc, analista, hoje)
    with pytest.raises(servico.ErroDeDocumento, match="já foram mascarados"):
        servico.definir_tipo(db, doc, T.OUTRO, analista, hoje)
    n = navegador("admin")
    assert n.post(f"/documentos/{doc.id}/reprocessar").status_code == 303
    assert n.post(f"/documentos/{doc.id}/tipo", {"tipo": "outro"}).status_code == 303
    db.refresh(doc)
    assert doc.mascarado_em is not None and doc.tipo is T.FOLHA and doc.status is SD.VALIDADO
    assert [c.valor for c in doc.campos if c.pessoal][:2] == ["A. B. M. L.", "C. E. P."]
    pagina = n.get(f"/documentos/{doc.id}").text
    assert "Trocar o tipo" not in pagina and "Refazer a extração" not in pagina
    # remover continua possível: é o caminho quando a folha está errada
    assert n.post(f"/documentos/{doc.id}/remover").status_code == 303
    db.expire_all()
    assert db.scalar(select(Documento.id)) is None
