"""Carga de séries de índices na base curada — sempre como "cadastrado, aguardando conferência".

A importação só poupa a digitação. Ela não confere nada: cada número entra com a fonte
(e, no caso do IBGE, o endereço da consulta daquele mês) e só passa a ser usado depois que
uma pessoa abre a fonte e marca "Conferi na fonte" (regra inegociável 2).

Duas origens:

- IBGE/SIDRA, para IPCA e INPC (API pública, sem credencial);
- arquivo CSV, para qualquer índice (IGP-M, INCC, IST...), com as colunas
  `indice;competencia;numero;fonte`.

Número já cadastrado nunca é sobrescrito: se o valor importado for diferente do que está na
base, a diferença é relatada para uma pessoa resolver.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.base_curada.indices import ErroDeBaseCurada, salvar_indice
from app.db.models import Indice, Usuario
from app.dominio.enums import NomeIndice

URL_SIDRA = "https://apisidra.ibge.gov.br/values"
# (tabela, variável) do número-índice de cada série no SIDRA
SERIES_DO_IBGE: dict[NomeIndice, tuple[str, str]] = {
    NomeIndice.IPCA: ("1737", "2266"),
    NomeIndice.INPC: ("1736", "2289"),
}
MESES_MAXIMO = 120
CSV_MAXIMO_BYTES = 200_000
COLUNAS_CSV = ("indice", "competencia", "numero", "fonte")


@dataclass(frozen=True)
class Ponto:
    nome: NomeIndice
    competencia: date
    numero: Decimal
    fonte: str


@dataclass
class Resultado:
    novos: list[Ponto] = field(default_factory=list)
    iguais: list[Ponto] = field(default_factory=list)
    divergentes: list[tuple[Ponto, Decimal]] = field(default_factory=list)  # (importado, o que está na base)

    def resumo(self) -> str:
        partes = [f"{len(self.novos)} cadastrado(s), aguardando conferência", f"{len(self.iguais)} já estava(m) na base"]
        if self.divergentes:
            partes.append(f"{len(self.divergentes)} com valor diferente do cadastrado (nada foi alterado)")
        return "; ".join(partes) + "."


def _numero(texto: str) -> Decimal:
    try:
        numero = Decimal(texto.strip())
    except InvalidOperation:
        raise ValueError(texto) from None
    if not numero.is_finite() or numero <= 0:
        raise ValueError(texto)
    return numero.quantize(Decimal("0.00000001")).normalize() + Decimal(0)  # sem zeros à direita nem expoente


# ------------------------------------------------------------------ IBGE


def ler_sidra(nome: NomeIndice, corpo: object, hoje: date) -> list[Ponto]:
    """Interpreta a resposta do SIDRA. Recusa qualquer coisa que não seja o número-índice pedido."""
    tabela, variavel = SERIES_DO_IBGE[nome]
    if not isinstance(corpo, list) or len(corpo) < 2:
        raise ErroDeBaseCurada("O IBGE devolveu uma resposta vazia ou em formato inesperado.")
    pontos = []
    for linha in corpo[1:]:  # a primeira linha é o cabeçalho
        if not isinstance(linha, dict):
            raise ErroDeBaseCurada("O IBGE devolveu uma resposta em formato inesperado.")
        descricao = str(linha.get("D2N") or "")
        if str(linha.get("D2C")) != variavel or "Número-índice" not in descricao or nome.value not in descricao:
            raise ErroDeBaseCurada(f"O IBGE devolveu uma variável que não é o número-índice do {nome.value}: {descricao or 'sem nome'}.")
        mes, valor = str(linha.get("D3C") or ""), str(linha.get("V") or "")
        if len(mes) != 6 or not mes.isdigit():
            raise ErroDeBaseCurada(f"O IBGE devolveu um mês em formato inesperado: {mes}.")
        try:
            numero = _numero(valor)
        except ValueError:
            continue  # mês sem valor publicado ("..." ou "-")
        fonte = (
            f"IBGE/SIDRA, tabela {tabela}, variável {variavel} ({descricao}). Importado da API em {hoje:%d/%m/%Y}: "
            f"{URL_SIDRA}/t/{tabela}/n1/all/v/{variavel}/p/{mes}"
        )
        pontos.append(Ponto(nome, date(int(mes[:4]), int(mes[4:]), 1), numero, fonte))
    if not pontos:
        raise ErroDeBaseCurada("O IBGE não devolveu nenhum mês com valor publicado.")
    return pontos


def buscar_no_ibge(nome: NomeIndice, meses: int, hoje: date, transporte: httpx.BaseTransport | None = None) -> list[Ponto]:
    if nome not in SERIES_DO_IBGE:
        raise ErroDeBaseCurada(f"O IBGE não publica o {nome.value}. Para este índice, importe um arquivo CSV com a fonte.")
    if not (1 <= meses <= MESES_MAXIMO):
        raise ErroDeBaseCurada(f"Informe de 1 a {MESES_MAXIMO} meses.")
    tabela, variavel = SERIES_DO_IBGE[nome]
    try:
        with httpx.Client(timeout=60, transport=transporte, headers={"Accept": "application/json", "User-Agent": "equilibra-indices"}) as http:
            resposta = http.get(f"{URL_SIDRA}/t/{tabela}/n1/all/v/{variavel}/p/last%20{meses}", params={"formato": "json"})
    except httpx.HTTPError as erro:
        raise ErroDeBaseCurada(f"Não foi possível consultar o IBGE ({type(erro).__name__}). Tente de novo em alguns minutos.") from erro
    if resposta.status_code != 200:
        raise ErroDeBaseCurada(f"O IBGE respondeu com erro {resposta.status_code}. Tente de novo em alguns minutos.")
    try:
        corpo = resposta.json()
    except ValueError as erro:
        raise ErroDeBaseCurada("O IBGE devolveu uma resposta que não é JSON.") from erro
    return ler_sidra(nome, corpo, hoje)


# ------------------------------------------------------------------ CSV


def _competencia(texto: str) -> date:
    texto = texto.strip()
    try:
        if "/" in texto:
            mes, ano = texto.split("/")
        else:
            ano, mes = texto.split("-")[:2]
        return date(int(ano), int(mes), 1)
    except (ValueError, TypeError):
        raise ValueError(texto) from None


def _numero_do_csv(texto: str) -> Decimal:
    texto = texto.strip().replace(" ", "")
    if "," in texto:  # formato brasileiro: 7.695,82
        texto = texto.replace(".", "").replace(",", ".")
    return _numero(texto)


def ler_csv(conteudo: bytes | str) -> list[Ponto]:
    """Colunas `indice;competencia;numero;fonte` (cabeçalho obrigatório; separador `;` ou `,`).
    Competência em AAAA-MM ou MM/AAAA; número com vírgula ou ponto decimal. Um erro em qualquer
    linha recusa o arquivo inteiro: nada entra pela metade."""
    if isinstance(conteudo, bytes):
        if len(conteudo) > CSV_MAXIMO_BYTES:
            raise ErroDeBaseCurada("Arquivo grande demais para uma série de índices.")
        try:
            conteudo = conteudo.decode("utf-8-sig")
        except UnicodeDecodeError:
            conteudo = conteudo.decode("latin-1")
    primeira = conteudo.strip().splitlines()[0] if conteudo.strip() else ""
    separador = ";" if primeira.count(";") >= primeira.count(",") else ","
    leitor = csv.DictReader(io.StringIO(conteudo.strip()), delimiter=separador)
    colunas = [(c or "").strip().lower() for c in (leitor.fieldnames or [])]
    if any(c not in colunas for c in COLUNAS_CSV):
        raise ErroDeBaseCurada("O arquivo precisa do cabeçalho: indice;competencia;numero;fonte")
    pontos, erros, vistos = [], [], set()
    for n, bruta in enumerate(leitor, start=2):
        linha = {(k or "").strip().lower(): (v or "").strip() for k, v in bruta.items()}
        if not any(linha.values()):
            continue
        try:
            nome = NomeIndice(linha["indice"].upper())
        except ValueError:
            erros.append(f"linha {n}: índice desconhecido “{linha['indice']}” (use {', '.join(i.value for i in NomeIndice)})")
            continue
        try:
            competencia = _competencia(linha["competencia"])
        except ValueError:
            erros.append(f"linha {n}: competência inválida “{linha['competencia']}” (use AAAA-MM ou MM/AAAA)")
            continue
        try:
            numero = _numero_do_csv(linha["numero"])
        except ValueError:
            erros.append(f"linha {n}: número-índice inválido “{linha['numero']}”")
            continue
        if len(linha["fonte"]) < 5:
            erros.append(f"linha {n}: falta a fonte (de onde o número foi tirado)")
            continue
        if (nome, competencia) in vistos:
            erros.append(f"linha {n}: {nome.value} de {competencia:%m/%Y} aparece mais de uma vez")
            continue
        vistos.add((nome, competencia))
        pontos.append(Ponto(nome, competencia, numero, linha["fonte"][:500]))
    if erros:
        raise ErroDeBaseCurada("Arquivo recusado, nada foi importado: " + "; ".join(erros[:8]) + ("…" if len(erros) > 8 else "."))
    if not pontos:
        raise ErroDeBaseCurada("O arquivo não tem nenhuma linha de índice.")
    return pontos


# ------------------------------------------------------------------ gravação


def importar(db: Session, pontos: list[Ponto], usuario: Usuario, ip: str | None = None) -> Resultado:
    """Grava os pontos novos como não conferidos. Nunca altera o que já está cadastrado."""
    resultado = Resultado()
    for ponto in sorted(pontos, key=lambda p: (p.nome.value, p.competencia)):
        existente = db.scalar(select(Indice).where(Indice.nome == ponto.nome, Indice.competencia == ponto.competencia))
        if existente is None:
            salvar_indice(db, None, nome=ponto.nome, competencia=ponto.competencia, numero=ponto.numero, fonte=ponto.fonte, usuario=usuario, ip=ip)
            resultado.novos.append(ponto)
        elif existente.valor_numero_indice == ponto.numero:
            resultado.iguais.append(ponto)
        else:
            resultado.divergentes.append((ponto, existente.valor_numero_indice))
    return resultado


def texto_das_divergencias(resultado: Resultado, limite: int = 6) -> str:
    texto = "; ".join(
        f"{p.nome.value} de {p.competencia:%m/%Y}: importado {format(p.numero, 'f')}, cadastrado {format(base.normalize() + Decimal(0), 'f')}"
        for p, base in resultado.divergentes[:limite]
    )
    resto = len(resultado.divergentes) - limite
    return texto + (f"; e mais {resto}" if resto > 0 else "")
