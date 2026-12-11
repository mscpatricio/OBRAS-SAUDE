"""As telas da produção: cálculo, dossiê (textos, auditoria, revisão humana) e entrega.

Perfis, CSRF e mensagens de erro — o que o analista vê quando algo não pode ser feito."""

from __future__ import annotations

import io
import json
import zipfile

import pytest
from sqlalchemy import select

from app.db.models import Aprovacao, Entrega, Evento, Texto
from app.dominio.enums import StatusCaso, TipoTexto
from app.entregaveis import pacote
from app.ingestao.fila import ErroDeFila
from app.servicos import calculo as servico_calculo
from app.servicos import producao
from tests.conftest import SENHA
from app.servicos.calculo import TEXTOS_PADRAO
from tests.producao import apoio

S, T = StatusCaso, TipoTexto


def _aviso(n, url: str) -> str:
    """A mensagem que aparece na tela depois do redirecionamento."""
    return n.get(url).text


# ------------------------------------------------------------------ quem entra


@pytest.mark.parametrize("perfil", ["comercial", "financeiro"])
def test_comercial_e_financeiro_nao_operam_a_producao(navegador, db, caso_em_revisao, analista, cofre, perfil):
    caso = caso_em_revisao
    n = navegador(perfil)
    for url in (f"/casos/{caso.id}/calculo", f"/casos/{caso.id}/dossie", f"/casos/{caso.id}/dossie/andamento", f"/casos/{caso.id}/minuta/{pacote.NOME_DOSSIE}"):
        assert n.get(url).status_code == 403, url
    for url, dados in (
        (f"/casos/{caso.id}/calculo", {}),
        (f"/casos/{caso.id}/calculo/concluir", {}),
        (f"/casos/{caso.id}/textos/redigir", {}),
        (f"/casos/{caso.id}/textos/resumo", {"conteudo": "x"}),
        (f"/casos/{caso.id}/auditoria", {}),
        (f"/casos/{caso.id}/voltar", {"destino": "REDIGINDO"}),
        (f"/casos/{caso.id}/aprovar", {"senha": SENHA, "chance": "alta"}),
        (f"/casos/{caso.id}/devolver", {"destino": "REDIGINDO", "observacao": "Corrigir o pedido."}),
    ):
        assert n.post(url, dados).status_code == 403, url
    entrega = producao.aprovar(db, caso, analista, senha=SENHA, chance="alta", observacao=None, cofre=cofre, hoje=apoio.HOJE)
    assert n.get(f"/entregas/{entrega.id}/pacote.zip").status_code == 403
    assert n.post(f"/entregas/{entrega.id}/envio", {"canal": "e-mail"}).status_code == 403
    assert db.scalar(select(Evento).where(Evento.acao == "ENTREGA_BAIXADA")) is None
    # o detalhe do caso continua visível, sem os botões da produção
    detalhe = n.get(f"/casos/{caso.id}")
    assert detalhe.status_code == 200 and "Produção do dossiê" in detalhe.text and f"/casos/{caso.id}/dossie" not in detalhe.text


def test_sem_login_ou_sem_csrf_nada_acontece(navegador, db, caso_em_revisao):
    caso = caso_em_revisao
    anonimo = navegador()
    assert anonimo.get(f"/casos/{caso.id}/dossie").status_code == 303
    assert anonimo.get(f"/casos/{caso.id}/minuta/{pacote.NOME_RESUMO}").status_code == 303
    n = navegador("analista")
    assert n.http.post(f"/casos/{caso.id}/aprovar", data={"senha": SENHA, "chance": "alta"}).status_code == 403
    assert n.http.post(f"/casos/{caso.id}/voltar", data={"destino": "REDIGINDO"}).status_code == 403
    db.refresh(caso)
    assert caso.status is S.REVISAO_HUMANA and db.scalars(select(Aprovacao)).all() == []
    assert n.get("/casos/999/dossie").status_code == 404 and n.get("/casos/999/calculo").status_code == 404
    assert n.get("/entregas/999/pacote.zip").status_code == 404


# ------------------------------------------------------------------ cálculo


def test_tela_do_calculo_mostra_as_rubricas_e_o_resultado_do_motor(navegador, db, caso_calculando):
    caso = caso_calculando
    n = navegador("analista")
    tela = n.get(f"/casos/{caso.id}/calculo").text
    for trecho in ("Salário-base", "Vale-transporte", "Vale-alimentação", "Data provável do aditivo", "nenhum número desta tela vem da IA"):
        assert trecho in tela, trecho
    assert "Resultado do motor" not in tela and "Concluir o cálculo" not in tela
    resposta = n.post(f"/casos/{caso.id}/calculo", apoio.formulario_do_exemplo(servico_calculo.ler_documentos(caso)))
    assert resposta.status_code == 303 and resposta.headers["location"] == f"/casos/{caso.id}/calculo#resultado"
    tela = n.get(f"/casos/{caso.id}/calculo").text
    for trecho in ("3.043,20", "36.518,40", "45.758,20", "7,12", "Concluir o cálculo e ir para a redação", "planilha_proposta.pdf"):
        assert trecho in tela, trecho
    # a situação de cada rubrica aparece com o mesmo rótulo da planilha entregue, não o código interno
    assert "Alterado pela CCT" in tela and "Reflexo" in tela and "alterado_pela_cct" not in tela
    detalhe = n.get(f"/casos/{caso.id}").text
    assert "Produção do dossiê" in detalhe and "R$ 3.043,20" in detalhe and f"/casos/{caso.id}/calculo" in detalhe


def test_erro_no_calculo_volta_a_tela_com_o_que_foi_digitado(navegador, db, caso_calculando):
    caso = caso_calculando
    n = navegador("analista")
    form = apoio.formulario_do_exemplo(servico_calculo.ler_documentos(caso))
    resposta = n.post(f"/casos/{caso.id}/calculo", {**form, "data_provavel_aditivo": ""})
    assert resposta.status_code == 422 and "Informe a data provável do aditivo." in resposta.text
    assert 'value="220.00"' in resposta.text or 'value="220,00"' in resposta.text  # a parcela fixa digitada continua lá
    resposta = n.post(f"/casos/{caso.id}/calculo", {**form, "data_provavel_aditivo": "amanhã"})
    assert resposta.status_code == 422 and "data inválida" in resposta.text
    assert servico_calculo.ultimo_calculo(db, caso) is None


def test_concluir_o_calculo_dispara_a_redacao_e_avisa_quando_ela_nao_pode_comecar(navegador, db, caso_calculado):
    caso = caso_calculado
    n = navegador("analista")
    # sem norma conferida: o caso segue para a redação, mas a IA não escreve
    resposta = n.post(f"/casos/{caso.id}/calculo/concluir")
    assert resposta.headers["location"] == f"/casos/{caso.id}/dossie"
    tela = _aviso(n, f"/casos/{caso.id}/dossie")
    assert "a redação não começou" in tela and "Não há norma conferida e em vigor" in tela
    db.refresh(caso)
    assert caso.status is S.REDIGINDO and db.scalars(select(Texto)).all() == []
    # com as normas conferidas, "Redigir com a IA" escreve os três
    apoio.cadastrar_normas(db)
    assert n.post(f"/casos/{caso.id}/textos/redigir").status_code == 303
    assert len(db.scalars(select(Texto)).all()) == 3
    assert n.post(f"/casos/{caso.id}/textos/redigir", {"tipo": "inexistente"}).status_code == 400


def test_concluir_com_pendencia_fica_na_tela_do_calculo(navegador, db, caso_calculando):
    n = navegador("analista")
    resposta = n.post(f"/casos/{caso_calculando.id}/calculo/concluir")
    assert resposta.headers["location"] == f"/casos/{caso_calculando.id}/calculo#resultado"
    assert "O cálculo ainda não foi feito." in _aviso(n, f"/casos/{caso_calculando.id}/calculo")
    db.refresh(caso_calculando)
    assert caso_calculando.status is S.CALCULANDO


# ------------------------------------------------------------------ dossiê: textos


def test_tela_do_dossie_na_redacao(navegador, db, caso_redigido):
    caso = caso_redigido
    n = navegador("analista")
    tela = n.get(f"/casos/{caso.id}/dossie").text
    for trecho in (
        "IA simulada.", "Nota técnica", "Requerimento", "Resumo para a diretoria", "R$ 3.043,20", "Lei nº 14.133/2021, art. 135",
        "{{acrescimo_mensal}}", "{{norma:L14133-ART-135}}", "memória de cálculo: ACRESCIMO_MENSAL", "O dossiê ainda não foi auditado.",
        f"/casos/{caso.id}/minuta/{pacote.NOME_DOSSIE}", "Nenhum dossiê é entregue sem a aprovação registrada de um analista.",
    ):  # fmt: skip
        assert trecho in tela, trecho
    assert f'action="/casos/{caso.id}/aprovar"' not in tela


def test_editar_texto_pela_tela_aponta_o_problema_na_hora(navegador, db, caso_redigido):
    caso = caso_redigido
    n = navegador("analista")
    resumo = producao.textos_atuais(db, caso)[T.RESUMO].conteudo_md
    resposta = n.post(f"/casos/{caso.id}/textos/resumo", {"conteudo": resumo.replace("{{acrescimo_mensal}}", "R$ 3.943,20")})
    assert resposta.headers["location"] == f"/casos/{caso.id}/dossie#texto-resumo"
    tela = _aviso(n, f"/casos/{caso.id}/dossie")
    assert "Resumo para a diretoria: versão 2 salva." in tela
    assert "Número escrito fora de marcador" in tela and "3.943,20" in tela
    assert n.post(f"/casos/{caso.id}/textos/resumo", {"conteudo": "   "}).status_code == 303
    assert "O texto não pode ficar vazio." in _aviso(n, f"/casos/{caso.id}/dossie")
    assert n.post(f"/casos/{caso.id}/textos/parecer", {"conteudo": "x"}).status_code == 404
    assert producao.textos_atuais(db, caso)[T.RESUMO].versao == 2


def test_texto_do_cliente_nao_vira_html_na_previa(navegador, db, caso_redigido):
    caso = caso_redigido
    caso.cliente.razao_social = "Amapá <script>alert(1)</script> Ltda"
    db.commit()
    tela = navegador("analista").get(f"/casos/{caso.id}/dossie").text
    assert "<script>alert(1)</script>" not in tela and "&lt;script&gt;" in tela


def test_fila_fora_do_ar_nao_deixa_tarefa_pendurada(navegador, db, caso_redigido, monkeypatch):
    def _fora(*_a, **_k):
        raise ErroDeFila("A fila de processamento (Redis) está indisponível.")

    monkeypatch.setattr("app.painel.rotas.producao.enfileirar_producao", _fora)
    n = navegador("analista")
    assert n.post(f"/casos/{caso_redigido.id}/auditoria").status_code == 303
    tela = _aviso(n, f"/casos/{caso_redigido.id}/dossie")
    assert "A fila de processamento (Redis) está indisponível." in tela and "A última tarefa em segundo plano falhou." in tela
    db.refresh(caso_redigido)
    assert caso_redigido.tarefa is None and producao.tarefa_em_andamento(caso_redigido) is None


def test_andamento_atualiza_a_tela_enquanto_a_tarefa_roda(navegador, db, caso_redigido, analista):
    caso = caso_redigido
    n = navegador("analista")
    producao.iniciar_redacao(db, caso, analista, apoio.HOJE)  # iniciada e ainda não executada
    tela = n.get(f"/casos/{caso.id}/dossie").text
    assert "Redação em andamento." in tela and f'hx-get="/casos/{caso.id}/dossie/andamento"' in tela
    assert f'action="/casos/{caso.id}/textos/resumo"' not in tela  # nada de editar no meio da redação
    parcial = n.get(f"/casos/{caso.id}/dossie/andamento")
    assert parcial.status_code == 200 and 'id="andamento"' in parcial.text and "HX-Refresh" not in parcial.headers
    assert n.post(f"/casos/{caso.id}/auditoria").status_code == 303
    assert "Redação em andamento: aguarde terminar." in _aviso(n, f"/casos/{caso.id}/dossie")
    producao.cancelar_tarefa(db, caso, "interrompida")
    assert n.get(f"/casos/{caso.id}/dossie/andamento").headers["HX-Refresh"] == "true"


# ------------------------------------------------------------------ dossiê: auditoria


def test_auditoria_reprovada_aparece_na_tela_com_o_motivo(navegador, db, caso_redigido):
    caso = caso_redigido
    n = navegador("analista")
    nota = producao.textos_atuais(db, caso)[T.NOTA_TECNICA].conteudo_md
    n.post(f"/casos/{caso.id}/textos/nota_tecnica", {"conteudo": nota.replace("{{valor_mensal_novo}}", "R$ 46.758,20", 1)})
    assert n.post(f"/casos/{caso.id}/auditoria").headers["location"] == f"/casos/{caso.id}/dossie#auditoria"
    db.refresh(caso)
    assert caso.status is S.REDIGINDO
    tela = n.get(f"/casos/{caso.id}/dossie").text
    for trecho in ("Reprovado", "Número escrito fora de marcador", "46.758,20", "Não foi chamado: as checagens determinísticas reprovaram antes."):
        assert trecho in tela, trecho
    assert f'action="/casos/{caso.id}/aprovar"' not in tela


def test_bloqueante_da_ia_e_tratado_pela_tela(navegador, aplicacao, db, caso_redigido):
    caso = caso_redigido
    aplicacao.state.cliente_ia = apoio.IAFalsa(
        json.dumps({"achados": [{"gravidade": "bloqueante", "trecho": "Nestes termos, pede deferimento.", "problema": "Falta a cláusula.", "evidencia": "contrato.pdf"}]})
    )
    n = navegador("analista")
    n.post(f"/casos/{caso.id}/auditoria")
    db.refresh(caso)
    assert caso.status is S.AUDITANDO
    tela = n.get(f"/casos/{caso.id}/dossie").text
    assert "1 bloqueante(s) a tratar" in tela and "Falta a cláusula." in tela and f'action="/casos/{caso.id}/auditoria/dispensar"' in tela
    assert f'action="/casos/{caso.id}/auditoria/seguir"' not in tela

    assert n.post(f"/casos/{caso.id}/auditoria/seguir").headers["location"] == f"/casos/{caso.id}/dossie#auditoria"
    assert "achado bloqueante sem tratamento" in _aviso(n, f"/casos/{caso.id}/dossie")
    n.post(f"/casos/{caso.id}/auditoria/dispensar", {"achado": "0", "justificativa": "curta"})
    assert "Justifique a dispensa do achado" in _aviso(n, f"/casos/{caso.id}/dossie")
    assert n.post(f"/casos/{caso.id}/auditoria/dispensar", {"achado": "x", "justificativa": "y"}).status_code == 400
    n.post(f"/casos/{caso.id}/auditoria/dispensar", {"achado": "0", "justificativa": "A cláusula de repactuação está na nota técnica."})
    tela = _aviso(n, f"/casos/{caso.id}/dossie")
    assert "Achado dispensado, com a justificativa registrada." in tela and "Dispensado por Analista Teste" in tela
    assert f'action="/casos/{caso.id}/auditoria/seguir"' in tela
    assert n.post(f"/casos/{caso.id}/auditoria/seguir").headers["location"] == f"/casos/{caso.id}/dossie#revisao"
    db.refresh(caso)
    assert caso.status is S.REVISAO_HUMANA


def test_voltar_pela_tela(navegador, db, caso_redigido):
    caso = caso_redigido
    n = navegador("analista")
    assert n.post(f"/casos/{caso.id}/voltar", {"destino": "ENTREGUE"}).status_code == 303
    assert "não se volta para" in _aviso(n, f"/casos/{caso.id}/dossie")
    assert n.post(f"/casos/{caso.id}/voltar", {"destino": "LUGAR_NENHUM"}).status_code == 400
    assert n.post(f"/casos/{caso.id}/voltar", {"destino": "CALCULANDO"}).headers["location"] == f"/casos/{caso.id}/calculo"
    db.refresh(caso)
    assert caso.status is S.CALCULANDO
    tela = n.get(f"/casos/{caso.id}/calculo").text
    assert "O caso voltou para “Calculando”." in tela and 'value="2027-02-01"' in tela  # os parâmetros anteriores voltam preenchidos
    assert n.post(f"/casos/{caso.id}/voltar", {"destino": "VALIDACAO_CAMPOS"}).headers["location"] == f"/casos/{caso.id}"


# ------------------------------------------------------------------ revisão humana e entrega


def test_admin_ve_a_revisao_mas_nao_aprova(navegador, db, caso_em_revisao):
    caso = caso_em_revisao
    n = navegador("admin")
    tela = n.get(f"/casos/{caso.id}/dossie").text
    assert "Seu perfil não aprova." in tela and f'action="/casos/{caso.id}/aprovar"' not in tela
    assert n.post(f"/casos/{caso.id}/aprovar", {"senha": SENHA, "chance": "alta"}).headers["location"] == f"/casos/{caso.id}/dossie#revisao"
    assert "Só um analista aprova ou devolve o dossiê." in _aviso(n, f"/casos/{caso.id}/dossie")
    n.post(f"/casos/{caso.id}/devolver", {"destino": "REDIGINDO", "observacao": "Corrigir o pedido da nota."})
    db.refresh(caso)
    assert caso.status is S.REVISAO_HUMANA and db.scalars(select(Aprovacao)).all() == []
    # mas o admin baixa a minuta para conferir
    minuta = n.get(f"/casos/{caso.id}/minuta/{pacote.NOME_REQUERIMENTO}")
    assert minuta.status_code == 200 and minuta.content.startswith(b"PK")


def test_aprovacao_pela_tela_exige_senha_e_chance(navegador, db, caso_em_revisao):
    caso = caso_em_revisao
    n = navegador("analista")
    tela = n.get(f"/casos/{caso.id}/dossie").text
    assert "CRC-AP 001234/O" in tela and f'action="/casos/{caso.id}/aprovar"' in tela and "Sem bloqueio" in tela
    n.post(f"/casos/{caso.id}/aprovar", {"senha": "errada", "chance": "alta"})
    assert "Senha incorreta" in _aviso(n, f"/casos/{caso.id}/dossie")
    n.post(f"/casos/{caso.id}/aprovar", {"senha": SENHA})
    assert "Informe a chance estimada do pedido" in _aviso(n, f"/casos/{caso.id}/dossie")
    db.refresh(caso)
    assert caso.status is S.REVISAO_HUMANA and db.scalars(select(Entrega)).all() == []


def test_devolucao_pela_tela_fica_no_historico(navegador, db, caso_em_revisao):
    caso = caso_em_revisao
    n = navegador("analista")
    n.post(f"/casos/{caso.id}/devolver", {"destino": "REDIGINDO", "observacao": "curta"})
    assert "Diga o que precisa ser corrigido" in _aviso(n, f"/casos/{caso.id}/dossie")
    assert n.post(f"/casos/{caso.id}/devolver", {"destino": "NADA", "observacao": "Corrigir o pedido da nota."}).status_code == 400
    resposta = n.post(f"/casos/{caso.id}/devolver", {"destino": "REDIGINDO", "observacao": "Corrigir o pedido da nota técnica."})
    assert resposta.headers["location"] == f"/casos/{caso.id}/dossie"
    tela = _aviso(n, f"/casos/{caso.id}/dossie")
    for trecho in ("Dossiê devolvido para “Redigindo”.", "Devolvido", "Corrigir o pedido da nota técnica.", "CRC-AP 001234/O"):
        assert trecho in tela, trecho
    db.refresh(caso)
    assert caso.status is S.REDIGINDO


def test_minuta_e_pacote_final_pela_tela(navegador, db, caso_em_revisao):
    caso = caso_em_revisao
    n = navegador("analista")
    minuta = n.get(f"/casos/{caso.id}/minuta/{pacote.NOME_RESUMO}")
    assert minuta.status_code == 200 and minuta.content.startswith(b"%PDF") and minuta.headers["content-type"] == "application/pdf"
    assert "MINUTA_caso" in minuta.headers["content-disposition"] and minuta.headers["cache-control"] == "no-store"
    assert n.get(f"/casos/{caso.id}/minuta/outro.pdf").status_code == 404

    resposta = n.post(f"/casos/{caso.id}/aprovar", {"senha": SENHA, "chance": "baixa", "observacao": "Órgão costuma glosar o retroativo."})
    assert resposta.headers["location"] == f"/casos/{caso.id}/dossie#entrega"
    db.refresh(caso)
    assert caso.status is S.ENTREGUE
    entrega = db.scalar(select(Entrega))
    tela = _aviso(n, f"/casos/{caso.id}/dossie")
    for trecho in (
        "Dossiê aprovado. Os arquivos finais foram gerados e o caso está entregue.", "Aprovado", "Órgão costuma glosar o retroativo.",
        "chance estimada: baixa", f"/entregas/{entrega.id}/pacote.zip", *pacote.nomes_dos_tipos(TEXTOS_PADRAO), "Registrar envio",
    ):  # fmt: skip
        assert trecho in tela, trecho
    assert f"/casos/{caso.id}/minuta/" not in tela and "<textarea id=\"conteudo-" not in tela
    sem_minuta = n.get(f"/casos/{caso.id}/minuta/{pacote.NOME_RESUMO}")  # minuta acabou: agora há o pacote final
    assert sem_minuta.status_code == 409 and "A minuta só existe entre a redação e a revisão humana." in sem_minuta.text

    baixado = n.get(f"/entregas/{entrega.id}/pacote.zip")
    assert baixado.status_code == 200 and baixado.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(baixado.content)) as z:
        assert z.namelist() == [*pacote.nomes_dos_tipos(TEXTOS_PADRAO), pacote.NOME_LEIA_ME]
    assert navegador("admin").get(f"/entregas/{entrega.id}/pacote.zip").status_code == 200
    baixas = db.scalars(select(Evento).where(Evento.acao == "ENTREGA_BAIXADA")).all()
    assert len(baixas) == 2 and all(b.ip for b in baixas)

    n.post(f"/entregas/{entrega.id}/envio", {"canal": ""})
    assert "Informe o canal do envio" in _aviso(n, f"/casos/{caso.id}/dossie")
    assert n.post(f"/entregas/{entrega.id}/envio", {"canal": "e-mail"}).headers["location"] == f"/casos/{caso.id}/dossie#entrega"
    tela = _aviso(n, f"/casos/{caso.id}/dossie")
    assert "Envio ao cliente registrado." in tela and "Enviado ao cliente em" in tela and "por e-mail" in tela
    detalhe = n.get(f"/casos/{caso.id}").text
    assert "Entregue" in detalhe and f"/casos/{caso.id}/dossie" in detalhe


def test_caso_suspenso_mostra_o_aviso_e_esconde_as_acoes(navegador, db, caso_em_revisao):
    from app.db.models import Impedimento

    caso = caso_em_revisao
    db.add(Impedimento(membro_equipe="Fulano de Tal", orgao_id=caso.contrato.orgao_id, motivo="Cônjuge é servidor", inicio=apoio.HOJE))
    db.commit()
    n = navegador("analista")
    tela = n.get(f"/casos/{caso.id}/dossie").text
    assert "Caso suspenso por conflito de interesse." in tela and f'action="/casos/{caso.id}/aprovar"' not in tela
    n.post(f"/casos/{caso.id}/aprovar", {"senha": SENHA, "chance": "alta"})
    db.refresh(caso)
    assert caso.status is S.REVISAO_HUMANA and db.scalars(select(Entrega)).all() == []
