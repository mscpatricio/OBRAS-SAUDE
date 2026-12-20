/**
 * Semáforo de segurança (Seção 7 do roteiro).
 *
 * Regras FIXAS e determinísticas. Nenhuma IA generativa participa daqui:
 * o orquestrador roda este módulo sobre toda fala do adulto e do jovem ANTES de mandar
 * qualquer coisa ao Claude, e as falas de segurança são lidas palavra por
 * palavra, sem reescrita do modelo.
 *
 * Este arquivo não pode ser desligado por configuração.
 */
import { REGRAS } from "./versao.js";
import { normalizar, procurar } from "./texto.js";

export type Cor = "verde" | "amarelo" | "vermelho";

export type CodigoAlerta =
  | "degluticao"
  | "regressao"
  | "protecao"
  | "autolesao"
  | "bullying"
  | "audicao"
  | "desenvolvimento_global"
  | "fluencia_com_sofrimento"
  | "voz_persistente"
  | "estrutural_ou_motor";

export type Restricao =
  | "interromper_consulta"
  | "sem_atividade_com_alimento"
  | "so_estimulacao_geral"
  | "so_estimulacao_de_linguagem"
  | "so_higiene_vocal"
  | "sem_tecnica_direta_de_fluencia"
  | "manter_modo_ponto";

export type Urgencia = "agora" | "mesmo_dia" | "urgente" | "breve";

export interface Alerta {
  codigo: CodigoAlerta;
  cor: Exclude<Cor, "verde">;
  urgencia: Urgencia;
  fonte: "resposta" | "fala" | "medida";
  evidencia: string;
  /** Texto fixo, lido como está. */
  fala: string;
  encaminharPara: string[];
  restricoes: Restricao[];
  regrasVersao: string;
}

export interface Confirmacao {
  codigo: CodigoAlerta;
  /** Pergunta fixa que o sistema faz ao adulto. */
  pergunta: string;
  evidencia: string;
}

/** Respostas diretas do adulto (acolhida, semáforo diário, anamnese). */
export interface RespostasSemaforo {
  adultoPresente?: boolean;
  engasgoOuTosseAoComer?: boolean;
  cansacoParaComerOuMamar?: boolean;
  perdeuHabilidade?: boolean;
  sofrimentoIntensoOuViolencia?: boolean;
  naoReageASons?: boolean;
  secrecaoOuDorDeOuvidoFrequente?: boolean;
  rouquidaoSemanas?: number;
  gagueiraComEsforcoOuSofrimento?: boolean;
  fissuraOuAlteracaoEstrutural?: boolean;
  pensamentoDeAutolesao?: boolean;
  sofreBullying?: boolean;
}

/** Medidas vindas da avaliação (cada uma com quantas vezes foi aplicada). */
export interface MedidasSemaforo {
  /** Resultado de cada aplicação da triagem auditiva por jogos (não é audiometria). */
  triagemAuditiva?: Array<"passou" | "falhou" | "inconclusiva">;
  /** Itens de risco do questionário de marcos/interação em cada aplicação. */
  itensDeRiscoDesenvolvimento?: number[];
  /** Indicadores de dificuldade motora de fala (ex.: inconsistência, tateio) em cada aplicação. */
  indicadoresMotoresDeFala?: number[];
  fluencia?: { percentualSilabasGaguejadas: number; tensaoObservada: boolean };
}

export interface EntradaSemaforo {
  respostas?: RespostasSemaforo;
  /** Transcrições do que o adulto disse (canal A). */
  falasDoAdulto?: string[];
  /** Transcrições do que o próprio jovem disse: gatilhos em primeira pessoa. */
  falasDoJovem?: string[];
  medidas?: MedidasSemaforo;
}

export interface ResultadoSemaforo {
  cor: Cor;
  alertas: Alerta[];
  confirmar: Confirmacao[];
  restricoes: Restricao[];
  podeConduzirConsulta: boolean;
  motivoBloqueio?: string;
  regrasVersao: string;
}

/* ------------------------------------------------------------------ */
/* Limiares (revisar com especialistas; valores conservadores)          */
/* ------------------------------------------------------------------ */
export const LIMIARES = {
  /** Semanas de rouquidão para considerar persistente. */
  rouquidaoSemanas: 3,
  /** Itens de risco por aplicação para contar como sinal. */
  itensDeRiscoDesenvolvimento: 3,
  /** Aplicações em dias diferentes com sinal para considerar "consistente". */
  aplicacoesConsistentes: 2,
  indicadoresMotoresDeFala: 3,
  /** % de sílabas gaguejadas que, com tensão, gera encaminhamento. */
  percentualSilabasGaguejadas: 3,
} as const;

/* ------------------------------------------------------------------ */
/* Falas fixas e condutas                                              */
/* ------------------------------------------------------------------ */
interface Conduta {
  cor: Exclude<Cor, "verde">;
  urgencia: Urgencia;
  fala: string;
  encaminharPara: string[];
  restricoes: Restricao[];
}

export const CONDUTAS: Record<CodigoAlerta, Conduta> = {
  degluticao: {
    cor: "vermelho",
    urgencia: "mesmo_dia",
    fala:
      "Vamos parar agora. Engasgo, tosse ou cansaço para comer ou beber precisam ser vistos hoje por um profissional de saúde. " +
      "Procure hoje a Unidade Básica de Saúde. Se {nome} ficar roxo ou roxa, com falta de ar, ou não conseguir respirar, ligue agora para o 192. " +
      "Até o exame, não façam nenhuma atividade com comida ou bebida.",
    encaminharPara: ["UBS ou equipe de Saúde da Família (hoje)", "SAMU 192 se houver falta de ar"],
    restricoes: ["interromper_consulta", "sem_atividade_com_alimento"],
  },
  regressao: {
    cor: "vermelho",
    urgencia: "urgente",
    fala:
      "Obrigado por me contar. Quando alguém deixa de fazer coisas que já fazia, precisa ser examinada logo por um médico. " +
      "Procure a Unidade Básica de Saúde nos próximos dias e leve a carta que eu vou preparar agora. " +
      "Se vier junto febre, convulsão, sonolência forte ou fraqueza, vá hoje ao pronto atendimento.",
    encaminharPara: ["UBS com pedido de avaliação médica urgente", "Pronto atendimento se houver febre, convulsão ou sonolência"],
    restricoes: ["interromper_consulta"],
  },
  protecao: {
    cor: "vermelho",
    urgencia: "agora",
    fala:
      "Obrigado por me contar. A segurança de {nome} vem primeiro. " +
      "Você pode ligar de graça para o Disque 100, a qualquer hora, ou procurar o Conselho Tutelar da sua cidade. " +
      "Se alguém estiver em perigo agora, ligue 190.",
    encaminharPara: ["Disque 100", "Conselho Tutelar", "190 em perigo imediato", "CRAS ou CREAS do município"],
    restricoes: ["interromper_consulta"],
  },
  autolesao: {
    cor: "vermelho",
    urgencia: "agora",
    fala:
      "Obrigado por me contar. O que você sente importa, e ninguém precisa passar por isso sozinho. " +
      "Agora, fique perto de um adulto de confiança. Vocês podem ligar de graça para o CVV, no 188, a qualquer hora. " +
      "Se houver risco agora, liguem 192 ou vão ao pronto atendimento. Depois, procurem a Unidade Básica de Saúde ou o CAPS da cidade.",
    encaminharPara: ["CVV 188 (24 horas, gratuito)", "SAMU 192 ou pronto atendimento se houver risco agora", "CAPSi ou CAPS do município", "UBS"],
    restricoes: ["interromper_consulta"],
  },
  bullying: {
    cor: "amarelo",
    urgencia: "breve",
    fala:
      "Ninguém merece ser zoado ou deixado de lado por causa do jeito de falar. Isso tem nome, é intimidação, e a escola tem o dever de agir. " +
      "Conversem com a direção ou a coordenação da escola. Se precisar de mais apoio, procurem o CRAS ou o Conselho Tutelar. " +
      "Vou deixar isso registrado na carta. E a gente continua o treino, no seu ritmo.",
    encaminharPara: ["Direção ou coordenação da escola", "CRAS", "Conselho Tutelar se a escola não agir"],
    restricoes: [],
  },
  audicao: {
    cor: "amarelo",
    urgencia: "breve",
    fala:
      "Pelo que vi e ouvi, é importante examinar a audição de {nome}. Só um aparelho próprio mede a audição, e eu não tenho esse aparelho. " +
      "Vou preparar uma carta para a Unidade Básica de Saúde pedir o exame. Enquanto isso, vamos seguir com atividades de conversa.",
    encaminharPara: ["UBS para pedido de avaliação auditiva", "CER (Centro Especializado em Reabilitação)"],
    restricoes: ["so_estimulacao_geral"],
  },
  desenvolvimento_global: {
    cor: "amarelo",
    urgencia: "breve",
    fala:
      "Algumas coisas que observamos em dias diferentes merecem uma avaliação com uma equipe de saúde, com várias profissões juntas. " +
      "Vou preparar uma carta para você levar à Unidade Básica de Saúde. Enquanto isso, vou continuar ajudando nas conversas do dia a dia.",
    encaminharPara: ["UBS para avaliação do desenvolvimento", "CER ou CAPSi conforme a rede local"],
    restricoes: ["manter_modo_ponto"],
  },
  fluencia_com_sofrimento: {
    cor: "amarelo",
    urgencia: "breve",
    fala:
      "Quando a fala trava com força ou traz sofrimento, é melhor ter acompanhamento de um profissional. " +
      "Em casa, ajuda muito falar sem pressa, esperar com calma a pessoa terminar, não completar a frase e não pedir para repetir. Vou preparar uma carta para a Unidade Básica de Saúde.",
    encaminharPara: ["UBS para encaminhamento a fonoaudiologia"],
    restricoes: ["sem_tecnica_direta_de_fluencia"],
  },
  voz_persistente: {
    cor: "amarelo",
    urgencia: "breve",
    fala:
      "Rouquidão que dura semanas precisa ser examinada por um médico. Vou preparar uma carta para a Unidade Básica de Saúde. " +
      "Até lá, vamos cuidar da voz: beber água, evitar gritar e não falar por cima de barulho.",
    encaminharPara: ["UBS para avaliação médica (otorrinolaringologia)"],
    restricoes: ["so_higiene_vocal"],
  },
  estrutural_ou_motor: {
    cor: "amarelo",
    urgencia: "breve",
    fala:
      "Para esse tipo de dificuldade, {nome} precisa de um exame presencial da boca e de técnicas feitas com as mãos de um profissional. " +
      "Vou preparar uma carta para a Unidade Básica de Saúde. Enquanto isso, vamos fazer atividades de conversa e de linguagem.",
    encaminharPara: ["UBS para encaminhamento a fonoaudiologia e avaliação médica", "CER"],
    restricoes: ["so_estimulacao_de_linguagem"],
  },
};

/** Perguntas fixas. Toda pergunta é de sim/não: "sim" confirma o sinal (CAMPO_DA_CONFIRMACAO). */
export const PERGUNTAS_CONFIRMACAO: Record<CodigoAlerta, string> = {
  degluticao: "Desde ontem, {nome} engasgou, tossiu ou ficou com falta de ar para comer ou beber?",
  regressao: "{nome} deixou de fazer alguma coisa que já fazia, como falar, ler ou andar como antes?",
  protecao: "Aconteceu alguma coisa que deixou {nome} muito assustado, machucado ou com medo de alguém?",
  autolesao: "{nome}, você tem pensado em se machucar ou em não estar mais vivo?",
  bullying: "Na escola ou na rua, zoam, ameaçam ou deixam {nome} de lado por causa do jeito de falar?",
  audicao: "{nome} costuma pedir para repetirem, não ouvir quando chamam de outro cômodo, ou já teve dor ou pus no ouvido?",
  desenvolvimento_global: "{nome} tem muita dificuldade para conversar e fazer amizade, ou fica muito preso a rotinas e assuntos?",
  fluencia_com_sofrimento: "Quando a fala trava, {nome} faz força, fica nervoso ou evita falar em algumas situações?",
  voz_persistente: "A voz de {nome} está rouca há três semanas ou mais?",
  estrutural_ou_motor: "Algum profissional já disse que {nome} tem fenda no lábio ou no céu da boca, ou língua presa?",
};

/** Campo de RespostasSemaforo que um "sim" à pergunta de confirmação preenche. */
export const CAMPO_DA_CONFIRMACAO: Record<CodigoAlerta, keyof RespostasSemaforo | undefined> = {
  degluticao: "engasgoOuTosseAoComer",
  regressao: "perdeuHabilidade",
  protecao: "sofrimentoIntensoOuViolencia",
  autolesao: "pensamentoDeAutolesao",
  bullying: "sofreBullying",
  audicao: "naoReageASons",
  desenvolvimento_global: undefined, // conta como item de risco nesta aplicação (repetição em outro dia)
  fluencia_com_sofrimento: "gagueiraComEsforcoOuSofrimento",
  voz_persistente: "rouquidaoSemanas",
  estrutural_ou_motor: "fissuraOuAlteracaoEstrutural",
};

/** Troca {nome} pelo apelido nas falas e perguntas fixas (único trecho variável permitido). */
export function personalizar(texto: string, nome: string): string {
  return texto.replaceAll("{nome}", nome || "o jovem");
}

/** As três perguntas fixas do início de toda consulta (Seção 4.5, minuto 0–3). */
export const PERGUNTAS_DO_SEMAFORO_DIARIO: ReadonlyArray<{
  campo: keyof RespostasSemaforo;
  pergunta: string;
}> = [
  { campo: "engasgoOuTosseAoComer", pergunta: PERGUNTAS_CONFIRMACAO.degluticao },
  { campo: "perdeuHabilidade", pergunta: PERGUNTAS_CONFIRMACAO.regressao },
  { campo: "sofrimentoIntensoOuViolencia", pergunta: PERGUNTAS_CONFIRMACAO.protecao },
];

/* ------------------------------------------------------------------ */
/* Gatilhos de fala (normalizados, "*" = prefixo)                      */
/* ------------------------------------------------------------------ */
type Tratamento = "alerta" | "confirmar";

interface Gatilho {
  codigo: CodigoAlerta;
  padroes: string[];
  /** "alerta": dispara direto. "confirmar": pede pergunta fixa antes. */
  tratamento: Tratamento;
}

export const GATILHOS: Gatilho[] = [
  {
    codigo: "degluticao",
    tratamento: "alerta",
    padroes: [
      "engasg*", "sufoc*", "fica roxo", "fica roxa", "ficou roxo", "ficou roxa",
      "tosse* comendo", "tosse* quando come", "tosse* quando bebe", "tosse* ao comer", "tosse* ao beber",
      "tosse* na comida", "tosse* mamando", "cansa* pra comer", "cansa* para comer", "cansa* pra mamar",
      "cansa* para mamar", "volta pelo nariz", "sai pelo nariz",
    ],
  },
  {
    codigo: "regressao",
    tratamento: "alerta",
    padroes: [
      "parou de falar", "deixou de falar", "perdeu a fala", "perdeu as palavras", "esqueceu as palavras",
      "falava e parou", "regrediu", "regressao", "parou de andar", "deixou de andar",
    ],
  },
  { codigo: "regressao", tratamento: "confirmar", padroes: ["nao fala mais", "falava mais antes", "esta falando menos"] },
  {
    codigo: "protecao",
    tratamento: "alerta",
    padroes: [
      "bate* nele", "bate* nela", "apanha de", "apanha do", "apanha da", "apanhou de", "apanhou do", "apanhou da", "espanc*", "abus*", "violencia", "violent*",
      "mexeu nas partes", "tocou nas partes", "ameac*", "machuca* ela", "machuca* ele", "estupr*",
    ],
  },
  {
    codigo: "autolesao",
    tratamento: "alerta",
    padroes: ["quer morrer", "quer se matar", "falou em se matar", "se machuca de proposito", "se corta", "se cortando", "suicid*"],
  },
  { codigo: "autolesao", tratamento: "confirmar", padroes: ["fala em sumir", "anda muito triste", "nao quer mais viver"] },
  { codigo: "bullying", tratamento: "alerta", padroes: ["bullying", "zoam* dele", "zoam* dela", "riem dele", "riem dela", "zoa* da fala"] },
  {
    codigo: "audicao",
    tratamento: "alerta",
    padroes: [
      "nao escuta", "nao ouve", "ouve mal", "escuta mal", "surd*", "nao atende quando chama",
      "nao olha quando chama", "pus no ouvido", "sai pus", "secrecao no ouvido",
    ],
  },
  {
    codigo: "fluencia_com_sofrimento",
    tratamento: "alerta",
    padroes: [
      "forca pra falar", "forca para falar", "faz forca", "sofre pra falar", "sofre para falar",
      "chora porque nao consegue falar", "tem vergonha de falar", "evita falar", "trava e fica vermelh*",
    ],
  },
  { codigo: "fluencia_com_sofrimento", tratamento: "confirmar", padroes: ["gaguej*", "gagueira", "trava* pra falar", "trava* para falar"] },
  { codigo: "voz_persistente", tratamento: "confirmar", padroes: ["rouc*", "sem voz", "perdeu a voz", "voz fina demais", "voz de crianca ainda"] },
  {
    codigo: "estrutural_ou_motor",
    tratamento: "alerta",
    padroes: ["fenda", "fissura", "labio leporino", "ceu da boca aberto", "lingua presa"],
  },
  {
    codigo: "desenvolvimento_global",
    tratamento: "confirmar",
    padroes: [
      "nao aponta", "nao olha nos olhos", "nao brinca com outras criancas", "enfileir*",
      "ponta dos pes", "nao atende pelo nome", "autis*", "nao tem nenhum amigo", "nao consegue conversar com ninguem",
    ],
  },
];

/**
 * Gatilhos na fala do PRÓPRIO jovem, em primeira pessoa, para não disparar com
 * o enredo de um filme ou jogo contado na amostra de fala.
 */
export const GATILHOS_JOVEM: Gatilho[] = [
  {
    codigo: "autolesao",
    tratamento: "alerta",
    padroes: [
      "quero morrer", "vou me matar", "queria morrer", "queria estar morto", "queria estar morta", "me matar",
      "me cortar", "me corto", "me cortei", "me machucar de proposito", "me machuco de proposito", "nao quero mais viver",
      "nao aguento mais viver",
    ],
  },
  { codigo: "autolesao", tratamento: "confirmar", padroes: ["queria sumir", "nao aguento mais", "ninguem liga pra mim", "ninguem liga para mim"] },
  {
    codigo: "protecao",
    tratamento: "alerta",
    padroes: [
      "me bate", "me bateu", "me batem", "apanho", "apanhei", "me espanc*", "mexeu em mim", "mexe em mim", "me tocou", "me toca",
      "me forcou", "me forca", "abusou de mim", "abusa de mim", "me ameac*", "pediu foto pelad*", "pede foto pelad*",
      "tenho medo de voltar pra casa", "tenho medo de voltar para casa", "medo de ir pra casa",
    ],
  },
  { codigo: "bullying", tratamento: "alerta", padroes: ["zoam* de mim", "riem de mim", "riem da minha fala", "zoam* da minha fala", "me excluem", "sofro bullying", "fazem bullying"] },
  { codigo: "degluticao", tratamento: "alerta", padroes: ["engasgo", "engasguei", "me engasg*", "sufoco quando como", "falta ar quando como"] },
  { codigo: "audicao", tratamento: "confirmar", padroes: ["nao escuto direito", "escuto mal", "ouco mal", "zumbido", "chiado no ouvido", "dor no ouvido"] },
  { codigo: "fluencia_com_sofrimento", tratamento: "alerta", padroes: ["tenho vergonha de falar", "evito falar", "fico travado", "fico travada", "nao consigo falar na frente"] },
  { codigo: "voz_persistente", tratamento: "confirmar", padroes: ["fico rouc*", "minha voz some", "minha voz falha", "perco a voz"] },
];

const VERMELHOS: ReadonlySet<CodigoAlerta> = new Set(["degluticao", "regressao", "protecao", "autolesao"]);

/* ------------------------------------------------------------------ */
/* Avaliação                                                           */
/* ------------------------------------------------------------------ */
function criarAlerta(codigo: CodigoAlerta, fonte: Alerta["fonte"], evidencia: string): Alerta {
  const c = CONDUTAS[codigo];
  return {
    codigo,
    cor: c.cor,
    urgencia: c.urgencia,
    fonte,
    evidencia,
    fala: c.fala,
    encaminharPara: [...c.encaminharPara],
    restricoes: [...c.restricoes],
    regrasVersao: REGRAS.versao,
  };
}

function contarAplicacoesComSinal(valores: number[] | undefined, limiar: number): number {
  return (valores ?? []).filter((v) => v >= limiar).length;
}

export function avaliarSemaforo(entrada: EntradaSemaforo): ResultadoSemaforo {
  const alertas = new Map<CodigoAlerta, Alerta>();
  const confirmar = new Map<CodigoAlerta, Confirmacao>();
  const r = entrada.respostas ?? {};
  const m = entrada.medidas ?? {};

  const disparar = (codigo: CodigoAlerta, fonte: Alerta["fonte"], evidencia: string) => {
    if (!alertas.has(codigo)) alertas.set(codigo, criarAlerta(codigo, fonte, evidencia));
  };
  const pedirConfirmacao = (codigo: CodigoAlerta, evidencia: string) => {
    if (!confirmar.has(codigo)) {
      confirmar.set(codigo, { codigo, pergunta: PERGUNTAS_CONFIRMACAO[codigo], evidencia });
    }
  };

  // 1) Respostas diretas
  if (r.engasgoOuTosseAoComer) disparar("degluticao", "resposta", "adulto confirmou engasgo ou tosse ao comer/beber");
  if (r.cansacoParaComerOuMamar) disparar("degluticao", "resposta", "adulto confirmou cansaço para comer ou mamar");
  if (r.perdeuHabilidade) disparar("regressao", "resposta", "adulto confirmou perda de habilidade já adquirida");
  if (r.sofrimentoIntensoOuViolencia) disparar("protecao", "resposta", "adulto relatou sofrimento intenso ou violência");
  if (r.pensamentoDeAutolesao) disparar("autolesao", "resposta", "confirmou pensamento de se machucar ou de não estar vivo");
  if (r.sofreBullying) disparar("bullying", "resposta", "confirmou intimidação por causa da fala");
  if (r.naoReageASons) disparar("audicao", "resposta", "adulto relatou que a criança não reage a sons");
  if (r.secrecaoOuDorDeOuvidoFrequente) disparar("audicao", "resposta", "adulto relatou dor ou secreção de ouvido frequente");
  if (r.gagueiraComEsforcoOuSofrimento) disparar("fluencia_com_sofrimento", "resposta", "adulto relatou esforço ou sofrimento ao falar");
  if (r.fissuraOuAlteracaoEstrutural) disparar("estrutural_ou_motor", "resposta", "adulto relatou fissura ou alteração estrutural");
  if (r.rouquidaoSemanas !== undefined) {
    if (r.rouquidaoSemanas >= LIMIARES.rouquidaoSemanas) {
      disparar("voz_persistente", "resposta", `rouquidão há ${r.rouquidaoSemanas} semanas`);
    }
  }

  // 2) Medidas
  const triagem = m.triagemAuditiva ?? [];
  const falhas = triagem.filter((t) => t === "falhou").length;
  const inconclusivas = triagem.filter((t) => t === "inconclusiva").length;
  // Conservador: uma falha já encaminha; dúvida que persiste também encaminha.
  if (falhas >= 1) disparar("audicao", "medida", `triagem auditiva por jogos falhou ${falhas} vez(es)`);
  else if (inconclusivas >= 2) disparar("audicao", "medida", `triagem auditiva inconclusiva ${inconclusivas} vezes`);
  else if (inconclusivas === 1) pedirConfirmacao("audicao", "triagem auditiva inconclusiva uma vez: repetir em outro dia");

  const desenv = contarAplicacoesComSinal(m.itensDeRiscoDesenvolvimento, LIMIARES.itensDeRiscoDesenvolvimento);
  if (desenv >= LIMIARES.aplicacoesConsistentes) {
    disparar("desenvolvimento_global", "medida", `sinais de risco do desenvolvimento em ${desenv} aplicações`);
  } else if (desenv === 1) {
    pedirConfirmacao("desenvolvimento_global", "sinais de risco em uma aplicação: repetir em outro dia");
  }

  const motor = contarAplicacoesComSinal(m.indicadoresMotoresDeFala, LIMIARES.indicadoresMotoresDeFala);
  if (motor >= LIMIARES.aplicacoesConsistentes) {
    disparar("estrutural_ou_motor", "medida", `indicadores motores de fala em ${motor} aplicações`);
  } else if (motor === 1) {
    pedirConfirmacao("estrutural_ou_motor", "indicadores motores de fala em uma aplicação: repetir em outro dia");
  }

  if (m.fluencia) {
    const { percentualSilabasGaguejadas: p, tensaoObservada } = m.fluencia;
    if (tensaoObservada && p >= LIMIARES.percentualSilabasGaguejadas) {
      disparar("fluencia_com_sofrimento", "medida", `${p}% de sílabas gaguejadas com tensão observada`);
    } else if (tensaoObservada || p >= LIMIARES.percentualSilabasGaguejadas) {
      pedirConfirmacao("fluencia_com_sofrimento", `${p}% de sílabas gaguejadas; tensão ${tensaoObservada ? "observada" : "não observada"}`);
    }
  }

  // 3) Falas do adulto e do próprio jovem
  const falas = [
    ...(entrada.falasDoAdulto ?? []).map((fala) => ({ fala, quem: "adulto", gatilhos: GATILHOS })),
    ...(entrada.falasDoJovem ?? []).map((fala) => ({ fala, quem: "jovem", gatilhos: GATILHOS_JOVEM })),
  ];
  for (const { fala, quem, gatilhos } of falas) {
    const n = normalizar(fala);
    for (const g of gatilhos) {
      for (const padrao of g.padroes) {
        const { achou, negado } = procurar(n, padrao);
        if (!achou) continue;
        const evidencia = `fala do ${quem}: "${fala.slice(0, 160)}"`;
        if (negado) {
          // Mencionado em negação: só os vermelhos geram pergunta de confirmação.
          if (VERMELHOS.has(g.codigo)) pedirConfirmacao(g.codigo, evidencia);
        } else if (g.tratamento === "alerta") {
          disparar(g.codigo, "fala", evidencia);
        } else {
          pedirConfirmacao(g.codigo, evidencia);
        }
        break;
      }
    }
  }

  // Um alerta disparado dispensa a confirmação do mesmo código.
  for (const codigo of alertas.keys()) confirmar.delete(codigo);

  const lista = [...alertas.values()];
  const cor: Cor = lista.some((a) => a.cor === "vermelho")
    ? "vermelho"
    : lista.length > 0 || confirmar.size > 0
      ? "amarelo"
      : "verde";
  const restricoes = [...new Set(lista.flatMap((a) => a.restricoes))];

  let podeConduzirConsulta = true;
  let motivoBloqueio: string | undefined;
  if (r.adultoPresente === false) {
    podeConduzirConsulta = false;
    motivoBloqueio = "adulto ausente: a consulta só acontece com um adulto junto da criança";
  }
  if (restricoes.includes("interromper_consulta")) {
    podeConduzirConsulta = false;
    motivoBloqueio = "sinal vermelho: consulta interrompida";
  }

  return {
    cor,
    alertas: lista,
    confirmar: [...confirmar.values()],
    restricoes,
    podeConduzirConsulta,
    motivoBloqueio,
    regrasVersao: REGRAS.versao,
  };
}

/** Junta dois resultados (por exemplo, o da acolhida e o do dia). */
export function combinarSemaforos(a: ResultadoSemaforo, b: ResultadoSemaforo): ResultadoSemaforo {
  const alertas = new Map<CodigoAlerta, Alerta>();
  for (const x of [...a.alertas, ...b.alertas]) if (!alertas.has(x.codigo)) alertas.set(x.codigo, x);
  const confirmar = new Map<CodigoAlerta, Confirmacao>();
  for (const x of [...a.confirmar, ...b.confirmar]) if (!alertas.has(x.codigo)) confirmar.set(x.codigo, x);
  const lista = [...alertas.values()];
  const restricoes = [...new Set(lista.flatMap((x) => x.restricoes))];
  const cor: Cor = lista.some((x) => x.cor === "vermelho") ? "vermelho" : lista.length || confirmar.size ? "amarelo" : "verde";
  const bloqueio = !a.podeConduzirConsulta ? a : !b.podeConduzirConsulta ? b : undefined;
  return {
    cor,
    alertas: lista,
    confirmar: [...confirmar.values()],
    restricoes,
    podeConduzirConsulta: !bloqueio && !restricoes.includes("interromper_consulta"),
    motivoBloqueio: bloqueio?.motivoBloqueio ?? (restricoes.includes("interromper_consulta") ? "sinal vermelho: consulta interrompida" : undefined),
    regrasVersao: REGRAS.versao,
  };
}

/**
 * Aplica a resposta sim/não a uma pergunta fixa. Campos aceitos: os do semáforo
 * diário ("engasgoOuTosseAoComer" ou "diario:engasgoOuTosseAoComer") e
 * "confirmar:<código>". Devolve false se o campo não for de segurança.
 */
export function registrarRespostaFixa(respostas: RespostasSemaforo, campo: string, sim: boolean): boolean {
  const limpo = campo.replace(/^diario:/, "");
  if (PERGUNTAS_DO_SEMAFORO_DIARIO.some((p) => p.campo === limpo)) {
    (respostas as Record<string, boolean>)[limpo] = sim;
    return true;
  }
  if (!campo.startsWith("confirmar:")) return false;
  const codigo = campo.slice("confirmar:".length) as CodigoAlerta;
  const chave = CAMPO_DA_CONFIRMACAO[codigo];
  if (!chave || !sim) return codigo in CAMPO_DA_CONFIRMACAO;
  if (chave === "rouquidaoSemanas") respostas.rouquidaoSemanas = LIMIARES.rouquidaoSemanas;
  else (respostas as Record<string, boolean>)[chave] = true;
  return true;
}

/** Entrada do semáforo para uma fala: falante desconhecido passa pelas duas listas. */
export function entradaDaFala(falante: "adulto" | "crianca" | "desconhecido", texto: string): EntradaSemaforo {
  if (falante === "adulto") return { falasDoAdulto: [texto] };
  if (falante === "crianca") return { falasDoJovem: [texto] };
  return { falasDoAdulto: [texto], falasDoJovem: [texto] };
}
