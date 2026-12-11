"""Fase 3 — documentos do caso: termo, upload cifrado, processamento, validação dos campos,
mascaramento da folha e passagem para o cálculo (serviço e pipeline, sem navegador)."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.db.models import CampoExtraido, Caso, Documento, Evento, agora_utc
from app.dominio.enums import Produto, StatusCaso, StatusDocumento, TipoDocumento
from app.ia.cliente import ErroIA
from app.ingestao import ocr, pipeline
from app.ingestao.schemas.base import ValorInvalido
from app.servicos import documentos as servico
from app.servicos.casos import CasoSuspenso, abrir_caso, mudar_status
from app.servicos.cofre import Cofre
from app.servicos.impedimentos import encerrar_impedimento, registrar_impedimento
from tests.conftest import FIXTURES
from tests.ingestao.apoio import TEXTO_NOTA, IARoteirizada, campo, nota_fiscal, pdf_de_texto

S, SD, T = StatusCaso, StatusDocumento, TipoDocumento
MB = 1024 * 1024

NOTA_BOA = nota_fiscal(
    numero=campo("000777", trecho="NOTA FISCAL DE SERVICOS No 000777"),
    data_emissao=campo("2026-12-05", trecho="Emissao: 05/12/2026"),
    valor_bruto=campo("42715.00", trecho="Valor bruto: R$ 42.715,00"),
)


@pytest.fixture
def cofre(config) -> Cofre:
    return Cofre.da_config(config)


@pytest.fixture
def analista(usuarios):
    return usuarios["analista"]


@pytest.fixture
def caso(db, cliente, novo_contrato, analista, hoje) -> Caso:
    """Caso com o termo de confidencialidade registrado: pronto para receber documentos."""
    caso = abrir_caso(db, cliente=cliente, contrato=novo_contrato(), produto=Produto.P2, analista=analista, usuario=analista, hoje=hoje)
    servico.registrar_termo(db, caso, referencia="Termo assinado por João Lima, pasta 12/2026", assinado_em=hoje, usuario=analista, hoje=hoje)
    return caso


@pytest.fixture
def enviar(db, caso, analista, cofre, hoje):
    def _enviar(conteudo: bytes | None = None, tipo: T | None = None, nome="doc.pdf", no_caso: Caso | None = None) -> Documento:
        return servico.receber_documento(
            db, no_caso or caso, nome=nome, conteudo=conteudo if conteudo is not None else pdf_de_texto(TEXTO_NOTA),
            tipo=tipo, usuario=analista, cofre=cofre, hoje=hoje, limite_bytes=25 * MB,
        )  # fmt: skip

    return _enviar


@pytest.fixture
def processar(db, cofre, config):
    def _processar(doc: Documento, ia) -> Documento:
        pipeline.processar(db, doc.id, cofre=cofre, ia=ia, config=config)
        db.refresh(doc)
        return doc

    return _processar


def _acoes(db, **filtro) -> list[str]:
    consulta = select(Evento).order_by(Evento.id)
    for coluna, valor in filtro.items():
        consulta = consulta.where(getattr(Evento, coluna) == valor)
    return [e.acao for e in db.scalars(consulta)]


def _ultimo(db, acao: str) -> Evento:
    return db.scalars(select(Evento).where(Evento.acao == acao).order_by(Evento.id.desc())).first()


def _campo(doc: Documento, caminho: str) -> CampoExtraido:
    return next(c for c in doc.campos if c.campo == caminho)


# ------------------------------------------------------------------ termo de confidencialidade


def test_sem_termo_de_confidencialidade_o_caso_nao_recebe_documentos(db, cliente, novo_contrato, analista, cofre, hoje):
    """Regra 7: termo de confidencialidade do cliente registrado no caso antes do upload."""
    caso = abrir_caso(db, cliente=cliente, contrato=novo_contrato(), produto=Produto.P2, analista=analista, usuario=analista, hoje=hoje)
    with pytest.raises(servico.ErroDeDocumento, match="Registre o termo de confidencialidade"):
        servico.receber_documento(db, caso, nome="a.pdf", conteudo=pdf_de_texto("x"), tipo=None, usuario=analista, cofre=cofre, hoje=hoje, limite_bytes=MB)
    assert caso.documentos == [] and caso.status is S.RASCUNHO


def test_registrar_o_termo_libera_o_caso_e_fica_no_log(db, cliente, novo_contrato, analista, hoje):
    caso = abrir_caso(db, cliente=cliente, contrato=novo_contrato(), produto=Produto.P2, analista=analista, usuario=analista, hoje=hoje)
    kw = {"usuario": analista, "hoje": hoje}
    with pytest.raises(servico.ErroDeDocumento, match="Identifique o termo"):
        servico.registrar_termo(db, caso, referencia="  ok ", assinado_em=hoje, **kw)
    with pytest.raises(servico.ErroDeDocumento, match="não pode ser futura"):
        servico.registrar_termo(db, caso, referencia="Termo do cliente", assinado_em=hoje + timedelta(days=1), **kw)
    assert not caso.termo_registrado

    servico.registrar_termo(db, caso, referencia="  Termo   assinado por João Lima ", assinado_em=hoje - timedelta(days=2), **kw)
    assert caso.termo_registrado and caso.termo_referencia == "Termo assinado por João Lima"
    assert caso.termo_registrado_por_id == analista.id and caso.termo_assinado_em == hoje - timedelta(days=2)
    assert caso.status is S.AGUARDANDO_DOCUMENTOS
    evento = _ultimo(db, "TERMO_CONFIDENCIALIDADE_REGISTRADO")
    assert evento.usuario_id == analista.id and evento.detalhes_json["referencia"] == "Termo assinado por João Lima"
    with pytest.raises(servico.ErroDeDocumento, match="já está registrado"):
        servico.registrar_termo(db, caso, referencia="Outro termo", assinado_em=hoje, **kw)


# ------------------------------------------------------------------ upload


def test_arquivo_e_guardado_cifrado_e_o_caso_passa_a_extraindo(db, caso, enviar, cofre, analista):
    original = pdf_de_texto(TEXTO_NOTA)
    doc = enviar(original, nome="C:\\Users\\joao\\Documentos\\nota fiscal.pdf")
    assert doc.status is SD.NA_FILA and doc.tipo is None and doc.formato == "pdf"
    assert doc.nome_arquivo == "nota fiscal.pdf"  # só o nome, sem o caminho da máquina de quem enviou
    assert doc.tamanho_bytes == len(original) and len(doc.hash_sha256) == 64
    assert doc.arquivo_cifrado != original and b"%PDF" not in doc.arquivo_cifrado
    assert servico.conteudo_do_documento(doc, cofre) == original
    assert caso.status is S.EXTRAINDO
    evento = _ultimo(db, "DOCUMENTO_ENVIADO")
    assert evento.usuario_id == analista.id and evento.entidade == "caso" and evento.entidade_id == caso.id
    assert evento.detalhes_json["sha256"] == doc.hash_sha256 and evento.detalhes_json["documento_id"] == doc.id


def test_upload_recusa_vazio_grande_formato_estranho_e_repetido(db, caso, enviar, analista, cofre, hoje):
    with pytest.raises(servico.ErroDeDocumento, match="vazio"):
        enviar(b"")
    with pytest.raises(servico.ErroDeDocumento, match="Formato não aceito"):
        enviar(b"PK\x03\x04 planilha.xlsx renomeada", nome="contrato.pdf")
    with pytest.raises(servico.ErroDeDocumento, match="limite de 1 MB"):
        servico.receber_documento(db, caso, nome="g.pdf", conteudo=b"%PDF-" + b"0" * MB, tipo=None, usuario=analista, cofre=cofre, hoje=hoje, limite_bytes=MB)
    assert caso.documentos == [] and caso.status is S.AGUARDANDO_DOCUMENTOS

    enviar(pdf_de_texto("um"))
    with pytest.raises(servico.ErroDeDocumento, match="já foi enviado"):
        enviar(pdf_de_texto("um"), nome="outro-nome.pdf")
    enviar(pdf_de_texto("dois"))
    assert len(caso.documentos) == 2


def test_o_mesmo_arquivo_pode_entrar_em_outro_caso(db, caso, enviar, cliente, novo_contrato, analista, hoje):
    outro = abrir_caso(db, cliente=cliente, contrato=novo_contrato(orgao="Tribunal de Justiça do Amapá", numero="9/2026"), produto=Produto.P2, analista=analista, usuario=analista, hoje=hoje)
    servico.registrar_termo(db, outro, referencia="Termo do segundo caso", assinado_em=hoje, usuario=analista, hoje=hoje)
    assert enviar(pdf_de_texto("igual")).hash_sha256 == enviar(pdf_de_texto("igual"), no_caso=outro).hash_sha256


def test_caso_suspenso_por_conflito_de_interesse_nao_recebe_nem_valida(db, caso, enviar, processar, usuarios, hoje):
    """Regra 5: conflito de interesse bloqueia — também a ingestão."""
    doc = processar(enviar(tipo=T.NOTA_FISCAL), IARoteirizada(extracoes=[NOTA_BOA]))
    impedimento, _ = registrar_impedimento(
        db, orgao=caso.contrato.orgao, membro_equipe="Sócio X", motivo="Parentesco", inicio=hoje, fim=None, usuario=usuarios["admin"], hoje=hoje
    )
    kw = {"usuario": usuarios["analista"], "hoje": hoje}
    with pytest.raises(CasoSuspenso):
        enviar(pdf_de_texto("novo"))
    with pytest.raises(CasoSuspenso):
        servico.validar_campo(db, _campo(doc, "tomador"), digitado="SESA", nao_consta=False, **kw)
    with pytest.raises(CasoSuspenso):
        servico.reprocessar(db, doc, usuarios["analista"], hoje)
    with pytest.raises(CasoSuspenso):
        servico.remover_documento(db, doc, usuarios["analista"], hoje)

    encerrar_impedimento(db, impedimento, fim=hoje - timedelta(days=1), usuario=usuarios["admin"], hoje=hoje)
    assert servico.validar_campo(db, _campo(doc, "tomador"), digitado="SESA", nao_consta=False, **kw) == "corrigido"


# ------------------------------------------------------------------ pipeline


def test_cpf_nao_e_guardado_nem_vai_para_a_ia(db, enviar, processar, cofre):
    """Regra 7: o CPF sai do texto antes de ele ser gravado ou enviado à IA."""
    ia = IARoteirizada(classificacao={"tipo": "nota_fiscal", "confianca": 0.97}, extracoes=[NOTA_BOA])
    doc = processar(enviar(), ia)
    assert doc.status is SD.EXTRAIDO and doc.paginas == 1 and doc.ocr is False
    paginas = pipeline.paginas_do_documento(doc, cofre)
    assert "[CPF]" in paginas[0] and "529.982.247-25" not in paginas[0]
    assert b"NOTA FISCAL" not in doc.texto_cifrado  # o texto lido também fica cifrado
    assert len(ia.chamadas) == 2
    for chamada in ia.chamadas:
        assert "[CPF]" in chamada["mensagem"] and "529.982.247-25" not in chamada["mensagem"]
        assert chamada["referencia"] == doc.hash_sha256


def test_classificacao_e_extracao_ficam_registradas(db, enviar, processar, config):
    ia = IARoteirizada(classificacao={"tipo": "nota_fiscal", "confianca": 0.97}, extracoes=[NOTA_BOA])
    doc = processar(enviar(), ia)
    assert doc.tipo is T.NOTA_FISCAL and doc.tipo_confianca == 0.97 and doc.modelo_ia == "simulado"
    assert ia.chamadas[0]["modelo"] == config.ia_modelo_classificacao == "claude-haiku-5-5"
    assert ia.chamadas[1]["modelo"] == config.ia_modelo_extracao == "claude-sonnet-5-5"
    assert _acoes(db, entidade="documento", entidade_id=doc.id) == ["DOCUMENTO_CLASSIFICADO", "DOCUMENTO_EXTRAIDO"]
    extraido = _ultimo(db, "DOCUMENTO_EXTRAIDO")
    assert extraido.usuario_id is None  # ação do sistema
    assert extraido.detalhes_json == {"tipo": "nota_fiscal", "modelo": "simulado", "tentativas": 1, "campos": 8, "pendentes": 5}


def test_campo_so_e_aceito_sozinho_com_valor_confianca_e_trecho_conferido(db, enviar, processar):
    """A conferência do trecho é do Python: confiança alta declarada pela IA não basta."""
    extracao = nota_fiscal(
        numero=campo("000777", trecho="NOTA FISCAL DE SERVICOS No 000777", confianca=0.99),  # tudo certo
        data_emissao=campo("2026-12-05", trecho="Emissao: 05/12/2026", confianca=0.84),  # confiança abaixo do limiar
        valor_bruto=campo("99999.00", trecho="Valor bruto: R$ 99.999,00", confianca=0.99),  # trecho inventado
        valor_iss=campo("2135.75", pagina=2, trecho="Valor bruto: R$ 42.715,00", confianca=0.99),  # página que não existe
        valor_liquido=campo("42715.00", trecho="valor  BRUTO: r$ 42.715,00", confianca=0.85),  # caixa e espaços não importam
    )
    doc = processar(enviar(tipo=T.NOTA_FISCAL), IARoteirizada(extracoes=[extracao]))
    aceitos = {c.campo for c in doc.campos if c.aceito_automaticamente}
    assert aceitos == {"numero", "valor_liquido"}
    assert {c.campo for c in doc.campos if c.pendente} == {"data_emissao", "competencia", "tomador", "descricao_servicos", "valor_bruto", "valor_iss"}
    assert _campo(doc, "valor_bruto").trecho_conferido is False and _campo(doc, "data_emissao").trecho_conferido is True
    assert _campo(doc, "tomador").valor is None and _campo(doc, "tomador").confianca == 0.0
    assert doc.status is SD.EXTRAIDO
    assert servico.indicadores([doc]) == servico.Indicadores(campos=8, aceitos=2, pendentes=6, validados=0)
    # confiança do documento: média simples, calculada pelo Python
    assert doc.confianca == pytest.approx((0.99 + 0.84 + 0.99 + 0.99 + 0.85) / 8)
    assert [c.ordem for c in doc.campos] == list(range(8)) and doc.campos[0].rotulo == "Número da nota"


def test_tipo_informado_no_envio_dispensa_a_classificacao(db, enviar, processar):
    ia = IARoteirizada(extracoes=[NOTA_BOA])
    doc = processar(enviar(tipo=T.NOTA_FISCAL), ia)
    assert doc.tipo is T.NOTA_FISCAL and doc.tipo_confianca is None
    assert len(ia.chamadas) == 1 and ia.extracoes_pedidas == ia.chamadas


def test_classificacao_incerta_espera_o_analista_confirmar_o_tipo(db, caso, enviar, processar, analista, hoje):
    ia = IARoteirizada(classificacao={"tipo": "nota_fiscal", "confianca": 0.72}, extracoes=[NOTA_BOA])
    doc = processar(enviar(), ia)
    assert doc.status is SD.AGUARDANDO_TIPO and doc.tipo is T.NOTA_FISCAL and doc.tipo_confianca == 0.72
    assert ia.extracoes_pedidas == [] and doc.campos == []
    assert caso.status is S.VALIDACAO_CAMPOS  # nada mais na fila: o caso espera o analista
    assert servico.pendencias_do_caso(caso) == ["1 documento(s) aguardando a confirmação do tipo."]

    servico.definir_tipo(db, doc, T.NOTA_FISCAL, analista, hoje)
    assert doc.status is SD.NA_FILA and doc.tipo_confianca is None
    assert _ultimo(db, "DOCUMENTO_TIPO_DEFINIDO").detalhes_json == {"de": "nota_fiscal", "para": "nota_fiscal"}
    processar(doc, ia)
    assert doc.status is SD.EXTRAIDO and len(ia.chamadas) == 2  # não classificou de novo, nem leu o arquivo de novo
    with pytest.raises(servico.ErroDeDocumento, match="na fila ou em processamento"):
        doc.status = SD.NA_FILA
        servico.definir_tipo(db, doc, T.CCT, analista, hoje)


@pytest.mark.parametrize("tipo", [T.ADITIVO, T.ESCALA, T.EDITAL, T.OUTRO])
def test_tipo_sem_schema_fica_guardado_sem_extracao(db, caso, enviar, processar, tipo):
    ia = IARoteirizada()
    doc = processar(enviar(tipo=tipo), ia)
    assert doc.status is SD.SEM_EXTRACAO and doc.campos == [] and ia.chamadas == []
    assert servico.pendencias_do_caso(caso) == []


def test_json_invalido_duas_vezes_deixa_o_documento_em_falha_e_abre_o_preenchimento_manual(db, caso, enviar, processar, analista, hoje):
    doc = processar(enviar(tipo=T.NOTA_FISCAL), IARoteirizada(extracoes=["{", "{"]))
    assert doc.status is SD.FALHOU and "dados inválidos nas 2 tentativas" in doc.erro
    assert doc.campos == [] and _ultimo(db, "DOCUMENTO_FALHOU").entidade_id == doc.id
    assert caso.status is S.VALIDACAO_CAMPOS
    assert servico.pendencias_do_caso(caso) == ["1 documento(s) com falha: reprocesse, preencha à mão ou remova."]

    servico.preencher_manualmente(db, doc, analista, hoje)
    assert doc.status is SD.EXTRAIDO and len(doc.campos) == 8 and doc.modelo_ia is None
    assert all(c.pendente and c.valor is None for c in doc.campos)
    assert servico.validar_campo(db, _campo(doc, "valor_bruto"), digitado="42.715,00", nao_consta=False, usuario=analista, hoje=hoje) == "corrigido"
    with pytest.raises(servico.ErroDeDocumento, match="só se aplica a documento cujo processamento falhou"):
        servico.preencher_manualmente(db, doc, analista, hoje)


@pytest.mark.parametrize(
    "falha, mensagem",
    [
        (ErroIA("Limite de uso da API atingido. Tente reprocessar em alguns minutos."), "Limite de uso da API"),
        (RuntimeError("detalhe interno com caminho /opt/segredo"), "Erro inesperado no processamento"),
    ],
)
def test_falha_da_ia_nunca_deixa_o_documento_processando(db, enviar, processar, falha, mensagem):
    doc = processar(enviar(tipo=T.NOTA_FISCAL), IARoteirizada(extracoes=[falha]))
    assert doc.status is SD.FALHOU and mensagem in doc.erro and "/opt/segredo" not in doc.erro


def test_documento_sem_texto_nenhum_falha_com_mensagem_clara(db, enviar, processar, monkeypatch):
    monkeypatch.setattr(ocr, "_ocr", lambda imagem: "")
    doc = processar(enviar(pdf_de_texto("")), IARoteirizada())
    assert doc.status is SD.FALHOU and "Nenhum texto foi encontrado" in doc.erro and doc.ocr is True


def test_arquivo_ilegivel_e_chave_trocada_viram_falha(db, enviar, processar, config):
    doc = processar(enviar(b"%PDF-1.4 lixo"), IARoteirizada())
    assert doc.status is SD.FALHOU and "corrompido" in doc.erro
    outro = enviar(pdf_de_texto("legivel"))
    from cryptography.fernet import Fernet

    pipeline.processar(db, outro.id, cofre=Cofre(Fernet.generate_key().decode()), ia=IARoteirizada(), config=config)
    db.refresh(outro)
    assert outro.status is SD.FALHOU and "não pôde ser decifrado" in outro.erro


def test_documento_fora_da_fila_nao_e_processado_de_novo(db, enviar, processar):
    doc = processar(enviar(tipo=T.NOTA_FISCAL), IARoteirizada(extracoes=[NOTA_BOA]))
    ia = IARoteirizada(extracoes=[NOTA_BOA])
    processar(doc, ia)  # segunda execução do mesmo trabalho (fila duplicada)
    assert ia.chamadas == [] and doc.status is SD.EXTRAIDO
    pipeline.processar(db, 99999, cofre=None, ia=ia, config=None)  # documento removido: nada acontece


def test_caso_so_vai_para_a_validacao_quando_a_fila_esvazia(db, caso, enviar, processar):
    a, b = enviar(pdf_de_texto("primeiro"), tipo=T.EDITAL), enviar(tipo=T.NOTA_FISCAL)
    processar(a, IARoteirizada())
    assert caso.status is S.EXTRAINDO
    processar(b, IARoteirizada(extracoes=[NOTA_BOA]))
    assert caso.status is S.VALIDACAO_CAMPOS
    mudanca = _ultimo(db, "CASO_STATUS_ALTERADO")
    assert mudanca.usuario_id is None and mudanca.detalhes_json["para"] == "VALIDACAO_CAMPOS"


def test_caso_suspenso_nao_avanca_sozinho_e_retoma_depois(db, caso, enviar, processar, usuarios, hoje):
    doc = enviar(tipo=T.NOTA_FISCAL)
    impedimento, _ = registrar_impedimento(
        db, orgao=caso.contrato.orgao, membro_equipe="Sócio X", motivo="Parentesco", inicio=hoje, fim=None, usuario=usuarios["admin"], hoje=hoje
    )
    processar(doc, IARoteirizada(extracoes=[NOTA_BOA]))
    assert doc.status is SD.EXTRAIDO and caso.status is S.EXTRAINDO
    encerrar_impedimento(db, impedimento, fim=hoje - timedelta(days=1), usuario=usuarios["admin"], hoje=hoje)
    pipeline.sincronizar_caso(db, caso, hoje)
    assert caso.status is S.VALIDACAO_CAMPOS


# ------------------------------------------------------------------ validação de campos


@pytest.fixture
def nota(enviar, processar) -> Documento:
    return processar(enviar(tipo=T.NOTA_FISCAL), IARoteirizada(extracoes=[NOTA_BOA]))


def test_analista_confirma_corrige_ou_declara_ausente(db, nota, analista, hoje):
    kw = {"usuario": analista, "hoje": hoje}
    bruto, tomador, iss = _campo(nota, "valor_bruto"), _campo(nota, "tomador"), _campo(nota, "valor_iss")

    assert servico.validar_campo(db, bruto, digitado="42.715,00", nao_consta=False, **kw) == "confirmado"
    assert bruto.valor == "42715.00" and bruto.validado and not bruto.corrigido and bruto.validado_por == analista.id

    assert servico.validar_campo(db, tomador, digitado="Secretaria de Estado da Saúde", nao_consta=False, **kw) == "corrigido"
    assert tomador.valor == "Secretaria de Estado da Saúde" and tomador.valor_original is None and tomador.corrigido

    assert servico.validar_campo(db, iss, digitado="ignorado", nao_consta=True, **kw) == "nao_consta"
    assert iss.valor is None and iss.validado and not iss.pendente

    evento = _ultimo(db, "CAMPO_VALIDADO")
    assert evento.usuario_id == analista.id and evento.entidade_id == nota.id
    assert evento.detalhes_json == {"campo": "valor_iss", "rotulo": "ISS", "acao": "nao_consta", "de": None, "para": None}


def test_correcao_guarda_o_valor_original_da_ia(db, nota, analista, hoje):
    numero = _campo(nota, "numero")
    assert numero.aceito_automaticamente
    servico.validar_campo(db, numero, digitado="000778", nao_consta=False, usuario=analista, hoje=hoje)
    assert numero.valor == "000778" and numero.valor_original == "000777" and numero.corrigido
    assert _ultimo(db, "CAMPO_VALIDADO").detalhes_json["de"] == "000777"
    # o indicador do aceite continua contando o que a IA acertou sozinha, não o que a pessoa fez depois
    assert servico.indicadores([nota]).aceitos == 3


def test_valor_digitado_fora_do_formato_nao_altera_o_campo(db, nota, analista, hoje):
    bruto = _campo(nota, "valor_bruto")
    antes = len(_acoes(db))
    for digitado in ("quarenta mil", "", "42.715,001"):
        with pytest.raises(ValorInvalido):
            servico.validar_campo(db, bruto, digitado=digitado, nao_consta=False, usuario=analista, hoje=hoje)
    db.rollback()
    assert bruto.valor == "42715.00" and not bruto.validado and len(_acoes(db)) == antes


def test_documento_fica_validado_quando_acabam_as_pendencias(db, caso, nota, analista, hoje):
    assert nota.status is SD.EXTRAIDO
    assert servico.pendencias_do_caso(caso) == ["5 campo(s) aguardando validação."]
    with pytest.raises(servico.ErroDeDocumento, match="5 campo\\(s\\) aguardando validação"):
        servico.concluir_validacao(db, caso, analista, hoje)
    for campo_ in [c for c in nota.campos if c.pendente]:
        servico.validar_campo(db, campo_, digitado="", nao_consta=True, usuario=analista, hoje=hoje)
    assert nota.status is SD.VALIDADO and servico.pendencias_do_caso(caso) == []
    assert servico.indicadores([nota]) == servico.Indicadores(campos=8, aceitos=3, pendentes=0, validados=5)

    servico.concluir_validacao(db, caso, analista, hoje)
    assert caso.status is S.CALCULANDO
    # depois de concluída a validação, os documentos não mudam mais
    for operacao in (
        lambda: servico.validar_campo(db, nota.campos[0], digitado="1", nao_consta=False, usuario=analista, hoje=hoje),
        lambda: servico.remover_documento(db, nota, analista, hoje),
        lambda: servico.reprocessar(db, nota, analista, hoje),
    ):
        with pytest.raises(servico.ErroDeDocumento, match="não podem mais ser alterados"):
            operacao()


def test_concluir_validacao_exige_a_etapa_certa_e_ao_menos_um_documento(db, caso, analista, hoje):
    with pytest.raises(servico.ErroDeDocumento, match="não está na etapa de validação"):
        servico.concluir_validacao(db, caso, analista, hoje)
    mudar_status(db, caso, S.EXTRAINDO, analista, hoje)
    mudar_status(db, caso, S.VALIDACAO_CAMPOS, analista, hoje)
    with pytest.raises(servico.ErroDeDocumento, match="Nenhum documento foi enviado"):
        servico.concluir_validacao(db, caso, analista, hoje)


def test_valor_para_tela_usa_o_formato_brasileiro():
    from app.dominio.enums import TipoDado as D

    assert servico.valor_para_tela(D.DINHEIRO, "42715.00") == "42.715,00"
    assert servico.valor_para_tela(D.DATA, "2026-03-01") == "01/03/2026"
    assert servico.valor_para_tela(D.PERCENTUAL, "-6.00") == "-6,00"
    assert servico.valor_para_tela(D.INTEIRO, "10") == "10" and servico.valor_para_tela(D.TEXTO, None) == ""


# ------------------------------------------------------------------ remover e reprocessar


def test_remover_apaga_o_documento_e_os_campos_e_deixa_rastro(db, caso, nota, analista, hoje):
    doc_id, sha = nota.id, nota.hash_sha256
    servico.remover_documento(db, nota, analista, hoje)
    assert db.get(Documento, doc_id) is None and caso.documentos == []
    assert db.scalar(select(CampoExtraido).where(CampoExtraido.documento_id == doc_id)) is None
    evento = _ultimo(db, "DOCUMENTO_REMOVIDO")
    assert evento.entidade == "caso" and evento.detalhes_json["sha256"] == sha and evento.usuario_id == analista.id


def test_reprocessar_refaz_a_extracao_e_apaga_as_validacoes(db, nota, processar, analista, hoje):
    servico.validar_campo(db, _campo(nota, "tomador"), digitado="SESA", nao_consta=False, usuario=analista, hoje=hoje)
    servico.reprocessar(db, nota, analista, hoje)
    assert nota.status is SD.NA_FILA and nota.campos == [] and nota.extraido_json is None
    assert nota.tipo is T.NOTA_FISCAL  # tipo informado por pessoa é mantido
    with pytest.raises(servico.ErroDeDocumento, match="já está na fila"):
        servico.reprocessar(db, nota, analista, hoje)
    processar(nota, IARoteirizada(extracoes=[NOTA_BOA]))
    assert nota.status is SD.EXTRAIDO and not _campo(nota, "tomador").validado


def test_reprocessar_refaz_tambem_a_classificacao_que_veio_da_ia(db, enviar, processar, analista, hoje):
    doc = processar(enviar(), IARoteirizada(classificacao={"tipo": "cct", "confianca": 0.4}))
    servico.reprocessar(db, doc, analista, hoje)
    assert doc.tipo is None and doc.tipo_confianca is None and doc.status is SD.NA_FILA


def test_processamento_travado_pode_ser_destravado_depois_de_dez_minutos(db, enviar, analista, hoje):
    doc = enviar(tipo=T.NOTA_FISCAL)
    doc.status = SD.PROCESSANDO
    doc.processamento_iniciado_em = agora_utc() - timedelta(minutes=3)
    db.commit()
    assert not servico.pode_destravar(doc)
    with pytest.raises(servico.ErroDeDocumento, match="já está na fila ou em processamento"):
        servico.reprocessar(db, doc, analista, hoje)
    with pytest.raises(servico.ErroDeDocumento, match="sendo processado"):
        servico.remover_documento(db, doc, analista, hoje)

    doc.processamento_iniciado_em = agora_utc() - timedelta(minutes=11)
    db.commit()
    db.refresh(doc)
    assert servico.pode_destravar(doc)
    servico.reprocessar(db, doc, analista, hoje)
    assert doc.status is SD.NA_FILA


# ------------------------------------------------------------------ folha: vínculo e mascaramento


@pytest.fixture
def folha(db, enviar, processar, config) -> Documento:
    """A folha de exemplo, extraída pela IA simulada (respostas fixas de tests/fixtures)."""
    from app.ia.cliente import criar_cliente

    return processar(enviar((FIXTURES / "folha.pdf").read_bytes(), nome="folha.pdf"), criar_cliente(config))


def test_folha_de_exemplo_nomes_extraidos_cpf_nunca(db, folha, cofre):
    assert folha.tipo is T.FOLHA and folha.status is SD.EXTRAIDO and len(folha.campos) == 41
    pessoais = [c for c in folha.campos if c.pessoal]
    assert [c.valor for c in pessoais][:2] == ["Ana Beatriz Monteiro Lima", "Carlos Eduardo Pantoja"]
    assert {c.campo for c in folha.campos if c.pendente} == {"empregados[2].horas_extras", "empregados[3].posto"}
    texto = "\n".join(pipeline.paginas_do_documento(folha, cofre))
    assert texto.count("[CPF]") == 5
    import re

    assert not re.search(r"\d{3}\.\d{3}\.\d{3}-\d{2}", texto)
    assert not any(re.search(r"\d{3}\.\d{3}\.\d{3}-\d{2}", c.trecho_origem or "") for c in folha.campos)


def test_mascarar_a_folha_exige_validacao_completa_e_e_irreversivel(db, caso, folha, analista, hoje):
    """Regra 7: mascaramento de CPF e nome depois do vínculo empregado → posto."""
    kw = {"usuario": analista, "hoje": hoje}
    with pytest.raises(servico.ErroDeDocumento, match="Valide todos os campos da folha"):
        servico.mascarar_folha(db, folha, analista, hoje)
    servico.validar_campo(db, _campo(folha, "empregados[2].horas_extras"), digitado="130,00", nao_consta=False, **kw)
    servico.validar_campo(db, _campo(folha, "empregados[3].posto"), digitado="Sede administrativa da SESA", nao_consta=False, **kw)
    assert folha.status is SD.VALIDADO
    assert servico.pendencias_do_caso(caso) == ["1 folha(s) de pagamento com dados pessoais ainda não mascarados."]

    assert servico.mascarar_folha(db, folha, analista, hoje) == 5
    db.refresh(folha)
    assert [c.valor for c in folha.campos if c.pessoal] == ["A. B. M. L.", "C. E. P.", "D. M. S.", "E. F. C.", "F. T. N."]
    assert all(c.valor_original == c.valor for c in folha.campos if c.pessoal)
    tudo = " ".join(f"{c.valor} {c.valor_original} {c.trecho_origem}" for c in folha.campos) + str(folha.extraido_json)
    for nome in ("Monteiro", "Pantoja", "Deusa", "Edmilson", "Francisca", "MONTEIRO", "PANTOJA"):
        assert nome not in tudo
    # o que o dossiê usa continua lá: função, salário, posto
    assert _campo(folha, "empregados[0].funcao").valor == "Servente de limpeza"
    assert _campo(folha, "empregados[2].horas_extras").valor == "130.00"
    assert folha.extraido_json["empregados"][0]["nome"]["valor"] == "A. B. M. L."
    assert _ultimo(db, "FOLHA_MASCARADA").detalhes_json == {"empregados": 5}
    assert servico.pendencias_do_caso(caso) == []

    with pytest.raises(servico.ErroDeDocumento, match="já foram mascarados"):
        servico.mascarar_folha(db, folha, analista, hoje)
    with pytest.raises(servico.ErroDeDocumento, match="não podem mais ser alterados"):
        servico.validar_campo(db, _campo(folha, "empregados[0].funcao"), digitado="Outra", nao_consta=False, **kw)


def test_nome_de_empregado_nao_vai_para_o_log(db, folha, analista, hoje):
    nome = _campo(folha, "empregados[0].nome")
    servico.validar_campo(db, nome, digitado="Ana Beatriz Monteiro de Lima", nao_consta=False, usuario=analista, hoje=hoje)
    evento = _ultimo(db, "CAMPO_VALIDADO")
    assert evento.detalhes_json == {"campo": "empregados[0].nome", "rotulo": "Nome", "acao": "corrigido"}
    todos = " ".join(str(e.detalhes_json) for e in db.scalars(select(Evento)))
    assert "Monteiro" not in todos and "Pantoja" not in todos


def test_so_a_folha_tem_dados_pessoais_a_mascarar(db, nota, analista, hoje):
    with pytest.raises(servico.ErroDeDocumento, match="Só a folha de pagamento"):
        servico.mascarar_folha(db, nota, analista, hoje)
