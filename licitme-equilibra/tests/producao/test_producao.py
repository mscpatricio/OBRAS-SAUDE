"""Produção do dossiê: redação → auditoria → revisão humana → entrega.

Regra 3: nenhum dossiê vai a ENTREGUE sem aprovação registrada de um analista (nome,
registro profissional, data e hora). As tarefas de IA rodam como a fila as rodaria."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.db.models import Aprovacao, Auditoria, Entrega, Evento, Impedimento, Norma, Texto, agora_utc
from app.dominio.enums import DecisaoAprovacao, ResultadoAuditoria, StatusCaso, TipoAuditoria, TipoTexto
from app.entregaveis import pacote
from app.ia.cliente import ErroIA
from app.servicos import calculo as servico_calculo
from app.servicos import producao
from app.servicos.casos import CasoSuspenso, ErroDeCaso, mudar_status
from tests.conftest import SENHA
from app.servicos.calculo import TEXTOS_PADRAO
from tests.producao import apoio

S, T = StatusCaso, TipoTexto
BLOQUEANTE_DA_IA = json.dumps(
    {
        "achados": [
            {
                "gravidade": "bloqueante",
                "trecho": "Nestes termos, pede deferimento.",
                "problema": "O pedido não menciona a cláusula contratual.",
                "evidencia": "contrato.pdf — Cláusula de repactuação",
            },
            {"gravidade": "importante", "trecho": "trecho inexistente", "problema": "Tom.", "evidencia": "—"},
        ]
    }
)


def _acoes(db, *prefixos) -> list[str]:
    return [a for a in db.scalars(select(Evento.acao).order_by(Evento.id)) if a.startswith(prefixos)]


def _aprovar(db, caso, usuario, cofre, **mudancas):
    dados = {"senha": SENHA, "chance": "alta", "observacao": "Conferido com a planilha.", "cofre": cofre, "hoje": apoio.HOJE}
    return producao.aprovar(db, caso, usuario, **{**dados, **mudancas})


# ------------------------------------------------------------------ redação


def test_redacao_escreve_os_tres_textos_com_marcadores(db, caso_redigido):
    textos = producao.textos_atuais(db, caso_redigido)
    assert list(textos) == [T.NOTA_TECNICA, T.REQUERIMENTO, T.RESUMO]
    for texto in textos.values():
        assert texto.versao == 1 and texto.modelo_ia == "simulada" and len(texto.prompt_hash) == 64 and texto.autor_id is None
        assert "{{acrescimo_mensal}}" in texto.conteudo_md and "3.043" not in texto.conteudo_md
    assert producao.problemas_dos_textos(db, caso_redigido, apoio.HOJE) == {t: [] for t in TEXTOS_PADRAO}
    assert caso_redigido.tarefa is None and caso_redigido.tarefa_erro is None
    assert _acoes(db, "REDACAO", "TEXTO") == ["REDACAO_INICIADA", "TEXTO_REDIGIDO", "TEXTO_REDIGIDO", "TEXTO_REDIGIDO"]


def test_sem_norma_conferida_a_redacao_nem_comeca(db, caso_calculado, analista):
    apoio.cadastrar_normas(db, conferidas=False)
    servico_calculo.concluir_calculo(db, caso_calculado, analista, apoio.HOJE)
    with pytest.raises(ErroDeCaso, match="Não há norma conferida e em vigor"):
        producao.iniciar_redacao(db, caso_calculado, analista, apoio.HOJE)
    assert caso_calculado.tarefa is None


def test_redacao_so_na_etapa_certa_e_uma_tarefa_por_vez(db, caso_calculado, caso_redigido, analista, usuarios):
    with pytest.raises(ErroDeCaso, match="Só o admin ou um analista"):
        producao.iniciar_redacao(db, caso_redigido, usuarios["comercial"], apoio.HOJE)
    producao.iniciar_redacao(db, caso_redigido, analista, apoio.HOJE)
    assert producao.tarefa_em_andamento(caso_redigido) == producao.TAREFA_REDACAO
    with pytest.raises(ErroDeCaso, match="Redação em andamento: aguarde"):
        producao.iniciar_redacao(db, caso_redigido, analista, apoio.HOJE)
    with pytest.raises(ErroDeCaso, match="aguarde"):
        producao.salvar_texto(db, caso_redigido, T.RESUMO, "x", analista, apoio.HOJE)
    # tarefa que morreu sem avisar não trava o caso para sempre
    caso_redigido.tarefa_iniciada_em = agora_utc() - producao.PRAZO_DA_TAREFA - timedelta(minutes=1)
    db.commit()
    assert producao.tarefa_em_andamento(caso_redigido) is None
    producao.iniciar_redacao(db, caso_redigido, analista, apoio.HOJE)
    producao.cancelar_tarefa(db, caso_redigido, "A fila está fora do ar.")
    assert caso_redigido.tarefa is None and caso_redigido.tarefa_erro == "A fila está fora do ar."
    mudar_status(db, caso_redigido, S.CALCULANDO, analista, apoio.HOJE)
    with pytest.raises(ErroDeCaso, match="não está na etapa de redação"):
        producao.iniciar_redacao(db, caso_redigido, analista, apoio.HOJE)


def test_falha_da_ia_na_redacao_vira_erro_visivel_e_nao_grava_texto_ruim(db, aplicacao, config, caso_redigido, analista):
    producao.iniciar_redacao(db, caso_redigido, analista, apoio.HOJE, tipos=[T.RESUMO])
    ia = apoio.IAFalsa(json.dumps({"markdown": "O acréscimo é de R$ 3.043,20 por mês."}))
    producao.executar_redacao(aplicacao.state.fabrica, config, caso_redigido.id, ["resumo"], ia)
    db.expire_all()
    assert caso_redigido.tarefa is None and "não entregou um texto válido" in caso_redigido.tarefa_erro
    assert producao.textos_atuais(db, caso_redigido)[T.RESUMO].versao == 1
    assert _acoes(db, "REDACAO")[-1] == "REDACAO_FALHOU"
    # indisponibilidade da API também não trava o caso
    producao.iniciar_redacao(db, caso_redigido, analista, apoio.HOJE, tipos=[T.RESUMO])
    producao.executar_redacao(aplicacao.state.fabrica, config, caso_redigido.id, ["resumo"], apoio.IAFalsa(ErroIA("API fora do ar")))
    db.expire_all()
    assert caso_redigido.tarefa is None and caso_redigido.tarefa_erro == "API fora do ar"


def test_redigir_de_novo_um_texto_cria_versao_so_dele(db, caso_redigido, analista, redigir):
    redigir(caso_redigido, analista, [T.RESUMO])
    versoes = {t: x.versao for t, x in producao.textos_atuais(db, caso_redigido).items()}
    assert versoes == {T.NOTA_TECNICA: 1, T.REQUERIMENTO: 1, T.RESUMO: 2}
    assert [v.versao for v in producao.versoes(db, caso_redigido, T.RESUMO)] == [2, 1]


def test_edicao_do_analista_cria_versao_com_autor(db, caso_redigido, analista):
    original = producao.textos_atuais(db, caso_redigido)[T.RESUMO].conteudo_md
    editado = producao.salvar_texto(db, caso_redigido, T.RESUMO, original.replace("Estamos pedindo", "Pedimos") + "\r\n", analista, apoio.HOJE)
    assert editado.versao == 2 and editado.autor_id == analista.id and editado.modelo_ia is None and "\r" not in editado.conteudo_md
    # salvar sem mudar nada não cria versão
    assert producao.salvar_texto(db, caso_redigido, T.RESUMO, editado.conteudo_md, analista, apoio.HOJE).id == editado.id
    with pytest.raises(ErroDeCaso, match="não pode ficar vazio"):
        producao.salvar_texto(db, caso_redigido, T.RESUMO, "  \n ", analista, apoio.HOJE)
    with pytest.raises(ErroDeCaso, match="passa de"):
        producao.salvar_texto(db, caso_redigido, T.RESUMO, "a" * (producao.TAMANHO_MAXIMO_DO_TEXTO + 1), analista, apoio.HOJE)
    assert _acoes(db, "TEXTO_EDITADO") == ["TEXTO_EDITADO"]


def test_rascunho_com_problema_e_salvo_mas_fica_apontado(db, caso_redigido, analista):
    original = producao.textos_atuais(db, caso_redigido)[T.RESUMO].conteudo_md
    producao.salvar_texto(db, caso_redigido, T.RESUMO, original.replace("{{retroativo}}", "R$ 3.043,20"), analista, apoio.HOJE)
    problemas = producao.problemas_dos_textos(db, caso_redigido, apoio.HOJE)
    assert problemas[T.NOTA_TECNICA] == [] and "Número escrito fora de marcador" in problemas[T.RESUMO][0]


# ------------------------------------------------------------------ auditoria


def test_auditoria_limpa_leva_o_caso_a_revisao_humana(db, caso_em_revisao):
    auditorias = producao.auditorias_atuais(db, caso_em_revisao)
    deterministica, da_ia = auditorias[TipoAuditoria.DETERMINISTICA], auditorias[TipoAuditoria.IA]
    assert deterministica.resultado is ResultadoAuditoria.APROVADO and deterministica.achados_json == []
    assert da_ia.resultado is ResultadoAuditoria.APROVADO and da_ia.referencia_json["modelo_ia"] == "simulada"
    assert [(a["gravidade"], a["localizado"]) for a in da_ia.achados_json] == [("sugestao", True)]
    assert producao.cobre_o_estado(db, caso_em_revisao, deterministica) and producao.cobre_o_estado(db, caso_em_revisao, da_ia)
    assert _acoes(db, "AUDITORIA") == ["AUDITORIA_INICIADA", "AUDITORIA_DETERMINISTICA", "AUDITORIA_IA"]
    assert producao.impedimentos_da_aprovacao(db, caso_em_revisao, apoio.HOJE) == []


def test_numero_adulterado_no_texto_reprova_a_auditoria_e_a_ia_nem_e_chamada(db, caso_redigido, analista, auditar):
    """Critério de aceite da Fase 4: adulterar um número no texto faz a auditoria reprovar."""
    nota = producao.textos_atuais(db, caso_redigido)[T.NOTA_TECNICA].conteudo_md
    adulterada = nota.replace("acréscimo mensal de {{acrescimo_mensal}}", "acréscimo mensal de R$ 3.943,20")
    assert adulterada != nota
    producao.salvar_texto(db, caso_redigido, T.NOTA_TECNICA, adulterada, analista, apoio.HOJE)
    ia = apoio.IAFalsa('{"achados": []}')
    auditar(caso_redigido, analista, ia)

    assert caso_redigido.status is S.REDIGINDO  # voltou para a redação, sozinho
    assert ia.pedidos == []
    auditorias = db.scalars(select(Auditoria)).all()
    assert [a.tipo for a in auditorias] == [TipoAuditoria.DETERMINISTICA] and auditorias[0].resultado is ResultadoAuditoria.REPROVADO
    achado = auditorias[0].achados_json[0]
    assert achado["gravidade"] == "bloqueante" and "Nota técnica (versão 2): Número escrito fora de marcador" in achado["titulo"]
    assert "3.943,20" in achado["titulo"]
    with pytest.raises(ErroDeCaso):
        mudar_status(db, caso_redigido, S.REVISAO_HUMANA, analista, apoio.HOJE)

    # desfeita a adulteração, a auditoria passa
    producao.salvar_texto(db, caso_redigido, T.NOTA_TECNICA, nota, analista, apoio.HOJE)
    auditar(caso_redigido, analista)
    assert caso_redigido.status is S.REVISAO_HUMANA


def test_norma_que_perdeu_a_conferencia_reprova_a_auditoria(db, caso_redigido, analista, auditar):
    db.scalar(select(Norma).where(Norma.codigo == "L14133-ART-135")).conferido_em = None
    db.commit()
    auditar(caso_redigido, analista)
    assert caso_redigido.status is S.REDIGINDO
    achados = producao.auditorias_atuais(db, caso_redigido)[TipoAuditoria.DETERMINISTICA].achados_json
    assert any("Norma ainda não conferida na fonte oficial" in a["titulo"] for a in achados)


def test_bloqueante_da_ia_segura_o_caso_ate_o_analista_tratar(db, caso_redigido, analista, usuarios, auditar):
    auditar(caso_redigido, analista, apoio.IAFalsa(BLOQUEANTE_DA_IA))
    assert caso_redigido.status is S.AUDITANDO and caso_redigido.tarefa_erro is None
    da_ia = producao.auditorias_atuais(db, caso_redigido)[TipoAuditoria.IA]
    assert da_ia.resultado is ResultadoAuditoria.REPROVADO and producao.pendencias_da_ia(da_ia) == [0]
    assert [a["localizado"] for a in da_ia.achados_json] == [True, False]
    assert not producao.pode_seguir_para_revisao(db, caso_redigido)
    with pytest.raises(ErroDeCaso, match="achado bloqueante sem tratamento"):
        producao.seguir_para_revisao(db, caso_redigido, analista, apoio.HOJE)

    with pytest.raises(ErroDeCaso, match="de 20 a 1000 caracteres"):
        producao.dispensar_achado(db, caso_redigido, 0, "não procede", analista, apoio.HOJE)
    with pytest.raises(ErroDeCaso, match="não é bloqueante"):
        producao.dispensar_achado(db, caso_redigido, 1, "O achado é só de tom e não muda o pedido.", analista, apoio.HOJE)
    with pytest.raises(ErroDeCaso, match="Só o admin ou um analista"):
        producao.dispensar_achado(db, caso_redigido, 0, "A cláusula consta da nota técnica, seção Fatos.", usuarios["financeiro"], apoio.HOJE)
    producao.dispensar_achado(db, caso_redigido, 0, "A cláusula de repactuação consta da nota técnica.", analista, apoio.HOJE)
    db.refresh(da_ia)
    dispensa = da_ia.achados_json[0]["dispensa"]
    assert dispensa["nome"] == analista.nome and dispensa["justificativa"].startswith("A cláusula")
    with pytest.raises(ErroDeCaso, match="já foi dispensado"):
        producao.dispensar_achado(db, caso_redigido, 0, "A cláusula de repactuação consta da nota técnica.", analista, apoio.HOJE)

    producao.seguir_para_revisao(db, caso_redigido, analista, apoio.HOJE)
    assert caso_redigido.status is S.REVISAO_HUMANA
    assert producao.impedimentos_da_aprovacao(db, caso_redigido, apoio.HOJE) == []
    evento = db.scalar(select(Evento).where(Evento.acao == "AUDITORIA_ACHADO_DISPENSADO"))
    assert evento.usuario_id == analista.id and evento.detalhes_json["achado"] == 0


def test_bloqueante_da_ia_tambem_pode_ser_corrigido_no_texto(db, caso_redigido, analista, auditar):
    auditar(caso_redigido, analista, apoio.IAFalsa(BLOQUEANTE_DA_IA))
    producao.voltar(db, caso_redigido, S.REDIGINDO, analista, apoio.HOJE)
    requerimento = producao.textos_atuais(db, caso_redigido)[T.REQUERIMENTO].conteudo_md
    producao.salvar_texto(db, caso_redigido, T.REQUERIMENTO, requerimento + "\n\nMacapá.", analista, apoio.HOJE)
    antiga = producao.auditorias_atuais(db, caso_redigido)[TipoAuditoria.IA]
    assert not producao.cobre_o_estado(db, caso_redigido, antiga)  # a auditoria velha não vale para o texto novo
    auditar(caso_redigido, analista)
    assert caso_redigido.status is S.REVISAO_HUMANA


def test_falha_da_ia_na_auditoria_deixa_o_caso_em_auditando_para_refazer(db, caso_redigido, analista, auditar):
    auditar(caso_redigido, analista, apoio.IAFalsa(ErroIA("API fora do ar")))
    assert caso_redigido.status is S.AUDITANDO and caso_redigido.tarefa is None and caso_redigido.tarefa_erro == "API fora do ar"
    assert TipoAuditoria.IA not in producao.auditorias_atuais(db, caso_redigido)
    assert _acoes(db, "AUDITORIA")[-1] == "AUDITORIA_FALHOU"
    with pytest.raises(ErroDeCaso):
        producao.seguir_para_revisao(db, caso_redigido, analista, apoio.HOJE)
    auditar(caso_redigido, analista)
    assert caso_redigido.status is S.REVISAO_HUMANA and caso_redigido.tarefa_erro is None


def test_o_auditor_de_ia_recebe_o_texto_final_e_nenhuma_folha(db, caso_redigido, analista, auditar):
    ia = apoio.IAFalsa('{"achados": []}')
    auditar(caso_redigido, analista, ia)
    mensagem = ia.pedidos[0]["mensagem"]
    assert "R$ 3.043,20" in mensagem and "{{" not in mensagem  # marcadores já trocados
    assert "Lei nº 14.133/2021, art. 135" in mensagem and "ACRESCIMO_MENSAL" in mensagem
    assert "folha" not in mensagem.lower() and "cpf" not in mensagem.lower()


def test_voltas_permitidas_antes_da_revisao(db, caso_redigido, analista, auditar):
    with pytest.raises(ErroDeCaso, match="não se volta"):
        producao.voltar(db, caso_redigido, S.RASCUNHO, analista, apoio.HOJE)
    producao.voltar(db, caso_redigido, S.CALCULANDO, analista, apoio.HOJE)
    assert caso_redigido.status is S.CALCULANDO
    # calcula de novo com outra data de aditivo: os textos ficam e os marcadores acompanham
    parametros = apoio.parametros_do_exemplo(servico_calculo.ler_documentos(caso_redigido))
    parametros["data_provavel_aditivo"] = "2027-03-01"
    servico_calculo.calcular(db, caso_redigido, parametros, analista, apoio.HOJE)
    servico_calculo.concluir_calculo(db, caso_redigido, analista, apoio.HOJE)
    assert len(producao.textos_atuais(db, caso_redigido)) == 3
    base = producao.base_do_caso(db, caso_redigido, apoio.HOJE)
    assert base.marcadores["retroativo"].valor == "R$ 6.086,40" and base.marcadores["meses_retroativos"].valor == "2"
    auditar(caso_redigido, analista)
    assert caso_redigido.status is S.REVISAO_HUMANA


# ------------------------------------------------------------------ revisão humana e entrega


def test_so_analista_com_registro_e_senha_aprova(db, caso_em_revisao, analista, usuarios, cofre):
    with pytest.raises(ErroDeCaso, match="Só um analista aprova"):
        _aprovar(db, caso_em_revisao, usuarios["admin"], cofre)
    with pytest.raises(ErroDeCaso, match="Senha incorreta"):
        _aprovar(db, caso_em_revisao, analista, cofre, senha="outra-senha")
    with pytest.raises(ErroDeCaso, match="chance estimada"):
        _aprovar(db, caso_em_revisao, analista, cofre, chance="certa")
    analista.registro_profissional = "  "
    db.commit()
    with pytest.raises(ErroDeCaso, match="não tem registro profissional"):
        _aprovar(db, caso_em_revisao, analista, cofre)
    assert caso_em_revisao.status is S.REVISAO_HUMANA
    assert db.scalars(select(Aprovacao)).all() == [] and db.scalars(select(Entrega)).all() == []


def test_aprovacao_registra_quem_quando_gera_o_pacote_e_entrega(db, caso_em_revisao, analista, usuarios, cofre):
    entrega = _aprovar(db, caso_em_revisao, analista, cofre, chance="media")
    # ENTREGUE não encerra o caso: ele segue para protocolo e acompanhamento (Fase 5)
    assert caso_em_revisao.status is S.ENTREGUE and caso_em_revisao.encerrado_em is None
    assert caso_em_revisao.chance_estimada == "media"

    aprovacao = db.scalar(select(Aprovacao))
    assert aprovacao.decisao is DecisaoAprovacao.APROVADO and aprovacao.analista_id == analista.id
    assert aprovacao.registro_profissional == "CRC-AP 001234/O" and aprovacao.data_hora is not None
    assert aprovacao.observacao == "Conferido com a planilha." and entrega.aprovacao_id == aprovacao.id

    nomes = [pacote.NOME_DOSSIE, pacote.NOME_PLANILHA, pacote.NOME_REQUERIMENTO, pacote.NOME_RESUMO]
    assert [a["nome"] for a in entrega.arquivos_json] == nomes
    assert all(a["tamanho"] > 1000 and len(a["sha256"]) == 64 for a in entrega.arquivos_json)
    assert not entrega.pacote_cifrado.startswith(b"PK")  # cifrado em repouso

    conteudo = producao.abrir_pacote(db, entrega, cofre, analista)
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        assert z.namelist() == [*nomes, pacote.NOME_LEIA_ME] and z.testzip() is None
        for arquivo in entrega.arquivos_json:
            assert hashlib.sha256(z.read(arquivo["nome"])).hexdigest() == arquivo["sha256"]
        leia_me = z.read(pacote.NOME_LEIA_ME).decode("utf-8")
    assert "27/02/2027" in leia_me and analista.nome in leia_me and "CRC-AP 001234/O" in leia_me

    assert _acoes(db, "DOSSIE", "ENTREGA") == ["DOSSIE_APROVADO", "ENTREGA_GERADA", "ENTREGA_BAIXADA"]
    aprovado = db.scalar(select(Evento).where(Evento.acao == "DOSSIE_APROVADO"))
    assert aprovado.detalhes_json["registro_profissional"] == "CRC-AP 001234/O"
    assert aprovado.detalhes_json["textos"] == {"nota_tecnica": 1, "requerimento": 1, "resumo": 1}

    # depois de entregue, nada mais se edita, audita ou aprova
    for operacao in (
        lambda: producao.salvar_texto(db, caso_em_revisao, T.RESUMO, "x", analista, apoio.HOJE),
        lambda: producao.iniciar_auditoria(db, caso_em_revisao, analista, apoio.HOJE),
        lambda: _aprovar(db, caso_em_revisao, analista, cofre),
        lambda: producao.gerar_minuta(db, caso_em_revisao, pacote.NOME_RESUMO, cofre, analista, apoio.HOJE),
        lambda: producao.abrir_pacote(db, entrega, cofre, usuarios["comercial"]),
    ):
        with pytest.raises(ErroDeCaso):
            operacao()
    assert len(db.scalars(select(Entrega)).all()) == 1

    producao.registrar_envio(db, entrega, " e-mail ", analista)
    assert entrega.canal == "e-mail" and entrega.enviado_em is not None
    with pytest.raises(ErroDeCaso, match="já foi registrado"):
        producao.registrar_envio(db, entrega, "WhatsApp", analista)


def test_sem_aprovacao_registrada_o_caso_nao_vai_a_entregue(db, caso_em_revisao, analista):
    """Regra 3, na máquina de estados: não há atalho que pule a revisão humana."""
    with pytest.raises(ErroDeCaso, match="só pode ser entregue depois da aprovação"):
        mudar_status(db, caso_em_revisao, S.ENTREGUE, analista, apoio.HOJE)
    # e vale a ÚLTIMA decisão: aprovação antiga não cobre dossiê devolvido depois
    for decisao in (DecisaoAprovacao.APROVADO, DecisaoAprovacao.REPROVADO):
        db.add(Aprovacao(caso_id=caso_em_revisao.id, analista_id=analista.id, registro_profissional="CRC", decisao=decisao))
        db.commit()
    with pytest.raises(ErroDeCaso, match="só pode ser entregue depois da aprovação"):
        mudar_status(db, caso_em_revisao, S.ENTREGUE, analista, apoio.HOJE)
    assert caso_em_revisao.status is S.REVISAO_HUMANA


def test_a_aprovacao_refaz_as_checagens(db, caso_em_revisao, analista, cofre):
    db.scalar(select(Norma).where(Norma.codigo == "IN05-2017")).conferido_em = None
    db.commit()
    faltas = producao.impedimentos_da_aprovacao(db, caso_em_revisao, apoio.HOJE)
    assert any("Norma ainda não conferida" in f for f in faltas)
    with pytest.raises(ErroDeCaso, match="O dossiê não pode ser aprovado"):
        _aprovar(db, caso_em_revisao, analista, cofre)
    assert caso_em_revisao.status is S.REVISAO_HUMANA and db.scalars(select(Aprovacao)).all() == []


def test_prazo_vencido_impede_a_aprovacao(db, caso_em_revisao, analista, cofre):
    with pytest.raises(ErroDeCaso, match="Data-limite de protocolo vencida"):
        _aprovar(db, caso_em_revisao, analista, cofre, hoje=date(2027, 2, 28))


def test_impedimento_novo_suspende_a_aprovacao(db, caso_em_revisao, analista, cofre):
    db.add(Impedimento(membro_equipe="Fulano de Tal", orgao_id=caso_em_revisao.contrato.orgao_id, motivo="Cônjuge é servidor", inicio=apoio.HOJE))
    db.commit()
    with pytest.raises(CasoSuspenso):
        _aprovar(db, caso_em_revisao, analista, cofre)
    with pytest.raises(CasoSuspenso):
        producao.devolver(db, caso_em_revisao, S.REDIGINDO, "Corrigir o pedido da nota técnica.", analista, apoio.HOJE)
    assert caso_em_revisao.status is S.REVISAO_HUMANA


def test_falha_ao_gerar_os_arquivos_desfaz_a_aprovacao(db, caso_em_revisao, analista, cofre, monkeypatch):
    from app.entregaveis.dossie import ErroDeEntregavel

    def _quebra(*_a, **_k):
        raise ErroDeEntregavel("anexo ilegível")

    monkeypatch.setattr(pacote, "gerar_arquivos", _quebra)
    with pytest.raises(ErroDeCaso, match="Os arquivos finais não puderam ser gerados: anexo ilegível"):
        _aprovar(db, caso_em_revisao, analista, cofre)
    db.expire_all()
    assert caso_em_revisao.status is S.REVISAO_HUMANA
    assert db.scalars(select(Aprovacao)).all() == [] and db.scalars(select(Entrega)).all() == []


def test_devolucao_registra_o_motivo_e_exige_nova_auditoria(db, caso_em_revisao, analista, usuarios, cofre, auditar):
    with pytest.raises(ErroDeCaso, match="Só um analista"):
        producao.devolver(db, caso_em_revisao, S.REDIGINDO, "Corrigir o pedido da nota técnica.", usuarios["admin"], apoio.HOJE)
    with pytest.raises(ErroDeCaso, match="de 10 a 2000 caracteres"):
        producao.devolver(db, caso_em_revisao, S.REDIGINDO, "ruim", analista, apoio.HOJE)
    with pytest.raises(ErroDeCaso, match="Destino inválido"):
        producao.devolver(db, caso_em_revisao, S.RASCUNHO, "Corrigir o pedido da nota técnica.", analista, apoio.HOJE)
    producao.devolver(db, caso_em_revisao, S.REDIGINDO, "Corrigir o pedido da nota técnica.", analista, apoio.HOJE)
    assert caso_em_revisao.status is S.REDIGINDO
    reprovacao = db.scalar(select(Aprovacao))
    assert reprovacao.decisao is DecisaoAprovacao.REPROVADO and reprovacao.observacao == "Corrigir o pedido da nota técnica."
    assert _acoes(db, "DOSSIE") == ["DOSSIE_DEVOLVIDO"]

    resumo = producao.textos_atuais(db, caso_em_revisao)[T.RESUMO].conteudo_md
    producao.salvar_texto(db, caso_em_revisao, T.RESUMO, resumo.replace("Estamos pedindo", "Pedimos"), analista, apoio.HOJE)
    auditar(caso_em_revisao, analista)
    assert caso_em_revisao.status is S.REVISAO_HUMANA
    entrega = _aprovar(db, caso_em_revisao, analista, cofre)
    assert caso_em_revisao.status is S.ENTREGUE
    decisoes = [a.decisao for a in db.scalars(select(Aprovacao).order_by(Aprovacao.id))]
    assert decisoes == [DecisaoAprovacao.REPROVADO, DecisaoAprovacao.APROVADO]
    assert db.scalar(select(Evento).where(Evento.acao == "DOSSIE_APROVADO")).detalhes_json["textos"]["resumo"] == 2
    assert entrega.aprovacao.decisao is DecisaoAprovacao.APROVADO


def test_texto_nao_muda_durante_a_revisao(db, caso_em_revisao, analista):
    with pytest.raises(ErroDeCaso, match="só são editados na etapa de redação"):
        producao.salvar_texto(db, caso_em_revisao, T.RESUMO, "Outro texto.", analista, apoio.HOJE)
    assert len(db.scalars(select(Texto)).all()) == 3


def test_minuta_so_entre_a_redacao_e_a_revisao(db, caso_calculado, analista, usuarios, cofre):
    with pytest.raises(ErroDeCaso, match="A minuta só existe"):
        producao.gerar_minuta(db, caso_calculado, pacote.NOME_RESUMO, cofre, analista, apoio.HOJE)
    with pytest.raises(ErroDeCaso, match="Arquivo desconhecido"):
        producao.gerar_minuta(db, caso_calculado, "../segredo.txt", cofre, analista, apoio.HOJE)
    with pytest.raises(ErroDeCaso, match="Só o admin ou um analista"):
        producao.gerar_minuta(db, caso_calculado, pacote.NOME_RESUMO, cofre, usuarios["comercial"], apoio.HOJE)
