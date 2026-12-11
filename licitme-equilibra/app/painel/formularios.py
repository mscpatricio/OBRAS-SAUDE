"""Validação dos formulários do painel (Pydantic). Mensagens em português."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError, field_validator, model_validator

from app.dominio import enums as e
from app.dominio.validadores import cnpj_valido, decimal_br, limpar_cnpj
from app.servicos.auth import SENHA_MINIMA


def _decimal(valor: Any) -> Any:
    return decimal_br(valor) if isinstance(valor, str) else valor


DecimalBR = Annotated[Decimal, BeforeValidator(_decimal)]
Dinheiro = Annotated[DecimalBR, Field(ge=0, le=Decimal("99999999999.99"))]
Horas = Annotated[DecimalBR, Field(gt=0, le=168)]


class Formulario(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    @model_validator(mode="before")
    @classmethod
    def _descartar_vazios(cls, dados: Any) -> Any:
        # Campo em branco conta como ausente: obrigatório acusa falta; opcional vira None.
        return {k: v for k, v in dict(dados).items() if not (isinstance(v, str) and not v.strip())}


class ClienteForm(Formulario):
    razao_social: str = Field(max_length=200)
    cnpj: str
    porte: e.Porte | None = None
    contato: str | None = Field(None, max_length=120)
    whatsapp: str | None = Field(None, max_length=30)
    email: str | None = Field(None, max_length=254)
    regime_tributario: e.RegimeTributario | None = None

    @field_validator("cnpj")
    @classmethod
    def _cnpj(cls, v: str) -> str:
        if not cnpj_valido(v):
            raise ValueError("CNPJ inválido (confira os dígitos verificadores).")
        return limpar_cnpj(v)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str | None) -> str | None:
        if v and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            raise ValueError("E-mail inválido.")
        return v


class OrgaoForm(Formulario):
    nome: str = Field(max_length=200)
    sigla: str | None = Field(None, max_length=30)
    cnpj: str

    @field_validator("cnpj")
    @classmethod
    def _cnpj(cls, v: str) -> str:
        if not cnpj_valido(v):
            raise ValueError("CNPJ inválido (confira os dígitos verificadores).")
        return limpar_cnpj(v)


class ContratoForm(Formulario):
    orgao_id: int
    unidade: str | None = Field(None, max_length=200)
    esfera: e.Esfera
    numero: str = Field(max_length=60)
    processo: str | None = Field(None, max_length=80)
    objeto: str
    categoria: e.CategoriaContrato
    valor_mensal: Dinheiro | None = None
    valor_global: Dinheiro | None = None
    data_assinatura: date | None = None
    data_orcamento: date | None = None
    inicio_vigencia: date
    fim_vigencia: date
    prorrogavel: bool = False
    data_prevista_prorrogacao: date | None = None
    indice_reajuste: e.NomeIndice | None = None
    data_base_cct: date | None = None
    sindicato_laboral: str | None = Field(None, max_length=200)

    @field_validator("fim_vigencia")
    @classmethod
    def _fim(cls, v: date, info) -> date:
        inicio = info.data.get("inicio_vigencia")
        if inicio and v < inicio:
            raise ValueError("O fim da vigência não pode ser anterior ao início.")
        return v

    @field_validator("data_prevista_prorrogacao")
    @classmethod
    def _prorrogacao(cls, v: date | None, info) -> date | None:
        if v is None:
            return v
        if not info.data.get("prorrogavel"):
            raise ValueError("Marque o contrato como prorrogável para informar a data da prorrogação.")
        inicio = info.data.get("inicio_vigencia")
        if inicio and v <= inicio:
            raise ValueError("A prorrogação prevista deve ser posterior ao início da vigência.")
        return v


class PostoForm(Formulario):
    funcao: str = Field(max_length=120)
    cbo: str | None = None
    quantidade: int = Field(ge=1, le=100000)
    jornada_semanal: Horas
    escala: e.Escala
    dias_cobertura_semana: int = Field(ge=1, le=7)
    horas_cobertura_semana: Horas
    salario_base: Dinheiro

    @field_validator("cbo")
    @classmethod
    def _cbo(cls, v: str | None) -> str | None:
        if v and not re.fullmatch(r"\d{4}-?\d{2}", v):
            raise ValueError("CBO deve ter 6 dígitos (ex.: 5143-20).")
        return v


class ImpedimentoForm(Formulario):
    membro_equipe: str = Field(max_length=120)
    orgao_id: int
    motivo: str
    inicio: date
    fim: date | None = None

    @field_validator("fim")
    @classmethod
    def _fim(cls, v: date | None, info) -> date | None:
        inicio = info.data.get("inicio")
        if v and inicio and v < inicio:
            raise ValueError("O fim não pode ser anterior ao início.")
        return v


class EncerrarImpedimentoForm(Formulario):
    fim: date


class UsuarioForm(Formulario):
    nome: str = Field(max_length=120)
    email: str = Field(max_length=254)
    perfil: e.Perfil
    registro_profissional: str | None = Field(None, max_length=60)
    whatsapp: str | None = Field(None, max_length=30)
    senha: str = Field(min_length=SENHA_MINIMA, max_length=200)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            raise ValueError("E-mail inválido.")
        return v.lower()

    @model_validator(mode="after")
    def _analista_tem_registro(self):
        if self.perfil == e.Perfil.ANALISTA and not self.registro_profissional:
            raise ValueError("registro_profissional: Analista precisa de registro CRC/Corecon para aprovar dossiês.")
        return self


class CasoForm(Formulario):
    produto: e.Produto
    analista_id: int | None = None


# ------------------------------------------------------------------ mensagens


def _mensagem(erro: dict[str, Any]) -> str:
    tipo, ctx = erro["type"], erro.get("ctx", {})
    if tipo == "missing":
        return "Campo obrigatório."
    if tipo == "value_error":
        return str(ctx.get("error", "Valor inválido."))
    if tipo in ("greater_than_equal", "greater_than"):
        return f"Deve ser maior {'ou igual a' if tipo.endswith('equal') else 'que'} {ctx.get('ge', ctx.get('gt'))}."
    if tipo in ("less_than_equal", "less_than"):
        return f"Deve ser menor {'ou igual a' if tipo.endswith('equal') else 'que'} {ctx.get('le', ctx.get('lt'))}."
    if tipo == "string_too_long":
        return f"Máximo de {ctx.get('max_length')} caracteres."
    if tipo == "string_too_short":
        return f"Mínimo de {ctx.get('min_length')} caracteres."
    if tipo.startswith("date"):
        return "Data inválida."
    if tipo.startswith("int"):
        return "Informe um número inteiro."
    if tipo == "enum":
        return "Opção inválida."
    return "Valor inválido."


def validar[F: Formulario](modelo: type[F], dados: Any) -> tuple[F | None, dict[str, str]]:
    """Devolve (formulário válido, {}) ou (None, {campo: mensagem})."""
    try:
        return modelo.model_validate(dict(dados)), {}
    except ValidationError as exc:
        erros: dict[str, str] = {}
        for erro in exc.errors():
            mensagem = _mensagem(erro)
            campo = str(erro["loc"][0]) if erro["loc"] else "__all__"
            if campo == "__all__" and ": " in mensagem:
                # erro de regra entre campos, no formato "campo: mensagem"
                campo, mensagem = mensagem.split(": ", 1)
            erros.setdefault(campo, mensagem)
        return None, erros
