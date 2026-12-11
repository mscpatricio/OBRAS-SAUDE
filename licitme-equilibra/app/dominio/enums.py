"""Enumerações do modelo de dados (seção 4 do roteiro)."""

from __future__ import annotations

from enum import StrEnum


class _ComRotulo(StrEnum):
    """Enum cujo texto de tela vem de ROTULOS (definido no fim do módulo)."""

    @property
    def rotulo(self) -> str:
        return ROTULOS.get(self, self.value)


class Perfil(_ComRotulo):
    ADMIN = "admin"
    ANALISTA = "analista"
    COMERCIAL = "comercial"
    FINANCEIRO = "financeiro"


class Porte(_ComRotulo):
    MEI = "mei"
    ME = "me"
    EPP = "epp"
    DEMAIS = "demais"


class RegimeTributario(_ComRotulo):
    SIMPLES = "simples_nacional"
    PRESUMIDO = "lucro_presumido"
    REAL = "lucro_real"


class Esfera(_ComRotulo):
    FEDERAL = "federal"
    ESTADUAL = "estadual"
    MUNICIPAL = "municipal"


class CategoriaContrato(_ComRotulo):
    MAO_OBRA_DEDICADA = "mao_obra_dedicada"
    SAUDE = "saude"
    CONCESSAO = "concessao"
    OBRA = "obra"
    FORNECIMENTO = "fornecimento"


class Escala(_ComRotulo):
    E6X1 = "6x1"
    E5X2 = "5x2"
    E12X36 = "12x36"
    OUTRA = "outra"


class Produto(StrEnum):
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"
    P4 = "P4"
    P5 = "P5"
    P6 = "P6"

    @property
    def rotulo(self) -> str:
        return ROTULOS_PRODUTO[self]

    @property
    def de_carteira(self) -> bool:
        """P1 e P6 cobrem a carteira inteira do cliente; os demais, um contrato."""
        return self in (Produto.P1, Produto.P6)


ROTULOS_PRODUTO = {
    Produto.P1: "Raio-X de Equilíbrio",
    Produto.P2: "Dossiê de Repactuação",
    Produto.P3: "Dossiê de Revisão 6x1",
    Produto.P4: "Dossiê de Revisão Tributária",
    Produto.P5: "Reajuste Expresso",
    Produto.P6: "Gestão Contínua",
}


class StatusCaso(StrEnum):
    RASCUNHO = "RASCUNHO"
    AGUARDANDO_DOCUMENTOS = "AGUARDANDO_DOCUMENTOS"
    EXTRAINDO = "EXTRAINDO"
    VALIDACAO_CAMPOS = "VALIDACAO_CAMPOS"
    CALCULANDO = "CALCULANDO"
    REDIGINDO = "REDIGINDO"
    AUDITANDO = "AUDITANDO"
    REVISAO_HUMANA = "REVISAO_HUMANA"
    ENTREGUE = "ENTREGUE"
    PROTOCOLADO = "PROTOCOLADO"
    EM_DILIGENCIA = "EM_DILIGENCIA"
    DEFERIDO = "DEFERIDO"
    DEFERIDO_PARCIAL = "DEFERIDO_PARCIAL"
    INDEFERIDO = "INDEFERIDO"
    ADITIVO_PUBLICADO = "ADITIVO_PUBLICADO"
    EXITO_COBRADO = "EXITO_COBRADO"
    # Fora da lista do roteiro: caso abandonado antes do protocolo. Existe para que o prazo de
    # exclusão dos documentos brutos (LGPD) comece a contar também nos casos que não chegam ao fim.
    ENCERRADO_SEM_PROTOCOLO = "ENCERRADO_SEM_PROTOCOLO"

    @property
    def rotulo(self) -> str:
        return ROTULOS_STATUS[self]

    @property
    def final(self) -> bool:
        return self in (StatusCaso.INDEFERIDO, StatusCaso.EXITO_COBRADO, StatusCaso.ENCERRADO_SEM_PROTOCOLO)


ROTULOS_STATUS = {
    StatusCaso.RASCUNHO: "Rascunho",
    StatusCaso.AGUARDANDO_DOCUMENTOS: "Aguardando documentos",
    StatusCaso.EXTRAINDO: "Extraindo",
    StatusCaso.VALIDACAO_CAMPOS: "Validação de campos",
    StatusCaso.CALCULANDO: "Calculando",
    StatusCaso.REDIGINDO: "Redigindo",
    StatusCaso.AUDITANDO: "Auditando",
    StatusCaso.REVISAO_HUMANA: "Revisão humana",
    StatusCaso.ENTREGUE: "Entregue",
    StatusCaso.PROTOCOLADO: "Protocolado",
    StatusCaso.EM_DILIGENCIA: "Em diligência",
    StatusCaso.DEFERIDO: "Deferido",
    StatusCaso.DEFERIDO_PARCIAL: "Deferido parcialmente",
    StatusCaso.INDEFERIDO: "Indeferido",
    StatusCaso.ADITIVO_PUBLICADO: "Aditivo publicado",
    StatusCaso.EXITO_COBRADO: "Êxito cobrado",
    StatusCaso.ENCERRADO_SEM_PROTOCOLO: "Encerrado sem protocolo",
}


class TipoDocumento(StrEnum):
    CONTRATO = "contrato"
    ADITIVO = "aditivo"
    PLANILHA_PROPOSTA = "planilha_proposta"
    CCT = "cct"
    FOLHA = "folha"
    ESCALA = "escala"
    NOTA_FISCAL = "nota_fiscal"
    EDITAL = "edital"
    OUTRO = "outro"

    @property
    def rotulo(self) -> str:
        return ROTULOS_TIPO_DOCUMENTO[self]


ROTULOS_TIPO_DOCUMENTO = {
    TipoDocumento.CONTRATO: "Contrato",
    TipoDocumento.ADITIVO: "Termo aditivo",
    TipoDocumento.PLANILHA_PROPOSTA: "Planilha da proposta",
    TipoDocumento.CCT: "Convenção coletiva (CCT)",
    TipoDocumento.FOLHA: "Folha de pagamento",
    TipoDocumento.ESCALA: "Escala de trabalho",
    TipoDocumento.NOTA_FISCAL: "Nota fiscal",
    TipoDocumento.EDITAL: "Edital",
    TipoDocumento.OUTRO: "Outro",
}


class StatusDocumento(StrEnum):
    """Situação do documento na ingestão (Fase 3)."""

    NA_FILA = "na_fila"
    PROCESSANDO = "processando"
    AGUARDANDO_TIPO = "aguardando_tipo"  # classificação com confiança baixa: o analista confirma
    EXTRAIDO = "extraido"  # há campos aguardando validação humana
    VALIDADO = "validado"  # nenhum campo pendente
    SEM_EXTRACAO = "sem_extracao"  # tipo sem schema de extração: fica guardado
    FALHOU = "falhou"

    @property
    def rotulo(self) -> str:
        return ROTULOS_STATUS_DOCUMENTO[self]

    @property
    def em_andamento(self) -> bool:
        return self in (StatusDocumento.NA_FILA, StatusDocumento.PROCESSANDO)


ROTULOS_STATUS_DOCUMENTO = {
    StatusDocumento.NA_FILA: "Na fila",
    StatusDocumento.PROCESSANDO: "Processando",
    StatusDocumento.AGUARDANDO_TIPO: "Confirmar tipo",
    StatusDocumento.EXTRAIDO: "Validação pendente",
    StatusDocumento.VALIDADO: "Validado",
    StatusDocumento.SEM_EXTRACAO: "Guardado, sem extração",
    StatusDocumento.FALHOU: "Falhou",
}


class TipoDado(StrEnum):
    """Formato do valor de um campo extraído (sempre guardado como texto)."""

    TEXTO = "texto"
    DATA = "data"  # AAAA-MM-DD
    DINHEIRO = "dinheiro"  # decimal com ponto: "12345.67"
    PERCENTUAL = "percentual"  # decimal com ponto, sem o símbolo: "8.33"
    INTEIRO = "inteiro"
    DECIMAL = "decimal"


class TipoTexto(StrEnum):
    NOTA_TECNICA = "nota_tecnica"
    REQUERIMENTO = "requerimento"
    RESUMO = "resumo"
    APOSTILAMENTO = "apostilamento"  # minuta do termo de apostilamento: só no reajuste (P5)


class TipoAuditoria(StrEnum):
    DETERMINISTICA = "deterministica"
    IA = "ia"


class ResultadoAuditoria(StrEnum):
    APROVADO = "aprovado"
    REPROVADO = "reprovado"


class DecisaoAprovacao(StrEnum):
    APROVADO = "aprovado"
    REPROVADO = "reprovado"


class TipoCobranca(StrEnum):
    FIXO = "fixo"
    EXITO = "exito"
    MENSALIDADE = "mensalidade"


class StatusCobranca(StrEnum):
    PENDENTE = "pendente"
    PAGA = "paga"
    CANCELADA = "cancelada"


class EtapaFunil(_ComRotulo):
    """Funil comercial (CRM simples do roteiro, M7.4)."""

    PROSPECTADO = "prospectado"
    RAIO_X_ENVIADO = "raio_x_enviado"
    PROPOSTA_ENVIADA = "proposta_enviada"
    FECHADO = "fechado"
    PERDIDO = "perdido"

    @property
    def aberta(self) -> bool:
        return self not in (EtapaFunil.FECHADO, EtapaFunil.PERDIDO)


class TipoAlerta(_ComRotulo):
    PRAZO = "prazo"  # 90, 60 e 30 dias da data-limite de protocolo
    CCT_NOVA = "cct_nova"
    INDICE_NOVO = "indice_novo"
    CASO_NAO_ABERTO = "caso_nao_aberto"  # a rotina quis abrir um caso e foi barrada


class StatusAlerta(_ComRotulo):
    REGISTRADO = "registrado"  # nenhum canal de envio configurado: fica só no painel
    ENVIADO = "enviado"
    FALHOU = "falhou"


class Tributo(StrEnum):
    ISS = "ISS"
    PIS = "PIS"
    COFINS = "COFINS"
    CBS = "CBS"
    IBS = "IBS"


class ParametroLegal(_ComRotulo):
    """Parâmetros legais avulsos da base curada (Fase 6). O sistema não traz nenhum deles
    preenchido: a equipe cadastra o valor com a fonte e confere."""

    PROMULGACAO_JORNADA = "promulgacao_jornada"
    CARENCIA_TERCEIRIZADOS_MESES = "carencia_terceirizados_meses"
    LIMITE_HORAS_EXTRAS_SEMANA = "limite_horas_extras_semana"
    PRAZO_DECISAO_TRIBUTARIA_DIAS = "prazo_decisao_tributaria_dias"

    @property
    def e_data(self) -> bool:
        return self is ParametroLegal.PROMULGACAO_JORNADA

    @property
    def inteiro(self) -> bool:
        return self in (ParametroLegal.CARENCIA_TERCEIRIZADOS_MESES, ParametroLegal.PRAZO_DECISAO_TRIBUTARIA_DIAS)


class NomeIndice(_ComRotulo):
    IPCA = "IPCA"
    INPC = "INPC"
    IGPM = "IGP-M"
    INCC = "INCC"
    IST = "IST"


ROTULOS: dict[StrEnum, str] = {
    ParametroLegal.PROMULGACAO_JORNADA: "Data de promulgação da norma da nova jornada",
    ParametroLegal.CARENCIA_TERCEIRIZADOS_MESES: "Carência para terceirizados do poder público (meses)",
    ParametroLegal.LIMITE_HORAS_EXTRAS_SEMANA: "Limite semanal de horas extras por trabalhador (horas)",
    ParametroLegal.PRAZO_DECISAO_TRIBUTARIA_DIAS: "Prazo de decisão do órgão no pedido tributário (dias)",
    Perfil.ADMIN: "Admin",
    Perfil.ANALISTA: "Analista",
    Perfil.COMERCIAL: "Comercial",
    Perfil.FINANCEIRO: "Financeiro",
    Porte.MEI: "MEI",
    Porte.ME: "Microempresa",
    Porte.EPP: "Empresa de pequeno porte",
    Porte.DEMAIS: "Demais",
    RegimeTributario.SIMPLES: "Simples Nacional",
    RegimeTributario.PRESUMIDO: "Lucro presumido",
    RegimeTributario.REAL: "Lucro real",
    Esfera.FEDERAL: "Federal",
    Esfera.ESTADUAL: "Estadual",
    Esfera.MUNICIPAL: "Municipal",
    CategoriaContrato.MAO_OBRA_DEDICADA: "Mão de obra dedicada",
    CategoriaContrato.SAUDE: "Saúde",
    CategoriaContrato.CONCESSAO: "Concessão",
    CategoriaContrato.OBRA: "Obra",
    CategoriaContrato.FORNECIMENTO: "Fornecimento",
    Escala.OUTRA: "Outra",
    EtapaFunil.PROSPECTADO: "Prospectado",
    EtapaFunil.RAIO_X_ENVIADO: "Raio-X enviado",
    EtapaFunil.PROPOSTA_ENVIADA: "Proposta enviada",
    EtapaFunil.FECHADO: "Fechado",
    EtapaFunil.PERDIDO: "Perdido",
    TipoAlerta.PRAZO: "Prazo de protocolo",
    TipoAlerta.CCT_NOVA: "CCT nova",
    TipoAlerta.INDICE_NOVO: "Índice publicado",
    TipoAlerta.CASO_NAO_ABERTO: "Caso não aberto",
    StatusAlerta.REGISTRADO: "Só no painel",
    StatusAlerta.ENVIADO: "Enviado",
    StatusAlerta.FALHOU: "Falhou",
}

ROTULOS_TIPO_COBRANCA = {
    TipoCobranca.FIXO: "Parte fixa",
    TipoCobranca.EXITO: "Êxito",
    TipoCobranca.MENSALIDADE: "Mensalidade",
}
ROTULOS_STATUS_COBRANCA = {
    StatusCobranca.PENDENTE: "Em aberto",
    StatusCobranca.PAGA: "Paga",
    StatusCobranca.CANCELADA: "Cancelada",
}
