"""O dossiê em memória: tudo o que os geradores de arquivo precisam, já conferido.

Os números vêm do motor, refeito sobre a entrada gravada; os textos, dos modelos com
marcadores, já trocados; as normas, da base curada. Nenhum gerador consulta outra fonte.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

from app.db.models import Aprovacao, Calculo, Caso, Norma, agora_utc
from app.dominio.enums import StatusDocumento, TipoDocumento, TipoTexto
from app.motor.base import ErroDeCalculo
from app.motor.planilha_in05 import PostoPlanilha
from app.motor.repactuacao import ResultadoRepactuacao, aplicar_cct
from app.motor.serial import repactuacao_de_json
from app.redator.marcadores import Marcador

IDENTIDADE = "LICITME ADMTEC"
IDENTIDADE_DESCRICAO = "Licitações, contratos e reequilíbrio econômico-financeiro"
IDENTIDADE_ENDERECO = "Av. Silas Salgado, 3536, Santa Rita, Macapá-AP"
ROTULOS_CHANCE = {"alta": "Alta", "media": "Média", "baixa": "Baixa"}


@dataclass(frozen=True)
class Anexo:
    titulo: str  # "Contrato"
    nome_arquivo: str
    formato: str  # pdf | png | jpeg
    conteudo: bytes


@dataclass
class Dossie:
    caso: Caso
    calculo: Calculo
    resultado: ResultadoRepactuacao
    entrada: dict[str, Any]  # argumentos do motor (postos, alteracoes, datas), com origem
    postos_depois: tuple[PostoPlanilha, ...]
    marcadores: dict[str, Marcador]
    normas: dict[str, Norma]
    textos: dict[TipoTexto, str]  # Markdown final, marcadores já trocados
    versoes: dict[TipoTexto, int]
    anexos: list[Anexo]
    hoje: date
    gerado_em: datetime
    minuta: bool = True
    aprovacao: Aprovacao | None = None
    chance: str | None = None
    normas_citadas: list[Norma] = field(default_factory=list)

    @property
    def titulo(self) -> str:
        return "Dossiê de repactuação"

    @property
    def contrato_rotulo(self) -> str:
        contrato = self.caso.contrato
        return f"Contrato nº {contrato.numero}" if contrato else "Carteira de contratos"

    @property
    def chance_rotulo(self) -> str:
        return ROTULOS_CHANCE.get(self.chance or "", "A definir")


# ------------------------------------------------------------------ montagem


class ErroDeEntregavel(Exception):
    """O dossiê não pôde ser montado; a mensagem pode ser mostrada ao analista."""


TIPOS_DE_ANEXO = (TipoDocumento.CONTRATO, TipoDocumento.ADITIVO, TipoDocumento.PLANILHA_PROPOSTA, TipoDocumento.CCT)
ROMANOS = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV", "XVI")


def anexos_do_caso(caso: Caso, cofre) -> list[Anexo]:
    """Contrato, aditivos, planilha da proposta e CCT validados. Folha de pagamento e demais
    documentos com dados pessoais nunca vão para o dossiê."""
    anexos = []
    for tipo in TIPOS_DE_ANEXO:
        for doc in caso.documentos:
            if doc.tipo is not tipo or doc.status is not StatusDocumento.VALIDADO or doc.excluido_em is not None:
                continue
            if doc.arquivo_cifrado is None:
                raise ErroDeEntregavel(f"O arquivo do anexo “{doc.nome_arquivo}” não está mais guardado.")
            if len(anexos) == len(ROMANOS):
                raise ErroDeEntregavel(f"O dossiê comporta até {len(ROMANOS)} anexos.")
            titulo = f"Anexo {ROMANOS[len(anexos)]} — {tipo.rotulo}"
            anexos.append(Anexo(titulo, doc.nome_arquivo, doc.formato, cofre.decifrar(doc.arquivo_cifrado)))
    return anexos


def montar_dossie(
    caso: Caso,
    calculo: Calculo,
    textos: dict[TipoTexto, Any],
    normas: dict[str, Norma],
    cofre,
    hoje: date,
    *,
    minuta: bool = True,
    aprovacao: Aprovacao | None = None,
    chance: str | None = None,
) -> Dossie:
    """Reúne tudo. `textos` são as versões atuais (objetos `Texto`); `normas`, as permitidas
    hoje. Levanta `ErroDeEntregavel` se faltar texto ou se algum marcador não puder ser trocado."""
    from app.redator import marcadores as mk
    from app.servicos import calculo as servico_calculo
    from app.servicos.casos import ErroDeCaso

    try:
        resultado = servico_calculo.refazer(calculo)
        entrada = repactuacao_de_json(calculo.entrada_json["motor"])
        postos_depois, _ = aplicar_cct(entrada["postos"], entrada["alteracoes"])
    except (ErroDeCaso, ErroDeCalculo) as erro:
        raise ErroDeEntregavel(str(erro)) from erro
    marcadores = mk.marcadores_do_caso(caso, calculo, resultado)

    finais: dict[TipoTexto, str] = {}
    citadas: list[str] = []
    for tipo in TipoTexto:
        texto = textos.get(tipo)
        if texto is None:
            raise ErroDeEntregavel(f"Falta o texto “{tipo.value}”.")
        try:
            finais[tipo] = mk.substituir(texto.conteudo_md, marcadores, normas, mk.escapar_markdown)
        except mk.ErroDeMarcador as erro:
            raise ErroDeEntregavel(f"Texto “{tipo.value}”: {erro}") from erro
        citadas += [c for c in mk.normas_citadas(texto.conteudo_md) if c not in citadas]

    return Dossie(
        caso=caso,
        calculo=calculo,
        resultado=resultado,
        entrada=entrada,
        postos_depois=postos_depois,
        marcadores=marcadores,
        normas=normas,
        textos=finais,
        versoes={tipo: textos[tipo].versao for tipo in TipoTexto},
        anexos=anexos_do_caso(caso, cofre),
        hoje=hoje,
        gerado_em=agora_utc(),
        minuta=minuta,
        aprovacao=aprovacao,
        chance=chance,
        normas_citadas=[normas[c] for c in citadas],
    )
