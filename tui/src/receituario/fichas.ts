/**
 * Receituário (Seção 5, pilar 7): biblioteca FECHADA de tarefas para jovens de 10 a 17 anos.
 * O Claude só escolhe fichas daqui (ferramenta buscar_atividade); não inventa.
 *
 * Fichas iniciais de exemplo. A meta da Fase 8 é 300 fichas, cada uma com
 * revisão dupla por especialistas. `revisao` registra isso; fichas com
 * `revisao.aprovada = false` só aparecem em modo pesquisa.
 */
import type { Restricao } from "../clinica/semaforo.js";
import { IDADE_MIN_MESES, IDADE_MAX_MESES } from "../clinica/faixa.js";

export type Foco = "linguagem" | "interacao" | "som" | "processo" | "escuta" | "voz" | "fluencia" | "motricidade";

export interface Ficha {
  id: string;
  titulo: string;
  foco: Foco[];
  idadeMinMeses: number;
  idadeMaxMeses: number;
  momentoDaRotina: string;
  materiais: string[];
  passos: string[];
  /** Como o adulto ajuda quando o jovem não consegue. */
  pista: string;
  /** Tags que o semáforo pode bloquear. */
  envolve: Array<"alimento" | "sopro" | "movimento_de_boca">;
  evidencia: string;
  revisao: { aprovada: boolean; revisores: string[] };
}

const MIN = IDADE_MIN_MESES;
const MAX = IDADE_MAX_MESES;
const NAO_REVISADA = { aprovada: false, revisores: [] as string[] };

export const FICHAS: Ficha[] = [
  {
    id: "LIN-001",
    titulo: "Resumo do episódio",
    foco: ["linguagem"],
    idadeMinMeses: MIN,
    idadeMaxMeses: MAX,
    momentoDaRotina: "depois de ver um vídeo, série ou jogo",
    materiais: ["nenhum"],
    passos: [
      "O jovem escolhe um episódio, vídeo ou partida que viu hoje.",
      "Conta para alguém da casa em até um minuto: quem estava, o que aconteceu e como terminou.",
      "Quem ouviu faz uma pergunta de verdade, de curiosidade, não de prova.",
    ],
    pista: "Se a história embolar, o adulto pergunta só 'e depois?' e espera.",
    envolve: [],
    evidencia: "Reconto e produção de narrativas com apoio de perguntas (intervenção em narrativa oral para escolares).",
    revisao: NAO_REVISADA,
  },
  {
    id: "LIN-002",
    titulo: "Explica como se faz",
    foco: ["linguagem"],
    idadeMinMeses: MIN,
    idadeMaxMeses: MAX,
    momentoDaRotina: "preparando um lanche ou arrumando algo",
    materiais: ["o que estiver sendo feito"],
    passos: [
      "O jovem explica para o adulto, passo a passo, como fazer uma coisa que ele sabe: uma receita, uma jogada, um atalho no celular.",
      "O adulto faz exatamente o que ouviu, sem adivinhar.",
      "Se der errado, os dois descobrem juntos qual passo faltou na explicação.",
    ],
    pista: "Combine palavras de ordem: primeiro, depois, por último.",
    envolve: [],
    evidencia: "Discurso expositivo e organização sequencial de informação em linguagem oral.",
    revisao: NAO_REVISADA,
  },
  {
    id: "LIN-003",
    titulo: "Duplo sentido",
    foco: ["linguagem"],
    idadeMinMeses: MIN,
    idadeMaxMeses: MAX,
    momentoDaRotina: "refeição em família",
    materiais: ["nenhum"],
    passos: [
      "Alguém da casa diz uma expressão: 'pisar na bola', 'ficar de molho', 'dar um branco'.",
      "O jovem explica o que quer dizer e conta uma situação em que ela serviria.",
      "Depois é a vez do jovem desafiar o adulto com uma gíria ou expressão da turma dele.",
    ],
    pista: "Se não souber, o adulto conta uma situação real em que usou a expressão.",
    envolve: [],
    evidencia: "Linguagem figurada e inferência na adolescência.",
    revisao: NAO_REVISADA,
  },
  {
    id: "INT-001",
    titulo: "Pergunta de volta",
    foco: ["interacao", "linguagem"],
    idadeMinMeses: MIN,
    idadeMaxMeses: MAX,
    momentoDaRotina: "caminho da escola ou do trabalho",
    materiais: ["nenhum"],
    passos: [
      "Conversem sobre um assunto que o jovem escolher.",
      "Combinem: cada um responde e faz uma pergunta de volta antes de mudar de assunto.",
      "No fim, cada um diz uma coisa nova que soube do outro.",
    ],
    pista: "O adulto fala menos e espera mais: cinco segundos de silêncio antes de puxar outro assunto.",
    envolve: [],
    evidencia: "Turnos de conversa e manutenção de tópico; responsividade do interlocutor.",
    revisao: NAO_REVISADA,
  },
  {
    id: "SOM-001",
    titulo: "Pares que mudam tudo",
    foco: ["processo", "som"],
    idadeMinMeses: MIN,
    idadeMaxMeses: MAX,
    momentoDaRotina: "qualquer hora, cinco minutos",
    materiais: ["papel e caneta, ou o celular"],
    passos: [
      "O jovem escreve três pares de palavras que só mudam o som do treino, como 'cola' e 'tola'.",
      "Diz uma das palavras sem mostrar; o adulto aponta qual ouviu.",
      "Contem quantas o adulto acertou: o placar é da clareza, não da pessoa.",
    ],
    pista: "Se o adulto não entender, ele diz 'não deu para saber qual' e o jovem tenta de novo, sem pressa.",
    envolve: [],
    evidencia: "Abordagem de pares mínimos para padrões fonológicos (contraste fonológico).",
    revisao: NAO_REVISADA,
  },
  {
    id: "SOM-002",
    titulo: "Dez palavras do dia",
    foco: ["som"],
    idadeMinMeses: MIN,
    idadeMaxMeses: MAX,
    momentoDaRotina: "antes de dormir",
    materiais: ["a lista de palavras que o Tuí deu"],
    passos: [
      "Diga cada palavra da lista três vezes, prestando atenção no som do treino.",
      "Escolha três delas e faça uma frase com cada uma.",
      "Grave uma frase no celular, ouça e compare com a de ontem.",
    ],
    pista: "Ouvir a própria gravação ajuda a perceber o som; ninguém precisa ouvir junto se o jovem não quiser.",
    envolve: [],
    evidencia: "Prática distribuída com alta frequência de tentativas e automonitoramento.",
    revisao: NAO_REVISADA,
  },
  {
    id: "SOM-003",
    titulo: "Espelho da boca",
    foco: ["som", "motricidade"],
    idadeMinMeses: MIN,
    idadeMaxMeses: MAX,
    momentoDaRotina: "escovando os dentes",
    materiais: ["espelho do banheiro"],
    passos: [
      "Na frente do espelho, faça o som do treino devagar, como o Tuí mostrou.",
      "Observe onde ficam os lábios e a língua.",
      "Faça cinco vezes e depois diga duas palavras com o som.",
    ],
    pista: "Sem colocar nada dentro da boca: só olhar e sentir.",
    envolve: ["movimento_de_boca"],
    evidencia: "Pista visual e retroalimentação por espelho no ensino de sons.",
    revisao: NAO_REVISADA,
  },
  {
    id: "ESC-001",
    titulo: "Escuta o detalhe",
    foco: ["escuta"],
    idadeMinMeses: MIN,
    idadeMaxMeses: MAX,
    momentoDaRotina: "ouvindo música ou notícia",
    materiais: ["uma música ou áudio curto"],
    passos: [
      "O adulto escolhe uma palavra; o jovem ouve a música ou o áudio e conta quantas vezes ela aparece.",
      "Depois troquem: o jovem escolhe a palavra e o adulto conta.",
      "Comparem as contagens e ouçam de novo o trecho em que discordaram.",
    ],
    pista: "Comece com um trecho curto, de trinta segundos, e volume baixo.",
    envolve: [],
    evidencia: "Atenção auditiva em tarefa com sentido (estimulação geral, não é exame de audição).",
    revisao: NAO_REVISADA,
  },
  {
    id: "ESC-002",
    titulo: "Quebra-cabeça de sons",
    foco: ["escuta", "som"],
    idadeMinMeses: MIN,
    idadeMaxMeses: MAX,
    momentoDaRotina: "caminho da escola",
    materiais: ["nenhum"],
    passos: [
      "Um diz uma palavra; o outro troca o primeiro som e forma outra palavra: mala, bala, fala.",
      "Valem também desafios de tirar um pedaço: 'sapato' sem 'sa'.",
      "Quem travar escolhe a próxima palavra.",
    ],
    pista: "Comece com palavras curtas, de duas sílabas.",
    envolve: [],
    evidencia: "Consciência fonológica (manipulação de fonemas e sílabas) em idade escolar.",
    revisao: NAO_REVISADA,
  },
  {
    id: "VOZ-001",
    titulo: "Voz que dura o dia",
    foco: ["voz"],
    idadeMinMeses: MIN,
    idadeMaxMeses: MAX,
    momentoDaRotina: "qualquer hora",
    materiais: ["garrafa de água"],
    passos: [
      "Leve água para a escola e beba aos poucos ao longo do dia.",
      "Em vez de gritar para chamar alguém, vá até a pessoa ou faça um sinal combinado.",
      "Em jogo, torcida ou fone de ouvido, faça pausas para a voz descansar.",
    ],
    pista: "Combine um sinal discreto para o adulto lembrar, sem chamar atenção na frente dos outros.",
    envolve: [],
    evidencia: "Orientação de higiene vocal para escolares e adolescentes.",
    revisao: NAO_REVISADA,
  },
  {
    id: "FLU-001",
    titulo: "Conversa sem pressa",
    foco: ["fluencia"],
    idadeMinMeses: MIN,
    idadeMaxMeses: MAX,
    momentoDaRotina: "refeição em família",
    materiais: ["nenhum"],
    passos: [
      "Todos da casa falam um pouco mais devagar e esperam o outro terminar.",
      "Quando a fala do jovem travar, espere olhando para ele, sem completar a palavra e sem dizer 'calma' ou 'respira'.",
      "Responda ao que ele disse, não ao jeito como disse.",
    ],
    pista: "Pergunte ao jovem, longe dos outros, o que ajuda e o que atrapalha quando a fala trava.",
    envolve: [],
    evidencia: "Orientação ambiental para famílias de jovens que gaguejam (sem técnica direta).",
    revisao: NAO_REVISADA,
  },
  {
    id: "MOT-001",
    titulo: "Aquecimento rápido",
    foco: ["motricidade"],
    idadeMinMeses: MIN,
    idadeMaxMeses: MAX,
    momentoDaRotina: "antes da consulta ou de apresentar trabalho",
    materiais: ["nenhum"],
    passos: [
      "Faça bico e sorriso largo, cinco vezes, devagar.",
      "Diga 'pataka' devagar e depois mais rápido, três vezes.",
      "Termine com uma frase que tenha o som do treino.",
    ],
    pista: "Sem pressa e sem força: é aquecimento, não exercício de músculo.",
    envolve: ["movimento_de_boca"],
    evidencia: "Aquecimento; não substitui treino de fala em palavras.",
    revisao: NAO_REVISADA,
  },
];

/** Busca respeitando idade, foco e restrições do semáforo. */
export function buscarFichas(opcoes: {
  idadeMeses: number;
  foco?: Foco;
  restricoes: Restricao[];
  incluirNaoRevisadas: boolean;
}): Ficha[] {
  const r = new Set(opcoes.restricoes);
  return FICHAS.filter((f) => {
    if (!opcoes.incluirNaoRevisadas && !f.revisao.aprovada) return false;
    if (opcoes.idadeMeses < f.idadeMinMeses || opcoes.idadeMeses > f.idadeMaxMeses) return false;
    if (opcoes.foco && !f.foco.includes(opcoes.foco)) return false;
    if (r.has("sem_atividade_com_alimento") && f.envolve.includes("alimento")) return false;
    if (r.has("so_higiene_vocal") && !f.foco.includes("voz")) return false;
    if ((r.has("so_estimulacao_de_linguagem") || r.has("so_estimulacao_geral")) && f.foco.some((x) => x === "som" || x === "processo" || x === "motricidade")) return false;
    if (r.has("sem_tecnica_direta_de_fluencia") && f.foco.includes("fluencia") && f.id !== "FLU-001") return false;
    return true;
  });
}
