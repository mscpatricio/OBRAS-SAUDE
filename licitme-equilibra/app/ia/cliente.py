"""Cliente de IA: a API da Anthropic e a versão simulada usada em testes e demonstrações.

O resto do sistema só conhece `ClienteIA.gerar_json`, que devolve o texto JSON cru. Quem
valida esse JSON (Pydantic) e decide repetir a chamada é o classificador ou o extrator.

Retenção: as chamadas vão pela API comercial da Anthropic, cujos termos não usam os dados
para treinar modelos. O acordo de retenção zero (ZDR), quando houver, é configurado na
organização da chave — não há parâmetro de requisição para isso.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel

from app.config import Config

# Teto de saída. A extração de uma planilha com vários postos é longa, por isso a chamada
# real usa streaming (evita o tempo-limite HTTP) e um teto folgado.
MAX_TOKENS_EXTRACAO = 64_000
MAX_TOKENS_CLASSIFICACAO = 4_000


class ErroIA(Exception):
    """A IA não respondeu de forma utilizável; a mensagem pode ser mostrada ao analista."""


class ClienteIA(Protocol):
    simulado: bool

    def gerar_json(
        self,
        *,
        modelo: str,
        sistema: str,
        mensagem: str,
        formato: type[BaseModel],
        referencia: str,
        esforco: str = "medium",
        max_tokens: int = MAX_TOKENS_EXTRACAO,
    ) -> str:
        """Devolve o texto da resposta (um JSON no schema de `formato`).

        `referencia` identifica o documento (hash SHA-256); a API real não a usa."""
        ...


class ClienteAnthropic:
    simulado = False

    def __init__(self, api_key: str | None = None, **opcoes):
        import anthropic

        self._anthropic = anthropic
        # Sem chave explícita o SDK resolve a credencial pelo ambiente.
        # `opcoes` vai para o SDK (os testes passam um transporte HTTP falso).
        self._cliente = anthropic.Anthropic(api_key=api_key or None, **opcoes)

    def gerar_json(
        self,
        *,
        modelo: str,
        sistema: str,
        mensagem: str,
        formato: type[BaseModel],
        referencia: str,
        esforco: str = "medium",
        max_tokens: int = MAX_TOKENS_EXTRACAO,
    ) -> str:
        anthropic = self._anthropic
        try:
            with self._cliente.messages.stream(
                model=modelo,
                max_tokens=max_tokens,
                system=sistema,
                messages=[{"role": "user", "content": mensagem}],
                output_config={
                    "effort": esforco,
                    "format": {"type": "json_schema", "schema": anthropic.transform_schema(formato)},
                },
            ) as fluxo:
                resposta = fluxo.get_final_message()
        except anthropic.AuthenticationError as erro:
            raise ErroIA("A chave da API da Anthropic foi recusada (ANTHROPIC_API_KEY).") from erro
        except anthropic.PermissionDeniedError as erro:
            raise ErroIA("A chave da API não tem permissão para este modelo.") from erro
        except anthropic.NotFoundError as erro:
            raise ErroIA(f"Modelo de IA não encontrado: {modelo}.") from erro
        except anthropic.RateLimitError as erro:
            raise ErroIA("Limite de uso da API atingido. Tente reprocessar em alguns minutos.") from erro
        except anthropic.BadRequestError as erro:
            raise ErroIA(f"A API recusou a requisição: {erro.message}") from erro
        except anthropic.APIStatusError as erro:
            raise ErroIA(f"A API da Anthropic respondeu com erro {erro.status_code}. Tente reprocessar.") from erro
        except anthropic.APIConnectionError as erro:
            raise ErroIA("Não foi possível conectar à API da Anthropic. Tente reprocessar.") from erro

        if resposta.stop_reason == "refusal":
            raise ErroIA("A IA recusou processar este documento. Preencha os campos manualmente.")
        if resposta.stop_reason == "max_tokens":
            raise ErroIA("A resposta da IA foi cortada por tamanho. Divida o documento e envie as partes.")
        texto = next((bloco.text for bloco in resposta.content if bloco.type == "text"), None)
        if not texto:
            raise ErroIA("A IA devolveu uma resposta vazia. Tente reprocessar.")
        return texto


class ClienteSimulado:
    """IA de mentira para testes e demonstração: devolve JSON fixo, gravado em arquivos.

    A pasta tem um `indice.json` ({hash SHA-256 do arquivo: nome}) e, para cada nome,
    `<nome>.classificacao.json` e `<nome>.extracao.json`. Documento fora do índice recebe
    a resposta honesta de quem não leu nada: tipo "outro" com confiança zero e todos os
    campos ausentes — o analista preenche à mão.

    Para o redator e o auditor há um arquivo por papel: `redator.nota_tecnica.json`,
    `redator.requerimento.json`, `redator.resumo.json` e `auditor.json` (repactuação) e, para
    os outros módulos, `redator.<módulo>.<texto>.json` e `auditor.<módulo>.json` (módulos:
    `6x1` e `tributario`). São textos de demonstração escritos à mão, só com marcadores — não
    medem a redação de um modelo real.
    """

    simulado = True

    def __init__(self, pasta: str | Path):
        self._pasta = Path(pasta)
        indice = self._pasta / "indice.json"
        self._indice: dict[str, str] = json.loads(indice.read_text("utf-8")) if indice.exists() else {}

    def gerar_json(
        self,
        *,
        modelo: str,
        sistema: str,
        mensagem: str,
        formato: type[BaseModel],
        referencia: str,
        esforco: str = "medium",
        max_tokens: int = MAX_TOKENS_EXTRACAO,
    ) -> str:
        from app.ingestao.classificador import Classificacao

        # Redator e auditor (Fase 4): a referência diz o papel, não um documento.
        if referencia == "auditor" or referencia.startswith(("redator:", "auditor:")):
            arquivo = self._pasta / (referencia.replace(":", ".") + ".json")
            if not arquivo.exists():
                raise ErroIA(f"A IA simulada não tem resposta gravada para “{referencia}” ({arquivo.name}).")
            return arquivo.read_text("utf-8")

        papel = "classificacao" if formato is Classificacao else "extracao"
        nome = self._indice.get(referencia)
        arquivo = self._pasta / f"{nome}.{papel}.json" if nome else None
        if arquivo is not None and arquivo.exists():
            return arquivo.read_text("utf-8")
        if formato is Classificacao:
            return json.dumps({"tipo": "outro", "confianca": 0.0})
        return formato.vazio().model_dump_json()  # type: ignore[attr-defined]


def criar_cliente(config: Config) -> ClienteIA:
    if config.ia_simulada():
        return ClienteSimulado(config.ia_simulada_dir)
    return ClienteAnthropic(config.anthropic_api_key)
