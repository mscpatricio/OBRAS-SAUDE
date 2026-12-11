"""Base curada de normas (M8) — regra inegociável 2: a IA nunca inventa norma.

O redator só cita normas desta tabela, pelo código, e só as que uma pessoa da equipe
conferiu na fonte oficial e que estão em vigor. O sistema não traz nenhuma norma pronta:
`SUGERIDAS` é a lista do roteiro, só com o nome do dispositivo — o resumo, a vigência e o
endereço oficial são preenchidos por quem confere.
"""

from __future__ import annotations

import re
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Norma, Usuario
from app.dominio.enums import Perfil
from app.servicos import eventos
from app.servicos.casos import ErroDeCaso

# Lista da seção 5 (M8) do roteiro. Nada aqui foi conferido: é só o ponto de partida do cadastro.
SUGERIDAS: tuple[tuple[str, str], ...] = (
    ("CF-ART-37-XXI", "Constituição Federal, art. 37, XXI"),
    ("L14133-ART-6-LVIII", "Lei nº 14.133/2021, art. 6º, LVIII"),
    ("L14133-ART-6-LIX", "Lei nº 14.133/2021, art. 6º, LIX"),
    ("L14133-ART-25-P7", "Lei nº 14.133/2021, art. 25, § 7º"),
    ("L14133-ART-92-V", "Lei nº 14.133/2021, art. 92, V"),
    ("L14133-ART-124-II-D", "Lei nº 14.133/2021, art. 124, II, “d”"),
    ("L14133-ART-131-PU", "Lei nº 14.133/2021, art. 131, parágrafo único"),
    ("L14133-ART-135", "Lei nº 14.133/2021, art. 135"),
    ("EC141-2026", "Emenda Constitucional nº 141/2026"),
    ("LC214-ART-373-377", "Lei Complementar nº 214/2025, arts. 373 a 377"),
    ("IN05-2017", "Instrução Normativa SEGES/MP nº 5/2017"),
    ("TCU-PEDIDO-ANTES-PRORROGACAO", "Orientação do TCU: pedido antes da prorrogação"),
    ("TCU-DESCONTO-INDICE", "Orientação do TCU: desconto da variação já coberta por índice"),
)

FORMATO_CODIGO = re.compile(r"[A-Z0-9]+(-[A-Z0-9]+)*")


class ErroDeNorma(ErroDeCaso):
    pass


def permitidas(db: Session, hoje: date) -> list[Norma]:
    """A lista que vai para o redator: conferidas e em vigor."""
    return [n for n in db.scalars(select(Norma).order_by(Norma.codigo)) if n.utilizavel_em(hoje)]


def sugestoes_pendentes(db: Session) -> list[tuple[str, str]]:
    cadastradas = set(db.scalars(select(Norma.codigo)))
    return [(codigo, dispositivo) for codigo, dispositivo in SUGERIDAS if codigo not in cadastradas]


def _exigir_curador(usuario: Usuario) -> None:
    if usuario.perfil not in (Perfil.ADMIN, Perfil.ANALISTA):
        raise ErroDeNorma("Só o admin ou um analista mantém a base de normas.")


def _validar(dados: dict) -> dict:
    limpo = {k: (" ".join(v.split()) if isinstance(v, str) else v) for k, v in dados.items()}
    codigo = (limpo.get("codigo") or "").upper()
    if not FORMATO_CODIGO.fullmatch(codigo) or len(codigo) > 60:
        raise ErroDeNorma("Código inválido: use letras maiúsculas, números e hífens (ex.: L14133-ART-135).")
    for campo, nome in (("dispositivo", "o dispositivo"), ("texto_resumo", "o resumo do teor"), ("url_oficial", "o endereço oficial")):
        if not limpo.get(campo):
            raise ErroDeNorma(f"Informe {nome}.")
    if not str(limpo["url_oficial"]).startswith("https://"):
        raise ErroDeNorma("O endereço oficial deve começar com https://.")
    if not isinstance(limpo.get("vigente_desde"), date):
        raise ErroDeNorma("Informe a data de início da vigência.")
    ate = limpo.get("vigente_ate")
    if ate is not None and ate < limpo["vigente_desde"]:
        raise ErroDeNorma("O fim da vigência não pode ser anterior ao início.")
    return {
        "codigo": codigo,
        "dispositivo": limpo["dispositivo"][:200],
        "texto_resumo": limpo["texto_resumo"],
        "url_oficial": limpo["url_oficial"][:500],
        "vigente_desde": limpo["vigente_desde"],
        "vigente_ate": ate,
    }


def salvar(db: Session, norma: Norma | None, dados: dict, usuario: Usuario, ip: str | None = None) -> Norma:
    """Cadastra ou altera. Toda alteração desfaz a conferência: o item volta a não poder ser usado
    até alguém conferir de novo o texto novo na fonte oficial."""
    _exigir_curador(usuario)
    limpo = _validar(dados)
    repetida = db.scalar(select(Norma).where(Norma.codigo == limpo["codigo"]))
    if repetida is not None and (norma is None or repetida.id != norma.id):
        raise ErroDeNorma(f"Já existe norma com o código {limpo['codigo']}.")
    nova = norma is None
    if norma is None:
        norma = Norma(fonte=limpo["url_oficial"])
        db.add(norma)
    for campo, valor in limpo.items():
        setattr(norma, campo, valor)
    norma.fonte = limpo["url_oficial"]
    norma.conferido_em = None
    norma.conferido_por_id = None
    db.flush()
    eventos.registrar(
        db, "NORMA_CADASTRADA" if nova else "NORMA_ALTERADA", usuario=usuario, entidade="norma",
        entidade_id=norma.id, detalhes={"codigo": norma.codigo}, ip=ip,
    )  # fmt: skip
    db.commit()
    return norma


def conferir(db: Session, norma: Norma, usuario: Usuario, hoje: date, ip: str | None = None) -> None:
    """Uma pessoa declara que leu o dispositivo na fonte oficial e que o cadastro está fiel."""
    _exigir_curador(usuario)
    norma.conferido_em = hoje
    norma.conferido_por_id = usuario.id
    eventos.registrar(
        db, "NORMA_CONFERIDA", usuario=usuario, entidade="norma", entidade_id=norma.id,
        detalhes={"codigo": norma.codigo, "url_oficial": norma.url_oficial}, ip=ip,
    )  # fmt: skip
    db.commit()


def retirar_conferencia(db: Session, norma: Norma, usuario: Usuario, ip: str | None = None) -> None:
    _exigir_curador(usuario)
    norma.conferido_em = None
    norma.conferido_por_id = None
    eventos.registrar(
        db, "NORMA_CONFERENCIA_RETIRADA", usuario=usuario, entidade="norma", entidade_id=norma.id,
        detalhes={"codigo": norma.codigo}, ip=ip,
    )  # fmt: skip
    db.commit()
