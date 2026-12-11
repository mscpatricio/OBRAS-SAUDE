"""Modelo de dados do EQUILIBRA·IA (seção 4 do roteiro).

Diferenças deliberadas em relação à lista do roteiro, todas aditivas:
- `usuarios`: necessária para autenticação por perfil e para `analista_id`.
- `contratos.data_prevista_prorrogacao`: entrada exigida pela regra 2.7 (data-limite).
- `orgaos`: cadastro único de órgãos contratantes, identificados pelo CNPJ. Contratos e
  impedimentos apontam para ele (`orgao_id`), e é por esse vínculo que a checagem de conflito
  de interesse compara — não por texto digitado.
- `contratos.unidade`: unidade do órgão (texto livre), para órgãos que dividem um CNPJ.
- `casos.termo_*`: termo de confidencialidade do cliente, exigido antes do upload (LGPD).
- `casos.encerrado_em`: marca o início dos 12 meses até a exclusão dos documentos brutos.
- `documentos`: nome, formato, tamanho, situação do processamento, quem enviou, texto lido
  (cifrado) e data do mascaramento dos dados pessoais.
- `campos_extraidos`: rótulo, grupo, formato do valor, valor original da IA (preservado quando
  o analista corrige), conferência do trecho de origem e marca de dado pessoal.
- Fase 4: `casos.chance_estimada` e `casos.tarefa*` (trabalho de IA em segundo plano);
  `calculos.autor_id` e `textos.autor_id`; `auditorias.referencia_json` (o que foi auditado);
  `entregas.pacote_cifrado`, `aprovacao_id` e `criado_em`; `normas.conferido_por_id`.
- Fase 5: `orgaos.monitorado_pncp` e `contratos_pncp` (radar); `prospects`, `estimativas` e
  `premissas_estimativa` (comercial e Raio-X); `casos.protocolado_em`, `protocolo_numero`,
  `decidido_em` e `retroativo_concedido` (acompanhamento); `honorarios` (condições de cobrança
  de cada caso); `cobrancas` passa a pertencer ao cliente, com caso opcional (a mensalidade
  é da Gestão Contínua, não de um caso); `gestoes_continuas`, `relatorios_mensais`, `alertas`;
  `usuarios.whatsapp`; `indices.conferido_por_id` e `ccts.conferido_por_id`.
- Fase 6: `aliquotas_tributarias.conferido_por_id`; `faixas_jornada` (jornada máxima e dias de
  trabalho por semana de cada período) e `parametros_legais` (promulgação, carência dos
  terceirizados, limite de horas extras, prazo de decisão do pedido tributário) — os
  parâmetros que o roteiro manda vir da base curada e que não tinham tabela.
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
from sqlalchemy.orm import DeclarativeBase, Mapped, deferred, mapped_column, relationship, validates

from app.db.tipos import DecimalExato
from app.dominio import enums as e
from app.dominio.validadores import chave_orgao, limpar_cnpj


# Abaixo disto o campo extraído vai para a tela "Validação de campos" (roteiro, M1.5)
LIMIAR_CONFIANCA = 0.85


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
    whatsapp: Mapped[str | None] = mapped_column(String(30))  # destino dos alertas (Fase 5)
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
    # Radar: os contratos deste órgão são baixados do PNCP pela rotina diária
    monitorado_pncp: Mapped[bool] = mapped_column(Boolean, default=False)
    pncp_sincronizado_ate: Mapped[date | None] = mapped_column(Date)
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
    # Acompanhamento depois da entrega (Fase 5)
    protocolado_em: Mapped[date | None] = mapped_column(Date)
    protocolo_numero: Mapped[str | None] = mapped_column(String(80))
    decidido_em: Mapped[date | None] = mapped_column(Date)
    retroativo_concedido: Mapped[Decimal | None] = mapped_column(_dinheiro())
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)
    # Termo de confidencialidade do cliente: sem ele o caso não recebe documentos (LGPD)
    termo_referencia: Mapped[str | None] = mapped_column(String(200))
    termo_assinado_em: Mapped[date | None] = mapped_column(Date)
    termo_registrado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    termo_registrado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    # Preenchido ao chegar a um status final; 12 meses depois os documentos brutos são excluídos
    encerrado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    # Chance estimada de deferimento, informada pelo analista na aprovação: alta | media | baixa
    chance_estimada: Mapped[str | None] = mapped_column(String(10))
    # Trabalho de IA em segundo plano (Fase 4): "redacao" ou "auditoria"; nulo = nada rodando
    tarefa: Mapped[str | None] = mapped_column(String(20))
    tarefa_iniciada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    tarefa_erro: Mapped[str | None] = mapped_column(Text)

    cliente: Mapped[Cliente] = relationship(back_populates="casos")
    contrato: Mapped[Contrato | None] = relationship(back_populates="casos")
    analista: Mapped[Usuario | None] = relationship(foreign_keys=[analista_id])
    termo_registrado_por: Mapped[Usuario | None] = relationship(foreign_keys=[termo_registrado_por_id])
    aprovacoes: Mapped[list[Aprovacao]] = relationship(back_populates="caso")
    documentos: Mapped[list[Documento]] = relationship(back_populates="caso", order_by="Documento.id")
    honorarios: Mapped[Honorarios | None] = relationship(back_populates="caso", uselist=False)
    cobrancas: Mapped[list[Cobranca]] = relationship(back_populates="caso", order_by="Cobranca.id")

    @property
    def termo_registrado(self) -> bool:
        return self.termo_registrado_em is not None


class Documento(Base):
    __tablename__ = "documentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("casos.id"), index=True)
    tipo: Mapped[e.TipoDocumento | None] = mapped_column(_enum(e.TipoDocumento))
    # Confiança da classificação pela IA; nula quando o tipo foi definido por uma pessoa
    tipo_confianca: Mapped[float | None] = mapped_column(Float)
    nome_arquivo: Mapped[str] = mapped_column(String(255))
    formato: Mapped[str] = mapped_column(String(10))  # pdf | png | jpeg
    tamanho_bytes: Mapped[int] = mapped_column(Integer)
    # Fernet; nulo após a exclusão LGPD. `deferred`: só é lido do banco quando alguém pede.
    arquivo_cifrado: Mapped[bytes | None] = deferred(mapped_column(LargeBinary))
    # Texto lido de cada página (lista JSON, cifrada com Fernet), já sem CPF
    texto_cifrado: Mapped[bytes | None] = deferred(mapped_column(LargeBinary))
    hash_sha256: Mapped[str] = mapped_column(String(64))
    paginas: Mapped[int | None] = mapped_column(Integer)
    ocr: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[e.StatusDocumento] = mapped_column(
        _enum(e.StatusDocumento), default=e.StatusDocumento.NA_FILA, index=True
    )
    erro: Mapped[str | None] = mapped_column(Text)
    extraido_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    confianca: Mapped[float | None] = mapped_column(Float)
    modelo_ia: Mapped[str | None] = mapped_column(String(60))
    enviado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    processamento_iniciado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Folha: quando nome e CPF foram mascarados (depois do vínculo empregado → posto)
    mascarado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    excluido_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # exclusão LGPD do bruto
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)

    caso: Mapped[Caso] = relationship(back_populates="documentos")
    enviado_por: Mapped[Usuario | None] = relationship()
    campos: Mapped[list[CampoExtraido]] = relationship(
        back_populates="documento", order_by="CampoExtraido.ordem", cascade="all, delete-orphan"
    )

    __table_args__ = (UniqueConstraint("caso_id", "hash_sha256"),)


class CampoExtraido(Base):
    __tablename__ = "campos_extraidos"

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_id: Mapped[int] = mapped_column(ForeignKey("documentos.id"), index=True)
    campo: Mapped[str] = mapped_column(String(120))  # caminho no schema: "postos[0].itens[2].valor"
    grupo: Mapped[str] = mapped_column(String(160), default="")  # seção na tela: "Posto 1"
    rotulo: Mapped[str] = mapped_column(String(200))
    tipo_dado: Mapped[e.TipoDado] = mapped_column(_enum(e.TipoDado), default=e.TipoDado.TEXTO)
    ordem: Mapped[int] = mapped_column(Integer, default=0)
    valor: Mapped[str | None] = mapped_column(Text)  # valor vigente (o da IA ou o corrigido)
    valor_original: Mapped[str | None] = mapped_column(Text)  # o que a IA extraiu
    pagina: Mapped[int | None] = mapped_column(Integer)
    trecho_origem: Mapped[str | None] = mapped_column(String(200))
    # O trecho citado foi encontrado, pelo Python, na página citada do documento
    trecho_conferido: Mapped[bool] = mapped_column(Boolean, default=False)
    confianca: Mapped[float] = mapped_column(Float, default=0.0)
    pessoal: Mapped[bool] = mapped_column(Boolean, default=False)  # dado pessoal (LGPD)
    validado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    validado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    documento: Mapped[Documento] = relationship(back_populates="campos")
    validador: Mapped[Usuario | None] = relationship()

    @property
    def validado(self) -> bool:
        return self.validado_por is not None

    @property
    def aceito_automaticamente(self) -> bool:
        """Confiança ≥ 0,85, com valor e com o trecho de origem localizado no documento."""
        return self.valor_original is not None and self.trecho_conferido and self.confianca >= LIMIAR_CONFIANCA

    @property
    def pendente(self) -> bool:
        """Precisa de uma pessoa: não foi aceito automaticamente nem validado."""
        return not self.validado and not self.aceito_automaticamente

    @property
    def corrigido(self) -> bool:
        return self.validado and self.valor != self.valor_original


class Calculo(Base):
    __tablename__ = "calculos"

    id: Mapped[int] = mapped_column(primary_key=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("casos.id"), index=True)
    modulo: Mapped[str] = mapped_column(String(60))
    entrada_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    saida_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    versao_motor: Mapped[str] = mapped_column(String(20))
    autor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)

    autor: Mapped[Usuario | None] = relationship()


class Texto(Base):
    __tablename__ = "textos"

    id: Mapped[int] = mapped_column(primary_key=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("casos.id"), index=True)
    tipo: Mapped[e.TipoTexto] = mapped_column(_enum(e.TipoTexto))
    conteudo_md: Mapped[str] = mapped_column(Text)
    modelo_ia: Mapped[str | None] = mapped_column(String(60))
    prompt_hash: Mapped[str | None] = mapped_column(String(64))
    versao: Mapped[int] = mapped_column(Integer, default=1)
    # Quem escreveu esta versão; nulo = a IA (ver `modelo_ia`)
    autor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)

    autor: Mapped[Usuario | None] = relationship()


class Auditoria(Base):
    __tablename__ = "auditorias"

    id: Mapped[int] = mapped_column(primary_key=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("casos.id"), index=True)
    tipo: Mapped[e.TipoAuditoria] = mapped_column(_enum(e.TipoAuditoria))
    resultado: Mapped[e.ResultadoAuditoria] = mapped_column(_enum(e.ResultadoAuditoria))
    achados_json: Mapped[list[Any] | None] = mapped_column(JSON)
    # O que foi auditado: {"calculo_id": n, "textos": {"nota_tecnica": id, ...}, "modelo_ia": ...}
    referencia_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)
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
    # O pacote final (zip), cifrado com Fernet. Não é apagado pela rotina LGPD: o dossiê fica.
    pacote_cifrado: Mapped[bytes | None] = deferred(mapped_column(LargeBinary))
    aprovacao_id: Mapped[int | None] = mapped_column(ForeignKey("aprovacoes.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)

    caso: Mapped[Caso] = relationship()
    aprovacao: Mapped[Aprovacao | None] = relationship()


class Honorarios(Base):
    """Condições de cobrança contratadas para um caso. Sem este registro, o êxito usa o
    padrão do roteiro (configuração) e não há parte fixa."""

    __tablename__ = "honorarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    caso_id: Mapped[int] = mapped_column(ForeignKey("casos.id"), unique=True)
    valor_fixo: Mapped[Decimal | None] = mapped_column(_dinheiro())
    percentual_exito: Mapped[Decimal] = mapped_column(DecimalExato(9, 6))
    parcelas_exito: Mapped[int] = mapped_column(Integer, default=3)
    # Comissões: quem trouxe o cliente e, se houver, o advogado parceiro (sobre o êxito)
    comercial_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    comissao_comercial_pct: Mapped[Decimal] = mapped_column(DecimalExato(9, 6))
    advogado_parceiro: Mapped[str | None] = mapped_column(String(120))
    comissao_advogado_pct: Mapped[Decimal] = mapped_column(DecimalExato(9, 6))
    atualizado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)

    caso: Mapped[Caso] = relationship(back_populates="honorarios")
    comercial: Mapped[Usuario | None] = relationship(foreign_keys=[comercial_id])


class GestaoContinua(Base):
    """Produto P6: acompanhamento mensal da carteira de um cliente. Enquanto vigente, a
    rotina diária vigia os contratos do cliente e a mensal gera relatório e mensalidade."""

    __tablename__ = "gestoes_continuas"

    id: Mapped[int] = mapped_column(primary_key=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("clientes.id"), index=True)
    analista_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    inicio: Mapped[date] = mapped_column(Date)
    fim: Mapped[date | None] = mapped_column(Date)  # nulo = por prazo indeterminado
    valor_mensalidade: Mapped[Decimal] = mapped_column(_dinheiro())
    dia_vencimento: Mapped[int] = mapped_column(Integer, default=10)
    comercial_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    comissao_comercial_pct: Mapped[Decimal] = mapped_column(DecimalExato(9, 6))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)

    cliente: Mapped[Cliente] = relationship()
    analista: Mapped[Usuario] = relationship(foreign_keys=[analista_id])
    comercial: Mapped[Usuario | None] = relationship(foreign_keys=[comercial_id])

    def vigente_em(self, dia: date) -> bool:
        return self.inicio <= dia and (self.fim is None or self.fim >= dia)


class Cobranca(Base):
    """Uma cobrança ao cliente. Parte fixa e êxito são de um caso; a mensalidade é da Gestão
    Contínua. As parcelas ficam em `vencimentos_json`:
    [{"numero": 1, "vencimento": "2027-03-01", "valor": "1234.56", "pago_em": null}, ...]"""

    __tablename__ = "cobrancas"
    __table_args__ = (UniqueConstraint("gestao_id", "competencia"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("clientes.id"), index=True)
    caso_id: Mapped[int | None] = mapped_column(ForeignKey("casos.id"), index=True)
    gestao_id: Mapped[int | None] = mapped_column(ForeignKey("gestoes_continuas.id"), index=True)
    competencia: Mapped[date | None] = mapped_column(Date)  # mensalidade: primeiro dia do mês
    tipo: Mapped[e.TipoCobranca] = mapped_column(_enum(e.TipoCobranca))
    base_calculo: Mapped[Decimal | None] = mapped_column(_dinheiro())
    percentual: Mapped[Decimal | None] = mapped_column(DecimalExato(9, 6))
    valor: Mapped[Decimal] = mapped_column(_dinheiro())
    parcelas: Mapped[int] = mapped_column(Integer, default=1)
    vencimentos_json: Mapped[list[Any] | None] = mapped_column(JSON)
    # Como o valor foi calculado (memória do cálculo de honorários), para conferência
    detalhes_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    status: Mapped[e.StatusCobranca] = mapped_column(_enum(e.StatusCobranca), default=e.StatusCobranca.PENDENTE)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)

    cliente: Mapped[Cliente] = relationship()
    caso: Mapped[Caso | None] = relationship(back_populates="cobrancas")
    gestao: Mapped[GestaoContinua | None] = relationship()


# ---------------------------------------------------------------- radar e comercial (Fase 5)


class ContratoPncp(Base):
    """Contrato publicado no PNCP, como veio da API de consulta. É cópia de dado público,
    guardada para a busca por fornecedor (a API só filtra por órgão e período)."""

    __tablename__ = "contratos_pncp"

    id: Mapped[int] = mapped_column(primary_key=True)
    numero_controle: Mapped[str] = mapped_column(String(80), unique=True)  # numeroControlePNCP
    orgao_cnpj: Mapped[str] = mapped_column(String(14), index=True)
    orgao_nome: Mapped[str] = mapped_column(String(300))
    esfera: Mapped[str | None] = mapped_column(String(1))  # F, E, M ou D, como no PNCP
    unidade_nome: Mapped[str | None] = mapped_column(String(300))
    uf: Mapped[str | None] = mapped_column(String(2))
    municipio: Mapped[str | None] = mapped_column(String(120))
    fornecedor_ni: Mapped[str] = mapped_column(String(20), index=True)  # CNPJ ou CPF, só dígitos
    fornecedor_nome: Mapped[str | None] = mapped_column(String(300))
    tipo_pessoa: Mapped[str | None] = mapped_column(String(2))
    numero: Mapped[str | None] = mapped_column(String(80))  # numeroContratoEmpenho
    ano: Mapped[int | None] = mapped_column(Integer)
    sequencial: Mapped[int | None] = mapped_column(Integer)
    processo: Mapped[str | None] = mapped_column(String(120))
    objeto: Mapped[str | None] = mapped_column(Text)
    tipo_contrato: Mapped[str | None] = mapped_column(String(80))
    categoria_processo: Mapped[str | None] = mapped_column(String(120))
    valor_inicial: Mapped[Decimal | None] = mapped_column(DecimalExato(18, 4))
    valor_global: Mapped[Decimal | None] = mapped_column(DecimalExato(18, 4))
    valor_parcela: Mapped[Decimal | None] = mapped_column(DecimalExato(18, 4))
    numero_parcelas: Mapped[int | None] = mapped_column(Integer)
    data_assinatura: Mapped[date | None] = mapped_column(Date)
    vigencia_inicio: Mapped[date | None] = mapped_column(Date)
    vigencia_fim: Mapped[date | None] = mapped_column(Date, index=True)
    publicado_em: Mapped[date | None] = mapped_column(Date)
    consultado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)


class Prospect(Base):
    """Empresa prospectada pelo comercial (CRM simples). Vira cliente no fechamento."""

    __tablename__ = "prospects"

    id: Mapped[int] = mapped_column(primary_key=True)
    cnpj: Mapped[str] = mapped_column(String(14), unique=True)
    razao_social: Mapped[str] = mapped_column(String(200))
    contato: Mapped[str | None] = mapped_column(String(120))
    whatsapp: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(254))
    etapa: Mapped[e.EtapaFunil] = mapped_column(_enum(e.EtapaFunil), default=e.EtapaFunil.PROSPECTADO, index=True)
    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    observacoes: Mapped[str | None] = mapped_column(Text)
    raio_x_enviado_em: Mapped[date | None] = mapped_column(Date)
    proposta_enviada_em: Mapped[date | None] = mapped_column(Date)
    encerrado_em: Mapped[date | None] = mapped_column(Date)  # fechamento ou perda
    motivo_perda: Mapped[str | None] = mapped_column(String(300))
    cliente_id: Mapped[int | None] = mapped_column(ForeignKey("clientes.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)

    responsavel: Mapped[Usuario | None] = relationship()
    cliente: Mapped[Cliente | None] = relationship()
    estimativas: Mapped[list[Estimativa]] = relationship(back_populates="prospect", order_by="Estimativa.id.desc()")

    @validates("cnpj")
    def _limpar_cnpj(self, _campo: str, valor: str) -> str:
        return limpar_cnpj(valor)


class PremissaEstimativa(Base):
    """Premissa do Raio-X em três cenários. Não é parâmetro legal: é a estimativa que a
    LICITME assume antes de ver os documentos, com a justificativa de quem a definiu."""

    __tablename__ = "premissas_estimativa"

    id: Mapped[int] = mapped_column(primary_key=True)
    chave: Mapped[str] = mapped_column(String(40), unique=True)
    minimo: Mapped[Decimal] = mapped_column(DecimalExato(12, 4))
    provavel: Mapped[Decimal] = mapped_column(DecimalExato(12, 4))
    maximo: Mapped[Decimal] = mapped_column(DecimalExato(12, 4))
    justificativa: Mapped[str] = mapped_column(Text)
    atualizado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)

    atualizado_por: Mapped[Usuario | None] = relationship()


class Estimativa(Base):
    """Estimativa do Raio-X (regra 2.8) de um contrato visto no radar: entrada, resultado e
    versão do motor, para o one-pager poder ser emitido de novo igual."""

    __tablename__ = "estimativas"

    id: Mapped[int] = mapped_column(primary_key=True)
    prospect_id: Mapped[int | None] = mapped_column(ForeignKey("prospects.id"), index=True)
    contrato_pncp_id: Mapped[int | None] = mapped_column(ForeignKey("contratos_pncp.id"))
    entrada_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    saida_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    versao_motor: Mapped[str] = mapped_column(String(20))
    autor_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)

    prospect: Mapped[Prospect | None] = relationship(back_populates="estimativas")
    contrato_pncp: Mapped[ContratoPncp | None] = relationship()
    autor: Mapped[Usuario | None] = relationship()


# ---------------------------------------------------------------- gestão contínua (Fase 5)


class RelatorioMensal(Base):
    """Relatório mensal da carteira (produto P6): a fotografia dos dados no dia da geração.
    O PDF é montado a partir dela, então o relatório de um mês antigo não muda."""

    __tablename__ = "relatorios_mensais"
    __table_args__ = (UniqueConstraint("cliente_id", "competencia"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("clientes.id"), index=True)
    competencia: Mapped[date] = mapped_column(Date)  # primeiro dia do mês
    dados_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    gerado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc)

    cliente: Mapped[Cliente] = relationship()


class Alerta(Base):
    """Aviso ao analista responsável. `chave` impede o mesmo aviso duas vezes."""

    __tablename__ = "alertas"

    id: Mapped[int] = mapped_column(primary_key=True)
    chave: Mapped[str] = mapped_column(String(120), unique=True)
    tipo: Mapped[e.TipoAlerta] = mapped_column(_enum(e.TipoAlerta), index=True)
    cliente_id: Mapped[int | None] = mapped_column(ForeignKey("clientes.id"), index=True)
    contrato_id: Mapped[int | None] = mapped_column(ForeignKey("contratos.id"))
    caso_id: Mapped[int | None] = mapped_column(ForeignKey("casos.id"))
    destinatario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    assunto: Mapped[str] = mapped_column(String(200))
    mensagem: Mapped[str] = mapped_column(Text)
    status: Mapped[e.StatusAlerta] = mapped_column(_enum(e.StatusAlerta), default=e.StatusAlerta.REGISTRADO)
    canais: Mapped[str | None] = mapped_column(String(60))  # por onde saiu: "email, whatsapp"
    erro: Mapped[str | None] = mapped_column(Text)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora_utc, index=True)

    cliente: Mapped[Cliente | None] = relationship()
    contrato: Mapped[Contrato | None] = relationship()
    caso: Mapped[Caso | None] = relationship()
    destinatario: Mapped[Usuario | None] = relationship()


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
    conferido_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))

    conferido_por: Mapped[Usuario | None] = relationship()

    def vigente_em(self, dia: date) -> bool:
        return self.vigente_desde <= dia and (self.vigente_ate is None or self.vigente_ate >= dia)

    def utilizavel_em(self, dia: date) -> bool:
        """Só entra na lista do redator a norma conferida por uma pessoa e em vigor."""
        return self.conferido_em is not None and self.vigente_em(dia)


class Indice(Base):
    __tablename__ = "indices"
    __table_args__ = (UniqueConstraint("nome", "competencia"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[e.NomeIndice] = mapped_column(_enum(e.NomeIndice))
    competencia: Mapped[date] = mapped_column(Date)  # primeiro dia do mês de referência
    valor_numero_indice: Mapped[Decimal] = mapped_column(DecimalExato(20, 8))
    fonte: Mapped[str] = mapped_column(String(500))
    conferido_em: Mapped[date | None] = mapped_column(Date)
    conferido_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))

    conferido_por: Mapped[Usuario | None] = relationship()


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
    conferido_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))

    conferido_por: Mapped[Usuario | None] = relationship()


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
    conferido_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))

    conferido_por: Mapped[Usuario | None] = relationship()


class FaixaJornada(Base):
    """Regime de jornada que vale a partir de uma data (regra 2.3). A faixa anterior à
    mudança também é cadastrada, para que um cálculo com data antiga não aponte impacto."""

    __tablename__ = "faixas_jornada"

    id: Mapped[int] = mapped_column(primary_key=True)
    vigente_desde: Mapped[date] = mapped_column(Date, unique=True)
    jornada_maxima_semanal: Mapped[Decimal] = mapped_column(DecimalExato(6, 2))  # horas
    dias_trabalho_semana: Mapped[Decimal] = mapped_column(DecimalExato(4, 2))
    fonte: Mapped[str] = mapped_column(String(500))
    conferido_em: Mapped[date | None] = mapped_column(Date)
    conferido_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))

    conferido_por: Mapped[Usuario | None] = relationship()


class ParametroLegal(Base):
    """Um parâmetro legal avulso (um por chave): número ou data, com fonte e conferência."""

    __tablename__ = "parametros_legais"

    id: Mapped[int] = mapped_column(primary_key=True)
    chave: Mapped[e.ParametroLegal] = mapped_column(_enum(e.ParametroLegal), unique=True)
    valor_numero: Mapped[Decimal | None] = mapped_column(DecimalExato(12, 4))
    valor_data: Mapped[date | None] = mapped_column(Date)
    fonte: Mapped[str] = mapped_column(String(500))
    conferido_em: Mapped[date | None] = mapped_column(Date)
    conferido_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))

    conferido_por: Mapped[Usuario | None] = relationship()
