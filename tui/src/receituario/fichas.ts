/**
 * Receituário de Brincadeiras (Seção 5, pilar 7): biblioteca FECHADA.
 * O Claude só escolhe fichas daqui (ferramenta buscar_atividade); não inventa.
 *
 * Fichas iniciais de exemplo. A meta da Fase 8 é 300 fichas, cada uma com
 * revisão dupla por especialistas. `revisao` registra isso; fichas com
 * `revisao.aprovada = false` só aparecem em modo pesquisa.
 */
import type { Restricao } from "../clinica/semaforo.js";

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
  /** Como o adulto ajuda quando a criança não consegue. */
  pista: string;
  /** Tags que o semáforo pode bloquear. */
  envolve: Array<"alimento" | "sopro" | "movimento_de_boca">;
  evidencia: string;
  revisao: { aprovada: boolean; revisores: string[] };
}

export const FICHAS: Ficha[] = [
  {
    id: "LIN-001",
    titulo: "Fala e acrescenta",
    foco: ["linguagem"],
    idadeMinMeses: 18,
    idadeMaxMeses: 72,
    momentoDaRotina: "banho",
    materiais: ["objetos do banho: sabonete, toalha, balde"],
    passos: [
      "Deixe a criança escolher o que pegar.",
      "Quando ela disser uma palavra, repita e acrescente uma: ela diz 'água', você diz 'água quente'.",
      "Espere cinco segundos em silêncio, olhando para ela, antes de falar de novo.",
    ],
    pista: "Se ela não falar, diga o nome do objeto devagar e espere.",
    envolve: [],
    evidencia: "Expansão e espera pelo adulto: intervenção mediada pelos pais (Roberts & Kaiser, 2011; Heidlage et al., 2020).",
    revisao: { aprovada: false, revisores: [] },
  },
  {
    id: "LIN-002",
    titulo: "O que tem na sacola",
    foco: ["linguagem"],
    idadeMinMeses: 24,
    idadeMaxMeses: 84,
    momentoDaRotina: "depois do almoço",
    materiais: ["uma sacola", "colher, meia, tampa de panela, fruta"],
    passos: [
      "Coloque três coisas da casa na sacola.",
      "A criança tira uma de cada vez. Pergunte: 'o que é?' e 'para que serve?'.",
      "Conte uma frase sobre cada uma: 'a colher é para comer'.",
    ],
    pista: "Se ela não souber, mostre o uso com o gesto e diga a palavra.",
    envolve: [],
    evidencia: "Nomeação e função em contexto de brincadeira; estimulação de vocabulário mediada pelos pais.",
    revisao: { aprovada: false, revisores: [] },
  },
  {
    id: "INT-001",
    titulo: "Siga o líder",
    foco: ["interacao", "linguagem"],
    idadeMinMeses: 12,
    idadeMaxMeses: 48,
    momentoDaRotina: "qualquer brincadeira",
    materiais: ["o brinquedo que a criança escolher"],
    passos: [
      "Sente na altura dos olhos da criança.",
      "Brinque do jeito que ela quiser, sem dar ordens.",
      "Diga em voz alta o que ela está fazendo, em frases curtas: 'carro correu'.",
    ],
    pista: "Se ela se afastar, vá junto e continue narrando.",
    envolve: [],
    evidencia: "Responsividade parental e turnos de conversa (JAMA Pediatrics, 2019; Heidlage et al., 2020).",
    revisao: { aprovada: false, revisores: [] },
  },
  {
    id: "SOM-001",
    titulo: "Pares que mudam tudo",
    foco: ["processo", "som"],
    idadeMinMeses: 42,
    idadeMaxMeses: 144,
    momentoDaRotina: "caminho da escola",
    materiais: ["nenhum"],
    passos: [
      "Diga duas palavras que só mudam um som, como 'casa' e 'tasa'.",
      "Pergunte: 'qual é a casa de morar?'.",
      "Peça para a criança dizer a palavra certa para você adivinhar.",
    ],
    pista: "Se você não entender, diga 'não entendi qual é' e mostre os dois jeitos devagar.",
    envolve: [],
    evidencia: "Abordagem de pares mínimos para padrões fonológicos (contraste fonológico).",
    revisao: { aprovada: false, revisores: [] },
  },
  {
    id: "SOM-002",
    titulo: "Caça ao som",
    foco: ["som", "escuta"],
    idadeMinMeses: 48,
    idadeMaxMeses: 144,
    momentoDaRotina: "arrumando a casa",
    materiais: ["objetos da casa"],
    passos: [
      "Escolha o som do dia que o Tuí ensinou.",
      "Procurem juntos coisas da casa que começam com esse som.",
      "Cada coisa achada, a criança diz o nome três vezes.",
    ],
    pista: "Se sair diferente, diga a palavra devagar e peça para ela fazer junto com você.",
    envolve: [],
    evidencia: "Prática distribuída de produção em palavras com alta frequência de tentativas.",
    revisao: { aprovada: false, revisores: [] },
  },
  {
    id: "SOM-003",
    titulo: "Espelho da boca",
    foco: ["som", "motricidade"],
    idadeMinMeses: 36,
    idadeMaxMeses: 144,
    momentoDaRotina: "escovando os dentes",
    materiais: ["espelho do banheiro"],
    passos: [
      "Na frente do espelho, faça o som do dia devagar.",
      "A criança olha a sua boca e depois faz olhando a dela.",
      "Façam cinco vezes, depois digam uma palavra com o som.",
    ],
    pista: "Mostre com o dedo onde a língua vai, sem colocar nada dentro da boca.",
    envolve: ["movimento_de_boca"],
    evidencia: "Pista visual e retroalimentação por espelho no ensino de sons.",
    revisao: { aprovada: false, revisores: [] },
  },
  {
    id: "ESC-001",
    titulo: "Que barulho é esse",
    foco: ["escuta"],
    idadeMinMeses: 24,
    idadeMaxMeses: 96,
    momentoDaRotina: "antes de dormir",
    materiais: ["panela e colher", "chaves", "palmas"],
    passos: [
      "A criança fecha os olhos.",
      "Faça um barulho com um dos objetos.",
      "Ela abre os olhos e mostra qual foi.",
    ],
    pista: "Comece com só dois objetos bem diferentes.",
    envolve: [],
    evidencia: "Atenção e discriminação auditiva em brincadeira (estimulação geral, não é exame de audição).",
    revisao: { aprovada: false, revisores: [] },
  },
  {
    id: "VOZ-001",
    titulo: "Voz de passarinho, voz de gigante",
    foco: ["voz"],
    idadeMinMeses: 36,
    idadeMaxMeses: 144,
    momentoDaRotina: "qualquer hora",
    materiais: ["copo de água por perto"],
    passos: [
      "Combine: aqui em casa ninguém grita para chamar, a gente vai até a pessoa.",
      "Beba água várias vezes ao dia.",
      "Quando tiver barulho (TV, rua), espere ficar quieto para falar.",
    ],
    pista: "Elogie quando ela lembrar de não gritar.",
    envolve: [],
    evidencia: "Orientação de higiene vocal para crianças.",
    revisao: { aprovada: false, revisores: [] },
  },
  {
    id: "FLU-001",
    titulo: "Conversa sem pressa",
    foco: ["fluencia"],
    idadeMinMeses: 24,
    idadeMaxMeses: 144,
    momentoDaRotina: "refeição em família",
    materiais: ["nenhum"],
    passos: [
      "Fale com a criança um pouco mais devagar que o normal.",
      "Quando ela travar, espere com calma, olhando para ela, sem completar a palavra.",
      "Não peça para repetir nem para 'respirar fundo'.",
    ],
    pista: "Mostre com o rosto que você está interessado no que ela diz, não em como diz.",
    envolve: [],
    evidencia: "Orientação ambiental para famílias de crianças que gaguejam (sem técnica direta).",
    revisao: { aprovada: false, revisores: [] },
  },
  {
    id: "MOT-001",
    titulo: "Caretas no espelho",
    foco: ["motricidade"],
    idadeMinMeses: 30,
    idadeMaxMeses: 120,
    momentoDaRotina: "banho",
    materiais: ["espelho"],
    passos: [
      "Façam juntos: biquinho, sorriso largo, bochecha cheia de ar.",
      "Cada careta conta até três.",
      "Termine com o som do dia.",
    ],
    pista: "Faça junto, bem devagar, e ria das caretas.",
    envolve: ["movimento_de_boca", "sopro"],
    evidencia: "Aquecimento lúdico; não substitui treino de fala em palavras.",
    revisao: { aprovada: false, revisores: [] },
  },
  {
    id: "LIN-003",
    titulo: "Conta de novo",
    foco: ["linguagem"],
    idadeMinMeses: 42,
    idadeMaxMeses: 144,
    momentoDaRotina: "antes de dormir",
    materiais: ["nenhum, ou um livro se tiver"],
    passos: [
      "Conte uma história curta do dia: o que aconteceu primeiro, depois e no fim.",
      "Peça para a criança contar de novo para outra pessoa da casa.",
      "Ajude com perguntas: 'e depois?', 'quem estava?'.",
    ],
    pista: "Se ela travar, diga o começo da frase e deixe ela terminar.",
    envolve: [],
    evidencia: "Reconto de narrativas mediado pelo adulto.",
    revisao: { aprovada: false, revisores: [] },
  },
  {
    id: "ESC-002",
    titulo: "Palmas das sílabas",
    foco: ["escuta", "som"],
    idadeMinMeses: 54,
    idadeMaxMeses: 144,
    momentoDaRotina: "caminho da escola",
    materiais: ["nenhum"],
    passos: [
      "Diga uma palavra e batam uma palma em cada pedacinho: ca-sa-co.",
      "Perguntem: quantas palmas?",
      "A criança escolhe a próxima palavra.",
    ],
    pista: "Comece com palavras de dois pedacinhos.",
    envolve: [],
    evidencia: "Consciência fonológica (segmentação silábica) em idade pré-escolar e escolar.",
    revisao: { aprovada: false, revisores: [] },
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
