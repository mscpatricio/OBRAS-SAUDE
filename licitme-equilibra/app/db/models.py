"""Modelo de dados do EQUILIBRA·IA (seção 4 do roteiro).

Diferenças deliberadas em relação à lista do roteiro, todas aditivas:
- `usuarios`: necessária para autenticação por perfil e para `analista_id`.
- `contratos.data_prevista_prorrogacao`: entrada exigida pela regra 2.7 (data-limite).
- `orgaos`: cadastro único de órgãos contratantes, identificados pelo CNPJ. Contratos e
  impedimentos apontam para ele (`orgao_id`), e é por esse vínculo que a checagem de conflito
  de interesse compara — não por texto digitado.
- `contratos.unidade`: unidade do órgão (texto livre), para órgãos que dividem um CNPJ.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    event,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, validates

from app.db.tipos import DecimalExato
from app.dominio import enums as e
from app.dominio.validadores import chave_orgao, limpar_cnpj


def agora_utc() -> datetime:
    return datetime.now(UTC)


def _enum(tipo: type) -> Enum:
    """Enum guardado como VARCHAR com o *valor* do membro — portátil entre SQLite e
    PostgreSQL e sem `ALTER TYPE` quando um valor novo for acrescentado."""
    return Enum(tipo, native_enum=False, length=40, values_callable=lambda t: [m.value for m in t])


def _dinheiro() -> DecimalExato:
    return DecimalExato(16, 2)


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


# ---------------------------------------------------------------- equipe e auditoria


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    senha_hash: Mapped[str] = mapped_column(String(255))
    perfil: Mapped[e.Perfil] = mapped_column(_enum(e.Perfil))
    # CRC/Corecon — exigido na aprovação do dossiê (regra inegociável 3)
    registro_profissional: Mapped[str | None] = mapped_column(String(60))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)

    @validates("email")
    def _normalizar_email(self, _campo: str, valor: str) -> str:
        return valor.strip().lower()


class Evento(Base):
    """Log de auditoria: quem fez o quê e quando. Somente inserção."""

    __tablename__ = "eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    acao: Mapped[str] = mapped_column(String(60), index=True)
    entidade: Mapped[str | None] = mapped_column(String(40))
    entidade_id: Mapped[int | None] = mapped_column(Integer)
    detalhes_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    ip: Mapped[str | None] = mapped_column(String(45))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc, index=True)

    usuario: Mapped[Usuario | None] = relationship()


@event.listens_for(Evento, "before_update")
@event.listens_for(Evento, "before_delete")
def _evento_imutavel(*_args) -> None:
    raise RuntimeError("O log de eventos é imutável: não pode ser alterado nem excluído.")


class Orgao(Base):
    """Órgão ou entidade contratante. A identidade é o CNPJ."""

    __tablename__ = "orgaos"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(200))
    nome_chave: Mapped[str] = mapped_column(String(200), unique=True)
    sigla: Mapped[str | None] = mapped_column(String(30))
    # Nulo só em órgãos vindos da migração 0002 (cadastros anteriores, feitos por nome);
    # as telas exigem CNPJ em todo cadastro novo e em toda edição.
    cnpj: Mapped[str | None] = mapped_column(String(14), unique=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)

    @validates("nome")
    def _atualizar_chave(self, _campo: str, valor: str) -> str:
        self.nome_chave = chave_orgao(valor)
        return valor.strip()

    @validates("cnpj")
    def _limpar_cnpj(self, _campo: str, valor: str | None) -> str | None:
        return limpar_cnpj(valor) if valor else None

    @property
    def rotulo(self) -> str:
        return f"{self.sigla} — {self.nome}" if self.sigla else self.nome


class Impedimento(Base):
    """Conflito de interesse: vínculo de um membro da equipe com um órgão."""

    __tablename__ = "impedimentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    membro_equipe: Mapped[str] = mapped_column(String(120))
    orgao_id: Mapped[int] = mapped_column(ForeignKey("orgaos.id"), index=True)
    motivo: Mapped[str] = mapped_column(Text)
    inicio: Mapped[date] = mapped_column(Date)
    fim: Mapped[date | None] = mapped_column(Date)  # nulo = por prazo indeterminado
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)

    orgao: Mapped[Orgao] = relationship()

    def ativo_em(self, dia: date) -> bool:
        return self.inicio <= dia and (self.fim is None or self.fim >= dia)


# ---------------------------------------------------------------- clientes e contratos


class Cliente(Base):
    __tablename__ = "clientes"

    id: Mapped[int] = mapped_column(primary_key=True)
    razao_social: Mapped[str] = mapped_column(String(200))
    cnpj: Mapped[str] = mapped_column(String(14), unique=True)  # sem máscara
    porte: Mapped[e.Porte | None] = mapped_column(_enum(e.Porte))
    contato: Mapped[str | None] = mapped_column(String(120))
    whatsapp: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(254))
    regime_tributario: Mapped[e.RegimeTributario | None] = mapped_column(_enum(e.RegimeTributario))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)

    contratos: Mapped[list[Contrato]] = relationship(back_populates="cliente", order_by="Contrato.fim_vigencia")
    casos: Mapped[list[Caso]] = relationship(back_populates="cliente", order_by="Caso.criado_em.desc()")

    @validates("cnpj")
    def _limpar_cnpj(self, _campo: str, valor: str) -> str:
        return limpar_cnpj(valor)


class Contrato(Base):
    __tablename__ = "contratos"
    __table_args__ = (UniqueConstraint("cliente_id", "orgao_id", "numero"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("clientes.id"), index=True)
    orgao_id: Mapped[int] = mapped_column(ForeignKey("orgaos.id"), index=True)
    unidade: Mapped[str | None] = mapped_column(String(200))
    esfera: Mapped[e.Esfera] = mapped_column(_enum(e.Esfera))
    numero: Mapped[str] = mapped_column(String(60))
    processo: Mapped[str | None] = mapped_column(String(80))
    objeto: Mapped[str] = mapped_column(Text)
    categoria: Mapped[e.CategoriaContrato] = mapped_column(_enum(e.CategoriaContrato))
    valor_mensal: Mapped[Decimal | None] = mapped_column(_dinheiro())
    valor_global: Mapped[Decimal | None] = mapped_column(_dinheiro())
    data_assinatura: Mapped[date | None] = mapped_column(Date)
    data_orcamento: Mapped[date | None] = mapped_column(Date)
    inicio_vigencia: Mapped[date] = mapped_column(Date)
    fim_vigencia: Mapped[date] = mapped_column(Date)
    prorrogavel: Mapped[bool] = mapped_column(Boolean, default=False)
    data_prevista_prorrogacao: Mapped[date | None] = mapped_column(Date)
    indice_reajuste: Mapped[e.NomeIndice | None] = mapped_column(_enum(e.NomeIndice))
    data_base_cct: Mapped[date | None] = mapped_column(Date)
    sindicato_laboral: Mapped[str | None] = mapped_column(String(200))
    id_pncp: Mapped[str | None] = mapped_column(String(80), index=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)

    cliente: Mapped[Cliente] = relationship(back_populates="contratos")
    orgao: Mapped[Orgao] = relationship()
    postos: Mapped[list[Posto]] = relationship(
        back_populates="contrato", cascade="all, delete-orphan", order_by="Posto.id"
    )
    casos: Mapped[list[Caso]] = relationship(back_populates="contrato", order_by="Caso.criado_em.desc()")


class Posto(Base):
    __tablename__ = "postos"

    id: Mapped[int] = mapped_column(primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("contratos.id"), index=True)
    funcao: Mapped[str] = mapped_column(String(120))
    cbo: Mapped[str | None] = mapped_column(String(10))
    quantidade: Mapped[int] = mapped_column(Integer)
    jornada_semanal: Mapped[Decimal] = mapped_column(DecimalExato(6, 2))
    escala: Mapped[e.Escala] = mapped_column(_enum(e.Escala))
    dias_cobertura_semana: Mapped[int] = mapped_column(Integer)
    horas_cobertura_semana: Mapped[Decimal] = mapped_column(DecimalExato(6, 2))
    salario_base: Mapped[Decimal] = mapped_column(_dinheiro())
    adicionais_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)

    contrato: Mapped[Contrato] = relationship(back_populates="postos")


# ---------------------------------------------------------------- casos e produção


class Caso(Base):
    __tablename__ = "casos"

    id: Mapped[int] = mapped_column(primary_key=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("clientes.id"), index=True)
    # Nulo nos produtos de carteira (P1 e P6), que cobrem todos os contratos do cliente
    contrato_id: Mapped[int | None] = mapped_column(ForeignKey("contratos.id"), index=True)
    produto: Mapped[e.Produto] = mapped_column(_enum(e.Produto))
    status: Mapped[e.StatusCaso] = mapped_column(_enum(e.StatusCaso), default=e.StatusCaso.RASCUNHO, index=True)
    analista_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    data_limite_protocolo: Mapped[date | None] = mapped_column(Date, index=True)
    valor_pedido_mensal: Mapped[Decimal | None] = mapped_column(_dinheiro())
    valor_pedido_anual: Mapped[Decimal | None] = mapped_column(_dinheiro())
    valor_concedido_mensal: Mapped[Decimal | None] = mapped_column(_dinheiro())
    data_aditivo: Mapped[date | None] = mapped_column(Date)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)

    cliente: Mapped[Cliente] = relationship(back_populates="casos")
    contrato: Mapped[Contrato | None] = relationship(back_populates="casos")
    analista: Mapped[Usuario | None] = relationship()
    aprovacoes: Mapped[list[Aprovacao]] = relationship(back_populates="caso")


class Documento(Base):
    __tablename__ = "documentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("casos.id"), index=True)
    tipo: Mapped[e.TipoDocumento | None] = mapped_column(_enum(e.TipoDocumento))
    arquivo_cifrado: Mapped[bytes | None] = mapped_column(LargeBinary)  # Fernet; nulo após a exclusão LGPD
    hash_sha256: Mapped[str] = mapped_column(String(64))
    paginas: Mapped[int | None] = mapped_column(Integer)
    ocr: Mapped[bool] = mapped_column(Boolean, default=False)
    extraido_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    confianca: Mapped[float | None] = mapped_column(Float)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)


class CampoExtraido(Base):
    __tablename__ = "campos_extraidos"

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_id: Mapped[int] = mapped_column(ForeignKey("documentos.id"), index=True)
    campo: Mapped[str] = mapped_column(String(120))
    valor: Mapped[str | None] = mapped_column(Text)
    pagina: Mapped[int | None] = mapped_column(Integer)
    trecho_origem: Mapped[str | None] = mapped_column(String(200))
    confianca: Mapped[float] = mapped_column(Float, default=0.0)
    validado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))


class Calculo(Base):
    __tablename__ = "calculos"

    id: Mapped[int] = mapped_column(primary_key=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("casos.id"), index=True)
    modulo: Mapped[str] = mapped_column(String(60))
    entrada_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    saida_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    versao_motor: Mapped[str] = mapped_column(String(20))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)


class Texto(Base):
    __tablename__ = "textos"

    id: Mapped[int] = mapped_column(primary_key=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("casos.id"), index=True)
    tipo: Mapped[e.TipoTexto] = mapped_column(_enum(e.TipoTexto))
    conteudo_md: Mapped[str] = mapped_column(Text)
    modelo_ia: Mapped[str | None] = mapped_column(String(60))
    prompt_hash: Mapped[str | None] = mapped_column(String(64))
    versao: Mapped[int] = mapped_column(Integer, default=1)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)


class Auditoria(Base):
    __tablename__ = "auditorias"

    id: Mapped[int] = mapped_column(primary_key=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("casos.id"), index=True)
    tipo: Mapped[e.TipoAuditoria] = mapped_column(_enum(e.TipoAuditoria))
    resultado: Mapped[e.ResultadoAuditoria] = mapped_column(_enum(e.ResultadoAuditoria))
    achados_json: Mapped[list[Any] | None] = mapped_column(JSON)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)


class Aprovacao(Base):
    """Revisão humana obrigatória (regra inegociável 3)."""

    __tablename__ = "aprovacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("casos.id"), index=True)
    analista_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    registro_profissional: Mapped[str] = mapped_column(String(60))
    decisao: Mapped[e.DecisaoAprovacao] = mapped_column(_enum(e.DecisaoAprovacao))
    observacao: Mapped[str | None] = mapped_column(Text)
    data_hora: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)

    caso: Mapped[Caso] = relationship(back_populates="aprovacoes")
    analista: Mapped[Usuario] = relationship()


class Entrega(Base):
    __tablename__ = "entregas"

    id: Mapped[int] = mapped_column(primary_key=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("casos.id"), index=True)
    arquivos_json: Mapped[list[Any]] = mapped_column(JSON)
    enviado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    canal: Mapped[str | None] = mapped_column(String(40))


class Cobranca(Base):
    __tablename__ = "cobrancas"

    id: Mapped[int] = mapped_column(primary_key=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("casos.id"), index=True)
    tipo: Mapped[e.TipoCobranca] = mapped_column(_enum(e.TipoCobranca))
    base_calculo: Mapped[Decimal | None] = mapped_column(_dinheiro())
    percentual: Mapped[Decimal | None] = mapped_column(DecimalExato(9, 6))
    valor: Mapped[Decimal] = mapped_column(_dinheiro())
    parcelas: Mapped[int] = mapped_column(Integer, default=1)
    vencimentos_json: Mapped[list[Any] | None] = mapped_column(JSON)
    status: Mapped[e.StatusCobranca] = mapped_column(_enum(e.StatusCobranca), default=e.StatusCobranca.PENDENTE)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)


# ---------------------------------------------------------------- base curada (M8)


class Norma(Base):
    __tablename__ = "normas"

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(60), unique=True)
    dispositivo: Mapped[str] = mapped_column(String(200))
    texto_resumo: Mapped[str] = mapped_column(Text)
    url_oficial: Mapped[str] = mapped_column(String(500))
    vigente_desde: Mapped[date] = mapped_column(Date)
    vigente_ate: Mapped[date | None] = mapped_column(Date)
    tags: Mapped[list[Any] | None] = mapped_column(JSON)
    fonte: Mapped[str] = mapped_column(String(500))
    conferido_em: Mapped[date | None] = mapped_column(Date)  # nulo = ainda não pode ser usada


class Indice(Base):
    __tablename__ = "indices"
    __table_args__ = (UniqueConstraint("nome", "competencia"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[e.NomeIndice] = mapped_column(_enum(e.NomeIndice))
    competencia: Mapped[date] = mapped_column(Date)  # primeiro dia do mês de referência
    valor_numero_indice: Mapped[Decimal] = mapped_column(DecimalExato(20, 8))
    fonte: Mapped[str] = mapped_column(String(500))
    conferido_em: Mapped[date | None] = mapped_column(Date)


class Cct(Base):
    __tablename__ = "ccts"

    id: Mapped[int] = mapped_column(primary_key=True)
    sindicato_laboral: Mapped[str] = mapped_column(String(200))
    sindicato_patronal: Mapped[str | None] = mapped_column(String(200))
    uf: Mapped[str] = mapped_column(String(2))
    municipio: Mapped[str | None] = mapped_column(String(120))
    categoria: Mapped[str] = mapped_column(String(120))
    data_base: Mapped[date] = mapped_column(Date)
    vigencia_inicio: Mapped[date] = mapped_column(Date)
    vigencia_fim: Mapped[date] = mapped_column(Date)
    pisos_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    beneficios_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    arquivo: Mapped[str | None] = mapped_column(String(500))
    registro_mediador: Mapped[str | None] = mapped_column(String(60))
    fonte: Mapped[str] = mapped_column(String(500))
    conferido_em: Mapped[date | None] = mapped_column(Date)


class AliquotaTributaria(Base):
    __tablename__ = "aliquotas_tributarias"

    id: Mapped[int] = mapped_column(primary_key=True)
    tributo: Mapped[e.Tributo] = mapped_column(_enum(e.Tributo))
    ano: Mapped[int] = mapped_column(Integer)
    aliquota: Mapped[Decimal] = mapped_column(DecimalExato(9, 6))
    municipio: Mapped[str | None] = mapped_column(String(120))
    observacao: Mapped[str | None] = mapped_column(Text)
    fonte: Mapped[str] = mapped_column(String(500))
    conferido_em: Mapped[date | None] = mapped_column(Date)
