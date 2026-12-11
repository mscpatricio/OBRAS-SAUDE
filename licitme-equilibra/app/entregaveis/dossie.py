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
from app.motor.repactuacao import aplicar_cct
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
    modulo: Any  # app.servicos.calculo.Modulo: o que muda de um produto para outro
    resultado: Any  # ResultadoRepactuacao, ResultadoDimensionamento, ResultadoTributario ou ResultadoReajuste
    entrada: dict[str, Any]  # argumentos do motor, com origem
    postos_depois: tuple[PostoPlanilha, ...]  # só na repactuação: a planilha com a CCT nova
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
        return self.modulo.titulo

    @property
    def fundamento(self) -> str:
        """A linha "Fundamento" da capa: o fato que motiva o pedido, com as datas do motor."""
        m = self.marcadores
        if self.modulo.sufixo == "6x1":
            return f"nova jornada máxima de trabalho, com dimensionamento dos postos na data de {m['data_referencia'].valor}"
        if self.modulo.sufixo == "tributario":
            return f"mudança da carga tributária sobre o preço, com as alíquotas de {m['ano_referencia'].valor}"
        if self.modulo.sufixo == "reajuste":
            return (
                f"variação do {m['indice_nome'].valor} de {m['indice_competencia_inicial'].valor} a "
                f"{m['indice_competencia_final'].valor}, com data-base em {m['data_base'].valor}"
            )
        return f"convenção coletiva de trabalho com data-base em {m['data_base_cct'].valor}"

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


ROMANOS = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV", "XVI")


def anexos_do_caso(caso: Caso, cofre, tipos: tuple[TipoDocumento, ...]) -> list[Anexo]:
    """Os documentos validados dos tipos que o módulo junta (contrato, aditivos, planilha da
    proposta e, na repactuação, a CCT). Folha de pagamento, escala e demais documentos com
    dados pessoais nunca vão para o dossiê."""
    anexos = []
    for tipo in tipos:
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
        modulo = servico_calculo.modulo_do_calculo(calculo)
        resultado = servico_calculo.refazer(calculo)
        entrada = modulo.de_json(calculo.entrada_json["motor"])
        postos_depois: tuple[PostoPlanilha, ...] = ()
        if modulo is servico_calculo.REPACTUACAO:
            postos_depois, _ = aplicar_cct(entrada["postos"], entrada["alteracoes"])
    except (ErroDeCaso, ErroDeCalculo) as erro:
        raise ErroDeEntregavel(str(erro)) from erro
    marcadores = mk.marcadores_do_caso(caso, calculo, resultado)

    finais: dict[TipoTexto, str] = {}
    citadas: list[str] = []
    for tipo in modulo.tipos_de_texto:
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
        modulo=modulo,
        resultado=resultado,
        entrada=entrada,
        postos_depois=postos_depois,
        marcadores=marcadores,
        normas=normas,
        textos=finais,
        versoes={tipo: textos[tipo].versao for tipo in modulo.tipos_de_texto},
        anexos=anexos_do_caso(caso, cofre, modulo.tipos_de_anexo),
        hoje=hoje,
        gerado_em=agora_utc(),
        minuta=minuta,
        aprovacao=aprovacao,
        chance=chance,
        normas_citadas=[normas[c] for c in citadas],
    )
