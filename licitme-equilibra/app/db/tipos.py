"""Tipos de coluna próprios."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import Numeric, String
from sqlalchemy.types import TypeDecorator


class DecimalExato(TypeDecorator):
    """Decimal sem passagem por float.

    No PostgreSQL é NUMERIC(precisao, escala). O SQLite não tem decimal nativo — o driver
    converteria para float —, então lá o valor é guardado como texto. Em ambos os bancos o
    Python só enxerga `Decimal`.
    """

    impl = Numeric
    cache_ok = True

    def __init__(self, precisao: int = 16, escala: int = 2):
        super().__init__()
        self.precisao = precisao
        self.escala = escala

    def __repr__(self) -> str:  # usado pelo Alembic ao escrever a migração
        return f"DecimalExato(precisao={self.precisao}, escala={self.escala})"

    def load_dialect_impl(self, dialect):
        if dialect.name == "sqlite":
            return dialect.type_descriptor(String(40))
        return dialect.type_descriptor(Numeric(self.precisao, self.escala))

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, float):
            raise TypeError("float não é aceito em coluna DecimalExato; use Decimal ou str.")
        value = Decimal(value)
        if dialect.name == "sqlite":
            return format(value, "f")
        return value

    def process_result_value(self, value, dialect):
        return None if value is None else Decimal(value)
