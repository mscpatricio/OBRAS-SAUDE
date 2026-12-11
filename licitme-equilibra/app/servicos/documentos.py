"""Documentos do caso: termo de confidencialidade, upload cifrado, validação dos campos
extraídos, mascaramento da folha e passagem para o cálculo."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import CampoExtraido, Caso, Documento, Evento, Usuario, agora_utc
from app.dominio.enums import Perfil, StatusCaso, StatusDocumento, TipoDado, TipoDocumento
from app.dominio.validadores import formatar_brl
from app.ingestao import ocr, pipeline
from app.ingestao.privacidade import mascarar_nome, retirar_nomes
from app.ingestao.schemas import SCHEMAS
from app.ingestao.schemas.base import achatar, normalizar_digitado
from app.servicos import eventos
from app.servicos.casos import CasoSuspenso, ErroDeCaso, impedimentos_do_caso, mudar_status
from app.servicos.cofre import Cofre

S = StatusCaso
SD = StatusDocumento

# Etapas em que o caso recebe documentos e validações
ETAPAS_DE_DOCUMENTOS = frozenset({S.AGUARDANDO_DOCUMENTOS, S.EXTRAINDO, S.VALIDACAO_CAMPOS})
MINUTOS_PARA_DESTRAVAR = 10


class ErroDeDocumento(ErroDeCaso):
    """Operação recusada por regra de negócio; a mensagem pode ser mostrada ao usuário."""


def _exigir_caso_livre(db: Session, caso: Caso, hoje: date) -> None:
    suspensao = impedimentos_do_caso(db, caso, hoje)
    if suspensao:
        raise CasoSuspenso(suspensao)


def _exigir_etapa_de_documentos(db: Session, caso: Caso, hoje: date) -> None:
    _exigir_caso_livre(db, caso, hoje)
    if caso.status not in ETAPAS_DE_DOCUMENTOS:
        raise ErroDeDocumento(f"O caso está em “{caso.status.rotulo}”: os documentos não podem mais ser alterados.")


# ------------------------------------------------------------------ termo de confidencialidade


def registrar_termo(
    db: Session, caso: Caso, *, referencia: str, assinado_em: date, usuario: Usuario, hoje: date, ip: str | None = None
) -> None:
    """Registra o termo de confidencialidade do cliente. Sem ele o caso não recebe documentos."""
    referencia = " ".join((referencia or "").split())
    if caso.termo_registrado:
        raise ErroDeDocumento("O termo de confidencialidade deste caso já está registrado.")
    if len(referencia) < 5:
        raise ErroDeDocumento("Identifique o termo: quem assinou e onde ele está arquivado.")
    if len(referencia) > 200:
        raise ErroDeDocumento("A identificação do termo tem no máximo 200 caracteres.")
    if assinado_em > hoje:
        raise ErroDeDocumento("A data de assinatura do termo não pode ser futura.")
    _exigir_caso_livre(db, caso, hoje)
    caso.termo_referencia = referencia
    caso.termo_assinado_em = assinado_em
    caso.termo_registrado_em = agora_utc()
    caso.termo_registrado_por_id = usuario.id
    eventos.registrar(
        db,
        "TERMO_CONFIDENCIALIDADE_REGISTRADO",
        usuario=usuario,
        entidade="caso",
        entidade_id=caso.id,
        detalhes={"referencia": referencia, "assinado_em": assinado_em.isoformat()},
        ip=ip,
    )
    if caso.status is S.RASCUNHO:
        mudar_status(db, caso, S.AGUARDANDO_DOCUMENTOS, usuario, hoje, ip)
    else:
        db.commit()


# ------------------------------------------------------------------ upload


def _nome_seguro(nome: str | None) -> str:
    nome = re.split(r"[\\/]", nome or "")[-1]
    nome = re.sub(r"[\x00-\x1f\x7f]", "", nome).strip()
    return nome[:255] or "documento"


def receber_documento(
    db: Session,
    caso: Caso,
    *,
    nome: str | None,
    conteudo: bytes,
    tipo: TipoDocumento | None,
    usuario: Usuario,
    cofre: Cofre,
    hoje: date,
    limite_bytes: int,
    ip: str | None = None,
) -> Documento:
    """Guarda o arquivo cifrado e deixa o documento na fila de processamento.

    `tipo` nulo = a IA classifica. O conteúdo em claro nunca é gravado no banco."""
    if not caso.termo_registrado:
        raise ErroDeDocumento("Registre o termo de confidencialidade do cliente antes de enviar documentos.")
    _exigir_etapa_de_documentos(db, caso, hoje)
    if not conteudo:
        raise ErroDeDocumento("O arquivo está vazio.")
    if len(conteudo) > limite_bytes:
        raise ErroDeDocumento(f"O arquivo passa do limite de {limite_bytes // (1024 * 1024)} MB.")
    formato = ocr.identificar_formato(conteudo)
    if formato is None:
        raise ErroDeDocumento("Formato não aceito. Envie PDF, PNG ou JPEG.")
    sha256 = hashlib.sha256(conteudo).hexdigest()
    if db.scalar(select(Documento.id).where(Documento.caso_id == caso.id, Documento.hash_sha256 == sha256)):
        raise ErroDeDocumento("Este mesmo arquivo já foi enviado para este caso.")

    doc = Documento(
        caso=caso,  # pela relação, para a lista de documentos do caso já refletir o envio
        tipo=tipo,
        nome_arquivo=_nome_seguro(nome),
        formato=formato,
        tamanho_bytes=len(conteudo),
        arquivo_cifrado=cofre.cifrar(conteudo),
        hash_sha256=sha256,
        status=SD.NA_FILA,
        enviado_por_id=usuario.id,
    )
    db.add(doc)
    db.flush()
    eventos.registrar(
        db,
        "DOCUMENTO_ENVIADO",
        usuario=usuario,
        entidade="caso",
        entidade_id=caso.id,
        detalhes={
            "documento_id": doc.id,
            "nome": doc.nome_arquivo,
            "sha256": sha256,
            "bytes": doc.tamanho_bytes,
            "tipo_informado": tipo.value if tipo else None,
        },
        ip=ip,
    )
    if caso.status is S.AGUARDANDO_DOCUMENTOS:
        mudar_status(db, caso, S.EXTRAINDO, usuario, hoje, ip)
    else:
        db.commit()
    return doc


def pode_baixar_original(doc: Documento, usuario: Usuario) -> bool:
    """O original de uma folha mascarada ainda mostra nome e CPF: depois do mascaramento, só o
    admin o baixa (decisão do cliente interno em 12/2026). Os demais documentos: admin e analista."""
    if doc.mascarado_em is not None:
        return usuario.perfil is Perfil.ADMIN
    return usuario.perfil in (Perfil.ADMIN, Perfil.ANALISTA)


def conteudo_do_documento(doc: Documento, cofre: Cofre) -> bytes:
    if doc.arquivo_cifrado is None:
        raise ErroDeDocumento("O arquivo bruto deste documento já foi excluído (LGPD).")
    return cofre.decifrar(doc.arquivo_cifrado)


def registrar_acesso(
    db: Session,
    doc: Documento,
    acao: str,
    usuario: Usuario,
    ip: str | None = None,
    *,
    se_nao_houver_em_minutos: int | None = None,
) -> None:
    """Quem viu ou baixou o documento (log imutável).

    Com `se_nao_houver_em_minutos`, só registra se o mesmo usuário não tiver o mesmo acesso a
    este documento registrado nesse intervalo — é o caso das imagens de página, pedidas
    várias vezes durante uma mesma validação."""
    if se_nao_houver_em_minutos is not None:
        desde = agora_utc() - timedelta(minutes=se_nao_houver_em_minutos)
        recente = db.scalar(
            select(Evento.id).where(
                Evento.acao == acao,
                Evento.entidade == "documento",
                Evento.entidade_id == doc.id,
                Evento.usuario_id == usuario.id,
                Evento.criado_em >= desde,
            )
        )
        if recente is not None:
            return
    eventos.registrar(db, acao, usuario=usuario, entidade="documento", entidade_id=doc.id, ip=ip)
    db.commit()


def remover_documento(db: Session, doc: Documento, usuario: Usuario, hoje: date, ip: str | None = None) -> None:
    """Apaga um documento enviado por engano, com os campos extraídos dele."""
    caso = doc.caso
    _exigir_etapa_de_documentos(db, caso, hoje)
    if doc.status is SD.PROCESSANDO and not pode_destravar(doc):
        raise ErroDeDocumento("O documento está sendo processado. Aguarde o fim do processamento.")
    eventos.registrar(
        db,
        "DOCUMENTO_REMOVIDO",
        usuario=usuario,
        entidade="caso",
        entidade_id=caso.id,
        detalhes={"documento_id": doc.id, "nome": doc.nome_arquivo, "sha256": doc.hash_sha256},
        ip=ip,
    )
    db.delete(doc)
    db.commit()
    db.refresh(caso)


# ------------------------------------------------------------------ tipo e reprocessamento


def pode_destravar(doc: Documento) -> bool:
    """Um processamento parado há mais de alguns minutos (servidor reiniciado, worker caído)."""
    if doc.status is not SD.PROCESSANDO or doc.processamento_iniciado_em is None:
        return False
    inicio = doc.processamento_iniciado_em
    if inicio.tzinfo is None:  # o SQLite devolve sem fuso; o valor gravado é UTC
        inicio = inicio.replace(tzinfo=agora_utc().tzinfo)
    return (agora_utc() - inicio).total_seconds() > MINUTOS_PARA_DESTRAVAR * 60


def _exigir_sem_mascara(doc: Documento) -> None:
    """Refazer a extração de uma folha mascarada traria de volta nomes que a equipe decidiu
    apagar. O mascaramento não tem volta: se a folha estiver errada, remove-se e envia-se outra."""
    if doc.mascarado_em is not None:
        raise ErroDeDocumento(
            "Os dados pessoais desta folha já foram mascarados: a extração não pode ser refeita "
            "nem o tipo trocado. Se a folha estiver errada, remova o documento e envie outro."
        )


def _voltar_para_a_fila(db: Session, doc: Documento) -> None:
    doc.campos.clear()
    doc.extraido_json = None
    doc.confianca = None
    doc.modelo_ia = None
    doc.mascarado_em = None
    doc.erro = None
    doc.status = SD.NA_FILA


def definir_tipo(
    db: Session, doc: Documento, tipo: TipoDocumento, usuario: Usuario, hoje: date, ip: str | None = None
) -> None:
    """O analista confirma ou corrige o tipo; a extração é refeita com o schema do tipo novo."""
    _exigir_etapa_de_documentos(db, doc.caso, hoje)
    if doc.status.em_andamento:
        raise ErroDeDocumento("O documento está na fila ou em processamento.")
    _exigir_sem_mascara(doc)
    anterior = doc.tipo
    _voltar_para_a_fila(db, doc)
    doc.tipo = tipo
    doc.tipo_confianca = None  # tipo definido por pessoa
    eventos.registrar(
        db,
        "DOCUMENTO_TIPO_DEFINIDO",
        usuario=usuario,
        entidade="documento",
        entidade_id=doc.id,
        detalhes={"de": anterior.value if anterior else None, "para": tipo.value},
        ip=ip,
    )
    db.commit()


def reprocessar(db: Session, doc: Documento, usuario: Usuario, hoje: date, ip: str | None = None) -> None:
    """Refaz a classificação (se o tipo veio da IA) e a extração. Apaga as validações já feitas."""
    _exigir_etapa_de_documentos(db, doc.caso, hoje)
    if doc.status is SD.NA_FILA or (doc.status is SD.PROCESSANDO and not pode_destravar(doc)):
        raise ErroDeDocumento("O documento já está na fila ou em processamento.")
    if doc.arquivo_cifrado is None and doc.texto_cifrado is None:
        raise ErroDeDocumento("O arquivo bruto deste documento já foi excluído (LGPD).")
    _exigir_sem_mascara(doc)
    _voltar_para_a_fila(db, doc)
    if doc.tipo_confianca is not None:
        doc.tipo = None
        doc.tipo_confianca = None
    eventos.registrar(db, "DOCUMENTO_REPROCESSADO", usuario=usuario, entidade="documento", entidade_id=doc.id, ip=ip)
    db.commit()


def preencher_manualmente(db: Session, doc: Documento, usuario: Usuario, hoje: date, ip: str | None = None) -> None:
    """Quando a IA falha: abre os campos do schema em branco para o analista preencher.

    Limite desta fase: listas (postos, empregados, pisos) não podem ser acrescentadas à mão."""
    _exigir_etapa_de_documentos(db, doc.caso, hoje)
    if doc.status is not SD.FALHOU:
        raise ErroDeDocumento("O preenchimento manual só se aplica a documento cujo processamento falhou.")
    if doc.tipo not in SCHEMAS:
        raise ErroDeDocumento("Defina antes um tipo de documento que tenha campos a extrair.")
    pipeline.gravar_extracao(db, doc, SCHEMAS[doc.tipo].vazio(), [], None)
    eventos.registrar(db, "DOCUMENTO_PREENCHIMENTO_MANUAL", usuario=usuario, entidade="documento", entidade_id=doc.id, ip=ip)
    db.commit()


# ------------------------------------------------------------------ validação de campos


def valor_para_tela(tipo: TipoDado, valor: str | None) -> str:
    """Formato canônico → formato brasileiro, só para exibição."""
    if valor is None:
        return ""
    try:
        if tipo is TipoDado.DATA:
            return date.fromisoformat(valor).strftime("%d/%m/%Y")
        if tipo is TipoDado.DINHEIRO:
            return formatar_brl(Decimal(valor)).replace("R$", "").strip()
        if tipo in (TipoDado.PERCENTUAL, TipoDado.DECIMAL):
            return valor.replace(".", ",")
    except (ValueError, ArithmeticError):
        pass
    return valor


def validar_campo(
    db: Session,
    campo: CampoExtraido,
    *,
    digitado: str | None,
    nao_consta: bool,
    usuario: Usuario,
    hoje: date,
    ip: str | None = None,
) -> str:
    """O analista confirma, corrige ou declara ausente um campo. Devolve o que aconteceu:
    "confirmado", "corrigido" ou "nao_consta". Levanta `ValorInvalido` se o formato não servir."""
    doc = campo.documento
    _exigir_etapa_de_documentos(db, doc.caso, hoje)
    if doc.status not in (SD.EXTRAIDO, SD.VALIDADO):
        raise ErroDeDocumento("Este documento não está em validação.")
    if doc.mascarado_em is not None:
        raise ErroDeDocumento("A folha já teve os dados pessoais mascarados; os campos não podem mais ser alterados.")
    novo = None if nao_consta else normalizar_digitado(campo.tipo_dado, digitado or "")
    anterior = campo.valor
    if novo is None:
        acao = "nao_consta"
    elif novo == campo.valor_original:
        acao = "confirmado"
    else:
        acao = "corrigido"
    campo.valor = novo
    campo.validado_por = usuario.id
    campo.validado_em = agora_utc()
    detalhes = {"campo": campo.campo, "rotulo": campo.rotulo, "acao": acao}
    if not campo.pessoal:  # dado pessoal não vai para o log
        detalhes.update({"de": anterior, "para": novo})
    eventos.registrar(db, "CAMPO_VALIDADO", usuario=usuario, entidade="documento", entidade_id=doc.id, detalhes=detalhes, ip=ip)
    pipeline.atualizar_status_do_documento(doc)
    db.commit()
    return acao


def mascarar_folha(db: Session, doc: Documento, usuario: Usuario | None, hoje: date, ip: str | None = None) -> int:
    """Conclui o vínculo empregado → posto e mascara os dados pessoais da folha.

    Depois disto o sistema só guarda, de cada empregado, as iniciais, a função, a remuneração,
    a jornada, a escala e o posto. É irreversível (o arquivo bruto, cifrado, continua guardado
    até a exclusão automática). Devolve quantos empregados foram mascarados."""
    if doc.tipo is not TipoDocumento.FOLHA:
        raise ErroDeDocumento("Só a folha de pagamento tem dados pessoais a mascarar.")
    if doc.mascarado_em is not None:
        raise ErroDeDocumento("Os dados pessoais desta folha já foram mascarados.")
    if doc.status is not SD.VALIDADO:
        raise ErroDeDocumento("Valide todos os campos da folha (inclusive o posto de cada empregado) antes de mascarar.")
    if usuario is not None:
        _exigir_etapa_de_documentos(db, doc.caso, hoje)

    pessoais = [c for c in doc.campos if c.pessoal]
    nomes = sorted({v for c in pessoais for v in (c.valor, c.valor_original) if v})
    for campo in doc.campos:
        campo.trecho_origem = retirar_nomes(campo.trecho_origem, nomes)
    for campo in pessoais:
        campo.valor = mascarar_nome(campo.valor) if campo.valor else None
        campo.valor_original = mascarar_nome(campo.valor_original) if campo.valor_original else None

    if doc.extraido_json:
        dados = SCHEMAS[doc.tipo].model_validate(doc.extraido_json)
        for plano in achatar(dados):
            plano.campo.trecho_origem = retirar_nomes(plano.campo.trecho_origem, nomes)
            if plano.campo.PESSOAL and plano.campo.valor:
                plano.campo.valor = mascarar_nome(plano.campo.valor)
        doc.extraido_json = dados.model_dump(mode="json")

    doc.mascarado_em = agora_utc()
    eventos.registrar(
        db,
        "FOLHA_MASCARADA",
        usuario=usuario,
        entidade="documento",
        entidade_id=doc.id,
        detalhes={"empregados": len(pessoais)},
        ip=ip,
    )
    db.commit()
    return len(pessoais)


# ------------------------------------------------------------------ indicadores e conclusão


@dataclass(frozen=True)
class Indicadores:
    """Números do critério de aceite da Fase 3, sobre os campos extraídos pela IA."""

    campos: int
    aceitos: int  # confiança ≥ 0,85, com valor e com o trecho de origem localizado
    pendentes: int  # ainda esperam uma pessoa
    validados: int  # confirmados, corrigidos ou declarados ausentes por uma pessoa

    @property
    def percentual_aceito(self) -> Decimal | None:
        if not self.campos:
            return None
        return (Decimal(self.aceitos) * 100 / Decimal(self.campos)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def indicadores(documentos: list[Documento]) -> Indicadores:
    campos = [c for d in documentos for c in d.campos]
    return Indicadores(
        campos=len(campos),
        aceitos=sum(1 for c in campos if c.aceito_automaticamente),
        pendentes=sum(1 for c in campos if c.pendente),
        validados=sum(1 for c in campos if c.validado),
    )


def pendencias_do_caso(caso: Caso) -> list[str]:
    """O que ainda impede concluir a validação e seguir para o cálculo. Lista vazia = liberado."""
    docs = caso.documentos
    if not docs:
        return ["Nenhum documento foi enviado."]
    faltas = []

    def contar(condicao) -> int:
        return sum(1 for d in docs if condicao(d))

    if n := contar(lambda d: d.status.em_andamento):
        faltas.append(f"{n} documento(s) ainda em processamento.")
    if n := contar(lambda d: d.status is SD.AGUARDANDO_TIPO):
        faltas.append(f"{n} documento(s) aguardando a confirmação do tipo.")
    if n := contar(lambda d: d.status is SD.FALHOU):
        faltas.append(f"{n} documento(s) com falha: reprocesse, preencha à mão ou remova.")
    if n := sum(1 for d in docs for c in d.campos if c.pendente):
        faltas.append(f"{n} campo(s) aguardando validação.")
    if n := contar(lambda d: d.tipo is TipoDocumento.FOLHA and d.status is SD.VALIDADO and d.mascarado_em is None):
        faltas.append(f"{n} folha(s) de pagamento com dados pessoais ainda não mascarados.")
    return faltas


def concluir_validacao(db: Session, caso: Caso, usuario: Usuario, hoje: date, ip: str | None = None) -> None:
    """VALIDACAO_CAMPOS → CALCULANDO, só quando não resta pendência."""
    if caso.status is not S.VALIDACAO_CAMPOS:
        raise ErroDeDocumento("O caso não está na etapa de validação de campos.")
    faltas = pendencias_do_caso(caso)
    if faltas:
        raise ErroDeDocumento("A validação não pode ser concluída: " + " ".join(faltas))
    mudar_status(db, caso, S.CALCULANDO, usuario, hoje, ip)

