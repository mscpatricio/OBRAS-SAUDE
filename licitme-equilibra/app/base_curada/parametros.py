"""Base curada dos módulos 6x1 e tributário (Fase 6): alíquotas por tributo e ano, faixas de
jornada e parâmetros legais avulsos.

Vale a mesma regra das normas, dos índices e das convenções: o sistema não traz nenhum número
pronto. Uma pessoa cadastra com a fonte, e o item só entra em cálculo depois que alguém da
equipe declara que o conferiu na fonte oficial. Toda alteração desfaz a conferência.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.base_curada.indices import ErroDeBaseCurada, _exigir_curador, _texto
from app.db.models import AliquotaTributaria, FaixaJornada, ParametroLegal, Usuario
from app.dominio.enums import ParametroLegal as Chave
from app.dominio.enums import Tributo
from app.servicos import eventos

ANO_MINIMO, ANO_MAXIMO = 2000, 2100
CEM = Decimal(100)


def _fonte(texto: str, de_que: str) -> str:
    fonte = _texto(texto, 500)
    if len(fonte) < 5:
        raise ErroDeBaseCurada(f"Informe a fonte {de_que} (de onde o dado foi tirado).")
    return fonte


def _numero(valor: Decimal | None, nome: str, *, minimo: Decimal, maximo: Decimal, aberto: bool = False) -> Decimal:
    """`aberto` = o mínimo não é aceito (ex.: jornada tem de ser maior que zero)."""
    if valor is None or not valor.is_finite():
        raise ErroDeBaseCurada(f"Informe {nome}.")
    if valor > maximo or valor < minimo or (aberto and valor == minimo):
        faixa = f"maior que {minimo:f}" if aberto else f"de {minimo:f}"
        raise ErroDeBaseCurada(f"{nome[0].upper()}{nome[1:]}: valor fora do aceito ({faixa} até {maximo:f}).")
    return valor


def _desfazer_conferencia(registro) -> None:
    registro.conferido_em = None
    registro.conferido_por_id = None


def _conferir(db: Session, registro, evento: str, entidade: str, detalhes: dict, usuario: Usuario, hoje: date, ip: str | None) -> None:
    _exigir_curador(usuario)
    registro.conferido_em = hoje
    registro.conferido_por_id = usuario.id
    eventos.registrar(db, evento, usuario=usuario, entidade=entidade, entidade_id=registro.id, detalhes=detalhes, ip=ip)
    db.commit()


# ------------------------------------------------------------------ alíquotas tributárias


def rotulo_da_aliquota(a: AliquotaTributaria) -> str:
    return f"{a.tributo.value} de {a.ano}" + (f" ({a.municipio})" if a.municipio else "")


def salvar_aliquota(
    db: Session, aliquota: AliquotaTributaria | None, *, tributo: Tributo, ano: int | None, valor: Decimal | None,
    municipio: str, observacao: str, fonte: str, usuario: Usuario, ip: str | None = None,
) -> AliquotaTributaria:  # fmt: skip
    _exigir_curador(usuario)
    if ano is None or not ANO_MINIMO <= ano <= ANO_MAXIMO:
        raise ErroDeBaseCurada("Informe o ano a que a alíquota se refere.")
    valor = _numero(valor, "a alíquota, em %", minimo=Decimal(0), maximo=CEM)
    municipio = _texto(municipio, 120) or None
    fonte = _fonte(fonte, "da alíquota")
    iguais = db.scalars(select(AliquotaTributaria).where(AliquotaTributaria.tributo == tributo, AliquotaTributaria.ano == ano)).all()
    for outra in iguais:
        mesmo_lugar = (outra.municipio or "").casefold() == (municipio or "").casefold()
        if mesmo_lugar and (aliquota is None or outra.id != aliquota.id):
            raise ErroDeBaseCurada(f"Já existe alíquota de {rotulo_da_aliquota(outra)}. Altere a que existe.")
    nova = aliquota is None
    if aliquota is None:
        aliquota = AliquotaTributaria()
        db.add(aliquota)
    aliquota.tributo, aliquota.ano, aliquota.aliquota = tributo, ano, valor
    aliquota.municipio, aliquota.observacao, aliquota.fonte = municipio, _texto(observacao, 500) or None, fonte
    _desfazer_conferencia(aliquota)
    db.flush()
    eventos.registrar(
        db, "ALIQUOTA_CADASTRADA" if nova else "ALIQUOTA_ALTERADA", usuario=usuario, entidade="aliquota", entidade_id=aliquota.id,
        detalhes={"tributo": tributo.value, "ano": ano, "municipio": municipio, "aliquota": format(valor, "f")}, ip=ip,
    )  # fmt: skip
    db.commit()
    return aliquota


def conferir_aliquota(db: Session, aliquota: AliquotaTributaria, usuario: Usuario, hoje: date, ip: str | None = None) -> None:
    detalhes = {"tributo": aliquota.tributo.value, "ano": aliquota.ano, "municipio": aliquota.municipio}
    _conferir(db, aliquota, "ALIQUOTA_CONFERIDA", "aliquota", detalhes, usuario, hoje, ip)


def aliquotas_conferidas(db: Session, ano: int) -> list[AliquotaTributaria]:
    return list(
        db.scalars(
            select(AliquotaTributaria)
            .where(AliquotaTributaria.ano == ano, AliquotaTributaria.conferido_em.is_not(None))
            .order_by(AliquotaTributaria.tributo, AliquotaTributaria.municipio, AliquotaTributaria.id)
        )
    )


def anos_com_aliquota(db: Session) -> list[int]:
    """Anos que têm ao menos uma alíquota conferida, do mais novo para o mais antigo."""
    anos = db.scalars(select(AliquotaTributaria.ano).where(AliquotaTributaria.conferido_em.is_not(None)).distinct())
    return sorted(anos, reverse=True)


# ------------------------------------------------------------------ faixas de jornada


def salvar_faixa(
    db: Session, faixa: FaixaJornada | None, *, vigente_desde: date | None, jornada: Decimal | None, dias: Decimal | None,
    fonte: str, usuario: Usuario, ip: str | None = None,
) -> FaixaJornada:  # fmt: skip
    _exigir_curador(usuario)
    if vigente_desde is None:
        raise ErroDeBaseCurada("Informe a data a partir da qual a jornada vale.")
    jornada = _numero(jornada, "a jornada máxima semanal, em horas", minimo=Decimal(0), maximo=Decimal(168), aberto=True)
    dias = _numero(dias, "os dias de trabalho por semana", minimo=Decimal(0), maximo=Decimal(7), aberto=True)
    fonte = _fonte(fonte, "da jornada")
    repetida = db.scalar(select(FaixaJornada).where(FaixaJornada.vigente_desde == vigente_desde))
    if repetida is not None and (faixa is None or repetida.id != faixa.id):
        raise ErroDeBaseCurada(f"Já existe uma faixa de jornada com início em {vigente_desde:%d/%m/%Y}.")
    nova = faixa is None
    if faixa is None:
        faixa = FaixaJornada()
        db.add(faixa)
    faixa.vigente_desde, faixa.jornada_maxima_semanal, faixa.dias_trabalho_semana, faixa.fonte = vigente_desde, jornada, dias, fonte
    _desfazer_conferencia(faixa)
    db.flush()
    eventos.registrar(
        db, "FAIXA_JORNADA_CADASTRADA" if nova else "FAIXA_JORNADA_ALTERADA", usuario=usuario, entidade="faixa_jornada",
        entidade_id=faixa.id,
        detalhes={"vigente_desde": vigente_desde.isoformat(), "jornada": format(jornada, "f"), "dias": format(dias, "f")}, ip=ip,
    )  # fmt: skip
    db.commit()
    return faixa


def conferir_faixa(db: Session, faixa: FaixaJornada, usuario: Usuario, hoje: date, ip: str | None = None) -> None:
    _conferir(db, faixa, "FAIXA_JORNADA_CONFERIDA", "faixa_jornada", {"vigente_desde": faixa.vigente_desde.isoformat()}, usuario, hoje, ip)


def faixas(db: Session) -> list[FaixaJornada]:
    return list(db.scalars(select(FaixaJornada).order_by(FaixaJornada.vigente_desde)))


# ------------------------------------------------------------------ parâmetros legais


def valor_do_parametro(p: ParametroLegal) -> Decimal | date | None:
    return p.valor_data if p.chave.e_data else p.valor_numero


def salvar_parametro(
    db: Session, *, chave: Chave, numero: Decimal | None, data: date | None, fonte: str, usuario: Usuario, ip: str | None = None
) -> ParametroLegal:
    """Um registro por chave: salvar de novo altera o que existe (e desfaz a conferência)."""
    _exigir_curador(usuario)
    if chave.e_data:
        if data is None:
            raise ErroDeBaseCurada(f"{chave.rotulo}: informe a data.")
        numero = None
    else:
        numero = _numero(numero, f"o valor de “{chave.rotulo}”", minimo=Decimal(0), maximo=Decimal(10_000))
        if chave.inteiro and numero != numero.to_integral_value():
            raise ErroDeBaseCurada(f"{chave.rotulo}: informe um número inteiro.")
        data = None
    fonte = _fonte(fonte, "do parâmetro")
    parametro = db.scalar(select(ParametroLegal).where(ParametroLegal.chave == chave))
    novo = parametro is None
    if parametro is None:
        parametro = ParametroLegal(chave=chave)
        db.add(parametro)
    parametro.valor_numero, parametro.valor_data, parametro.fonte = numero, data, fonte
    _desfazer_conferencia(parametro)
    db.flush()
    eventos.registrar(
        db, "PARAMETRO_LEGAL_CADASTRADO" if novo else "PARAMETRO_LEGAL_ALTERADO", usuario=usuario, entidade="parametro_legal",
        entidade_id=parametro.id,
        detalhes={"chave": chave.value, "valor": data.isoformat() if data else format(numero, "f")}, ip=ip,
    )  # fmt: skip
    db.commit()
    return parametro


def conferir_parametro(db: Session, parametro: ParametroLegal, usuario: Usuario, hoje: date, ip: str | None = None) -> None:
    _conferir(db, parametro, "PARAMETRO_LEGAL_CONFERIDO", "parametro_legal", {"chave": parametro.chave.value}, usuario, hoje, ip)


def parametros(db: Session) -> dict[Chave, ParametroLegal]:
    return {p.chave: p for p in db.scalars(select(ParametroLegal))}


def parametro_conferido(db: Session, chave: Chave) -> ParametroLegal | None:
    return db.scalar(select(ParametroLegal).where(ParametroLegal.chave == chave, ParametroLegal.conferido_em.is_not(None)))
