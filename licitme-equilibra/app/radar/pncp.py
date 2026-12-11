"""M6 — Radar: contratos publicados no PNCP.

A API pública de consulta do PNCP (https://pncp.gov.br/api/consulta) lista contratos por
**órgão e período**; ela não tem filtro por fornecedor. Por isso o radar funciona assim:

1. os órgãos marcados como monitorados são sincronizados (a primeira vez, pelos contratos
   publicados nos últimos `PNCP_DIAS_INICIAIS` dias; depois, pelos atualizados desde a última
   sincronização) e cada contrato é guardado em `contratos_pncp`;
2. a busca por CNPJ do fornecedor é feita nessa cópia local.

O que o radar enxerga, portanto, são os contratos dos órgãos monitorados.

Limites da API conferidos em 11/12/2026, em consultas reais: janela de no máximo 365 dias por
consulta, página de no máximo 500 registros, resposta 204 quando não há nada, respostas lentas
(10 s ou mais por página) e erro 500 em consultas pesadas — por isso a janela que não responde
é dividida ao meio (`_da_janela`).

Dinheiro nunca passa por `float`: o JSON é lido com `parse_float=Decimal`.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Protocol

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Config
from app.db.models import Cliente, Contrato, ContratoPncp, Orgao, Usuario, agora_utc
from app.dominio.enums import CategoriaContrato, Esfera
from app.dominio.validadores import cnpj_valido, limpar_cnpj
from app.motor.base import arredondar
from app.servicos import eventos

JANELA_MAXIMA_DIAS = 365
PAGINA_MAXIMA = 500
# A cada sincronização, volta alguns dias: cobre publicações lançadas com atraso
DIAS_DE_SOBREPOSICAO = 3
TENTATIVAS = 3

POR_PUBLICACAO = "/v1/contratos"
POR_ATUALIZACAO = "/v1/contratos/atualizacao"

# esferaId do PNCP → esfera do cadastro. "D" (distrital) não existe no cadastro: quem
# importa escolhe, e a tela propõe "estadual".
ESFERAS = {"F": Esfera.FEDERAL, "E": Esfera.ESTADUAL, "M": Esfera.MUNICIPAL, "D": Esfera.ESTADUAL}


class ErroPncp(Exception):
    """Falha na consulta ao PNCP; a mensagem pode ser mostrada ao usuário."""


class PncpIndisponivel(ErroPncp):
    """O PNCP não respondeu mesmo depois das novas tentativas (rede, tempo esgotado, 5xx).
    Numa janela longa, quem percorre as janelas divide o período e tenta de novo."""


# ------------------------------------------------------------------ leitura do JSON


def ler_json(texto: str | bytes) -> Any:
    return json.loads(texto, parse_float=Decimal)


@dataclass(frozen=True)
class ContratoPublicado:
    """Um contrato como o PNCP publica, só com os campos que o radar usa."""

    numero_controle: str
    orgao_cnpj: str
    orgao_nome: str
    esfera: str | None
    unidade_nome: str | None
    uf: str | None
    municipio: str | None
    fornecedor_ni: str
    fornecedor_nome: str | None
    tipo_pessoa: str | None
    numero: str | None
    ano: int | None
    sequencial: int | None
    processo: str | None
    objeto: str | None
    tipo_contrato: str | None
    categoria_processo: str | None
    valor_inicial: Decimal | None
    valor_global: Decimal | None
    valor_parcela: Decimal | None
    numero_parcelas: int | None
    data_assinatura: date | None
    vigencia_inicio: date | None
    vigencia_fim: date | None
    publicado_em: date | None


def _texto(valor: Any, limite: int | None = None) -> str | None:
    if valor is None:
        return None
    texto = " ".join(str(valor).split())
    if not texto:
        return None
    return texto[:limite] if limite else texto


def _data(valor: Any) -> date | None:
    """Datas do PNCP: "2026-11-30" ou "2026-12-01T00:00:18". Valor ilegível vira nulo."""
    if not valor:
        return None
    try:
        return date.fromisoformat(str(valor)[:10])
    except ValueError:
        return None


def _dinheiro(valor: Any) -> Decimal | None:
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, float):  # só acontece se alguém ler o JSON sem `ler_json`
        raise ErroPncp("Valor monetário lido como float: use pncp.ler_json.")
    try:
        numero = Decimal(str(valor))
    except ArithmeticError:
        return None
    return numero if numero.is_finite() and numero >= 0 else None


def _inteiro(valor: Any) -> int | None:
    return valor if isinstance(valor, int) and not isinstance(valor, bool) else None


def interpretar(registro: dict[str, Any]) -> ContratoPublicado:
    """Converte um registro da API. Recusa o que não tem identificação, órgão ou fornecedor."""
    orgao = registro.get("orgaoEntidade") or {}
    unidade = registro.get("unidadeOrgao") or {}
    controle = _texto(registro.get("numeroControlePNCP"), 80)
    orgao_cnpj = re.sub(r"\D", "", str(orgao.get("cnpj") or ""))
    fornecedor = re.sub(r"[^0-9A-Za-z]", "", str(registro.get("niFornecedor") or "")).upper()
    if not controle or len(orgao_cnpj) != 14 or not fornecedor:
        raise ErroPncp("Registro do PNCP sem número de controle, órgão ou fornecedor.")
    esfera = _texto(orgao.get("esferaId"), 1)
    return ContratoPublicado(
        numero_controle=controle,
        orgao_cnpj=orgao_cnpj,
        orgao_nome=_texto(orgao.get("razaoSocial"), 300) or "Órgão sem nome no PNCP",
        esfera=esfera.upper() if esfera else None,
        unidade_nome=_texto(unidade.get("nomeUnidade"), 300),
        uf=_texto(unidade.get("ufSigla"), 2),
        municipio=_texto(unidade.get("municipioNome"), 120),
        fornecedor_ni=fornecedor[:20],
        fornecedor_nome=_texto(registro.get("nomeRazaoSocialFornecedor"), 300),
        tipo_pessoa=_texto(registro.get("tipoPessoa"), 2),
        numero=_texto(registro.get("numeroContratoEmpenho"), 80),
        ano=_inteiro(registro.get("anoContrato")),
        sequencial=_inteiro(registro.get("sequencialContrato")),
        processo=_texto(registro.get("processo"), 120),
        objeto=_texto(registro.get("objetoContrato")),
        tipo_contrato=_texto((registro.get("tipoContrato") or {}).get("nome"), 80),
        categoria_processo=_texto((registro.get("categoriaProcesso") or {}).get("nome"), 120),
        valor_inicial=_dinheiro(registro.get("valorInicial")),
        valor_global=_dinheiro(registro.get("valorGlobal")),
        valor_parcela=_dinheiro(registro.get("valorParcela")),
        numero_parcelas=_inteiro(registro.get("numeroParcelas")),
        data_assinatura=_data(registro.get("dataAssinatura")),
        vigencia_inicio=_data(registro.get("dataVigenciaInicio")),
        vigencia_fim=_data(registro.get("dataVigenciaFim")),
        publicado_em=_data(registro.get("dataPublicacaoPncp")),
    )


# ------------------------------------------------------------------ fontes


class FontePncp(Protocol):
    def pagina(self, caminho: str, cnpj_orgao: str, inicio: date, fim: date, pagina: int) -> dict[str, Any] | None:
        """Uma página da consulta, ou None quando não há registros."""


class ClientePncp:
    """A API de verdade. Repete a consulta em falha passageira (rede, tempo esgotado, 5xx)."""

    def __init__(
        self,
        url: str,
        *,
        timeout_s: float = 90,
        tamanho_pagina: int = 100,
        transporte: httpx.BaseTransport | None = None,
        esperar: Callable[[float], None] = time.sleep,
    ) -> None:
        if not (10 <= tamanho_pagina <= PAGINA_MAXIMA):
            raise ErroPncp(f"PNCP_TAMANHO_PAGINA deve ficar entre 10 e {PAGINA_MAXIMA}.")
        self._url = url.rstrip("/")
        self._tamanho = tamanho_pagina
        self._esperar = esperar
        self._http = httpx.Client(
            timeout=httpx.Timeout(timeout_s, connect=20),
            transport=transporte,
            headers={"Accept": "application/json", "User-Agent": "equilibra-radar"},
        )

    def pagina(self, caminho: str, cnpj_orgao: str, inicio: date, fim: date, pagina: int) -> dict[str, Any] | None:
        parametros = {
            "dataInicial": f"{inicio:%Y%m%d}",
            "dataFinal": f"{fim:%Y%m%d}",
            "cnpjOrgao": cnpj_orgao,
            "pagina": pagina,
            "tamanhoPagina": self._tamanho,
        }
        ultimo_erro = "sem resposta"
        for tentativa in range(1, TENTATIVAS + 1):
            try:
                resposta = self._http.get(self._url + caminho, params=parametros)
            except httpx.HTTPError as erro:
                ultimo_erro = f"falha de rede ({type(erro).__name__})"
            else:
                if resposta.status_code == 204:
                    return None
                if resposta.status_code == 200:
                    try:
                        corpo = ler_json(resposta.content)
                    except ValueError as erro:
                        raise ErroPncp("O PNCP devolveu uma resposta que não é JSON.") from erro
                    if not isinstance(corpo, dict) or not isinstance(corpo.get("data"), list):
                        raise ErroPncp("O PNCP devolveu uma resposta em formato inesperado.")
                    return corpo
                if resposta.status_code < 500 and resposta.status_code != 429:
                    raise ErroPncp(f"O PNCP recusou a consulta ({resposta.status_code}): {_mensagem_da_api(resposta)}")
                ultimo_erro = f"HTTP {resposta.status_code}"
            if tentativa < TENTATIVAS:
                self._esperar(2.0 * tentativa)
        raise PncpIndisponivel(f"O PNCP não respondeu depois de {TENTATIVAS} tentativas: {ultimo_erro}.")

    def fechar(self) -> None:
        self._http.close()


def _mensagem_da_api(resposta: httpx.Response) -> str:
    try:
        corpo = resposta.json()
    except ValueError:
        return "sem detalhe"
    mensagem = corpo.get("message") if isinstance(corpo, dict) else None
    return _texto(mensagem, 200) or "sem detalhe"


class PncpGravado:
    """Respostas gravadas, para desenvolver e testar sem depender do PNCP.

    Lê `contratos_<CNPJ do órgão>.json` (um objeto com a lista `data`, no formato da API) e
    reproduz o que a API faria: filtra pelo período — data de publicação ou de atualização,
    conforme a consulta — e pagina. Proibido em produção (ver `Config.pncp_gravado`)."""

    def __init__(self, pasta: str | Path, tamanho_pagina: int = 100) -> None:
        self._pasta = Path(pasta)
        self._tamanho = tamanho_pagina

    def pagina(self, caminho: str, cnpj_orgao: str, inicio: date, fim: date, pagina: int) -> dict[str, Any] | None:
        if (fim - inicio).days > JANELA_MAXIMA_DIAS:
            raise ErroPncp("O PNCP recusou a consulta (422): Período maior que 365 dias.")
        arquivo = self._pasta / f"contratos_{cnpj_orgao}.json"
        if not arquivo.is_file():
            return None
        campo = "dataAtualizacaoGlobal" if caminho == POR_ATUALIZACAO else "dataPublicacaoPncp"
        registros = [
            r for r in ler_json(arquivo.read_bytes())["data"] if (d := _data(r.get(campo))) and inicio <= d <= fim
        ]
        if not registros:
            return None
        total = -(-len(registros) // self._tamanho)
        if pagina > total:
            raise ErroPncp(f"O PNCP recusou a consulta (400): Página {pagina} inexistente.")
        corte = registros[(pagina - 1) * self._tamanho : pagina * self._tamanho]
        return {
            "data": corte,
            "totalRegistros": len(registros),
            "totalPaginas": total,
            "numeroPagina": pagina,
            "paginasRestantes": total - pagina,
            "empty": False,
        }

    def fechar(self) -> None:
        pass


def criar_fonte(config: Config) -> ClientePncp | PncpGravado:
    if config.pncp_gravado():
        return PncpGravado(config.pncp_gravado_dir, config.pncp_tamanho_pagina)
    return ClientePncp(config.pncp_url, timeout_s=config.pncp_timeout_s, tamanho_pagina=config.pncp_tamanho_pagina)


# ------------------------------------------------------------------ consulta


def janelas(inicio: date, fim: date, dias: int = JANELA_MAXIMA_DIAS) -> Iterator[tuple[date, date]]:
    """Divide o período em janelas que a API aceita (no máximo 365 dias cada)."""
    if fim < inicio:
        raise ErroPncp("Período inválido: o fim é anterior ao início.")
    atual = inicio
    while atual <= fim:
        limite = min(atual + timedelta(days=dias), fim)
        yield atual, limite
        atual = limite + timedelta(days=1)


def contratos_do_orgao(
    fonte: FontePncp, cnpj_orgao: str, inicio: date, fim: date, caminho: str = POR_PUBLICACAO
) -> Iterator[tuple[ContratoPublicado | None, str | None]]:
    """Percorre todas as páginas de todas as janelas. Devolve (contrato, None) ou, para um
    registro que não pôde ser lido, (None, motivo) — um registro ruim não derruba a consulta.

    O PNCP devolve erro 500 em consultas pesadas (órgão grande, janela longa; visto em
    11/12/2026 na consulta por atualização). Quando uma janela não responde, ela é dividida
    ao meio e cada metade é consultada de novo, até a janela de um dia."""
    for de, ate in janelas(inicio, fim):
        yield from _da_janela(fonte, cnpj_orgao, de, ate, caminho)


def _da_janela(
    fonte: FontePncp, cnpj_orgao: str, de: date, ate: date, caminho: str
) -> list[tuple[ContratoPublicado | None, str | None]]:
    """Todos os registros de uma janela. A janela só é entregue inteira: se uma página falhar,
    nada dela é aproveitado e as duas metades são consultadas — assim nenhum registro sai repetido."""
    lidos: list[tuple[ContratoPublicado | None, str | None]] = []
    try:
        pagina = 1
        while True:
            corpo = fonte.pagina(caminho, cnpj_orgao, de, ate, pagina)
            if corpo is None:
                break
            for registro in corpo["data"]:
                try:
                    lidos.append((interpretar(registro), None))
                except ErroPncp as erro:
                    lidos.append((None, str(erro)))
            restantes = corpo.get("paginasRestantes")
            if not isinstance(restantes, int) or restantes <= 0:
                break
            pagina += 1
            if pagina > 10_000:  # trava contra uma resposta que nunca termina
                raise ErroPncp("O PNCP devolveu páginas demais para uma consulta só.")
    except PncpIndisponivel:
        if de >= ate:
            raise
        meio = de + (ate - de) // 2
        return _da_janela(fonte, cnpj_orgao, de, meio, caminho) + _da_janela(fonte, cnpj_orgao, meio + timedelta(days=1), ate, caminho)
    return lidos


# ------------------------------------------------------------------ sincronização


@dataclass(frozen=True)
class Sincronizacao:
    orgao_id: int
    orgao: str
    inicio: date | None = None
    fim: date | None = None
    novos: int = 0
    atualizados: int = 0
    ignorados: int = 0
    erro: str | None = None


def sincronizar_orgao(
    db: Session,
    fonte: FontePncp,
    orgao: Orgao,
    hoje: date,
    *,
    dias_iniciais: int = JANELA_MAXIMA_DIAS,
    usuario: Usuario | None = None,
    ip: str | None = None,
) -> Sincronizacao:
    """Baixa os contratos do órgão para `contratos_pncp`. Tudo ou nada: se a consulta falhar
    no meio, nada é gravado e a data da última sincronização não avança."""
    if not orgao.cnpj or not re.fullmatch(r"\d{14}", orgao.cnpj):
        return Sincronizacao(orgao.id, orgao.nome, erro="O órgão não tem CNPJ numérico cadastrado.")
    if orgao.pncp_sincronizado_ate is None:
        inicio, caminho = hoje - timedelta(days=max(1, dias_iniciais)), POR_PUBLICACAO
    else:
        inicio = min(orgao.pncp_sincronizado_ate, hoje) - timedelta(days=DIAS_DE_SOBREPOSICAO)
        caminho = POR_ATUALIZACAO
    novos = atualizados = ignorados = 0
    try:
        for publicado, _motivo in contratos_do_orgao(fonte, orgao.cnpj, inicio, hoje, caminho):
            if publicado is None or publicado.orgao_cnpj != orgao.cnpj:
                ignorados += 1
                continue
            existente = db.scalar(select(ContratoPncp).where(ContratoPncp.numero_controle == publicado.numero_controle))
            if existente is None:
                db.add(ContratoPncp(**asdict(publicado)))
                novos += 1
            else:
                for campo, valor in asdict(publicado).items():
                    setattr(existente, campo, valor)
                existente.consultado_em = agora_utc()
                atualizados += 1
            db.flush()
    except ErroPncp as erro:
        db.rollback()
        return Sincronizacao(orgao.id, orgao.nome, inicio, hoje, erro=str(erro))
    orgao.pncp_sincronizado_ate = hoje
    eventos.registrar(
        db,
        "PNCP_SINCRONIZADO",
        usuario=usuario,
        entidade="orgao",
        entidade_id=orgao.id,
        detalhes={"de": inicio.isoformat(), "ate": hoje.isoformat(), "novos": novos, "atualizados": atualizados, "ignorados": ignorados},
        ip=ip,
    )
    db.commit()
    return Sincronizacao(orgao.id, orgao.nome, inicio, hoje, novos, atualizados, ignorados)


def sincronizar_monitorados(db: Session, fonte: FontePncp, hoje: date, dias_iniciais: int = JANELA_MAXIMA_DIAS) -> list[Sincronizacao]:
    """Rotina diária do radar. A falha em um órgão não impede os demais."""
    orgaos = db.scalars(select(Orgao).where(Orgao.monitorado_pncp).order_by(Orgao.nome)).all()
    return [sincronizar_orgao(db, fonte, o, hoje, dias_iniciais=dias_iniciais) for o in orgaos]


# ------------------------------------------------------------------ busca e importação


def contratos_do_fornecedor(db: Session, cnpj: str, hoje: date, so_vigentes: bool = True) -> list[ContratoPncp]:
    """Contratos do fornecedor entre os já baixados dos órgãos monitorados."""
    consulta = select(ContratoPncp).where(ContratoPncp.fornecedor_ni == limpar_cnpj(cnpj))
    if so_vigentes:
        consulta = consulta.where(ContratoPncp.vigencia_fim >= hoje)
    return list(db.scalars(consulta.order_by(ContratoPncp.vigencia_fim, ContratoPncp.id)))


def meses_de_vigencia(inicio: date | None, fim: date | None) -> int | None:
    """Meses cheios entre o início e o fim da vigência (12 para um contrato de um ano)."""
    if inicio is None or fim is None or fim < inicio:
        return None
    fim_inclusivo = fim + timedelta(days=1)
    meses = (fim_inclusivo.year - inicio.year) * 12 + fim_inclusivo.month - inicio.month
    if fim_inclusivo.day < inicio.day:
        meses -= 1
    return meses if meses >= 1 else None


@dataclass(frozen=True)
class DadosDeImportacao:
    categoria: CategoriaContrato
    esfera: Esfera
    numero: str
    inicio_vigencia: date
    fim_vigencia: date
    valor_mensal: Decimal | None = None


def importar_contrato(
    db: Session, publicado: ContratoPncp, cliente: Cliente, dados: DadosDeImportacao, usuario: Usuario, ip: str | None = None
) -> Contrato:
    """Cria o contrato do cliente a partir do publicado no PNCP, com `id_pncp`. O órgão é
    localizado pelo CNPJ (ou cadastrado). O que o PNCP não informa — categoria, valor mensal —
    é confirmado por quem importa; o resto do cadastro é completado na tela do contrato."""
    if limpar_cnpj(cliente.cnpj) != publicado.fornecedor_ni:
        raise ErroPncp("O contrato publicado é de outro fornecedor: o CNPJ não é o do cliente.")
    if db.scalar(select(Contrato.id).where(Contrato.id_pncp == publicado.numero_controle)):
        raise ErroPncp("Este contrato do PNCP já foi importado.")
    if dados.fim_vigencia < dados.inicio_vigencia:
        raise ErroPncp("O fim da vigência não pode ser anterior ao início.")
    if not cnpj_valido(publicado.orgao_cnpj):
        raise ErroPncp("O CNPJ do órgão publicado no PNCP não é válido.")
    orgao = db.scalar(select(Orgao).where(Orgao.cnpj == publicado.orgao_cnpj))
    if orgao is None:
        orgao = Orgao(nome=publicado.orgao_nome[:200], cnpj=publicado.orgao_cnpj)
        if db.scalar(select(Orgao.id).where(Orgao.nome_chave == orgao.nome_chave)):
            raise ErroPncp(
                f"Já existe um órgão chamado “{orgao.nome}” com outro CNPJ (ou sem CNPJ). "
                "Corrija o cadastro de órgãos antes de importar."
            )
        db.add(orgao)
        db.flush()
        eventos.registrar(db, "ORGAO_CRIADO", usuario=usuario, entidade="orgao", entidade_id=orgao.id, detalhes={"via": "pncp"}, ip=ip)
    if db.scalar(
        select(Contrato.id).where(Contrato.cliente_id == cliente.id, Contrato.orgao_id == orgao.id, Contrato.numero == dados.numero)
    ):
        raise ErroPncp("O cliente já tem um contrato com este número neste órgão.")
    contrato = Contrato(
        cliente_id=cliente.id,
        orgao_id=orgao.id,
        unidade=(publicado.unidade_nome or "")[:200] or None,
        esfera=dados.esfera,
        numero=dados.numero,
        processo=(publicado.processo or "")[:80] or None,
        objeto=publicado.objeto or "Objeto não informado no PNCP",
        categoria=dados.categoria,
        valor_mensal=dados.valor_mensal,
        valor_global=arredondar(publicado.valor_global) if publicado.valor_global is not None else None,
        data_assinatura=publicado.data_assinatura,
        inicio_vigencia=dados.inicio_vigencia,
        fim_vigencia=dados.fim_vigencia,
        id_pncp=publicado.numero_controle,
    )
    db.add(contrato)
    db.flush()
    eventos.registrar(
        db,
        "CONTRATO_IMPORTADO_PNCP",
        usuario=usuario,
        entidade="contrato",
        entidade_id=contrato.id,
        detalhes={"id_pncp": publicado.numero_controle, "cliente_id": cliente.id},
        ip=ip,
    )
    db.commit()
    return contrato
