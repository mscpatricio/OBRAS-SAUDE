/**
 * Estímulos PRÓPRIOS do sistema (Seção 8): nenhuma palavra, prancha ou ordem
 * foi copiada de teste comercial (ABFW, PROC, INFONO etc.).
 *
 * Figuras: emoji do sistema do celular (fontes abertas, sem custo de dados).
 * Se o aparelho não tiver o emoji, a tela mostra a palavra e o adulto ajuda.
 *
 * Transcrição-alvo: português brasileiro geral, com /t d/ diante de [i]
 * como [tʃ dʒ] e vogais átonas finais como [i u]. A camada de variação
 * regional (fonologia.ts) aceita as outras realizações.
 *
 * A lista PRECISA de estudo de validade (Seção 8): marcada como rascunho.
 */
import { segmentar, posicoes, ehConsoante, type Posicao } from "../clinica/fonologia.js";

export interface EstimuloNomeacao {
  palavra: string;
  /** Artigo para a fala de modelo ("É o helicóptero."). */
  artigo: "o" | "a";
  figura: string;
  alvo: string; // IPA
  /** Pista por definição, se não nomear (nunca dá a palavra pronta antes). */
  pista: string;
  dia: 1 | 2 | 3;
}

/**
 * Lista para 10 a 17 anos: palavras do dia a dia com três ou mais sílabas,
 * encontros, codas e os sons que costumam ficar como erro residual
 * (/ɾ/, /ʁ/, /s z ʃ ʒ/, /l ʎ/). Pistas por definição, sem tom infantil.
 */
export const NOMEACAO: EstimuloNomeacao[] = [
  // dia 1
  { palavra: "bicicleta", artigo: "a", figura: "🚲", alvo: "bisiklɛta", pista: "Veículo de duas rodas, movido a pedal.", dia: 1 },
  { palavra: "televisão", artigo: "a", figura: "📺", alvo: "televizɐ̃w", pista: "Aparelho de assistir novela e jornal.", dia: 1 },
  { palavra: "rádio", artigo: "o", figura: "📻", alvo: "ʁadʒiu", pista: "Aparelho de ouvir notícias e música.", dia: 1 },
  { palavra: "computador", artigo: "o", figura: "💻", alvo: "kõputadoɾ", pista: "Máquina com tela e teclado.", dia: 1 },
  { palavra: "chocolate", artigo: "o", figura: "🍫", alvo: "ʃokolatʃi", pista: "Doce feito de cacau.", dia: 1 },
  { palavra: "dinossauro", artigo: "o", figura: "🦖", alvo: "dʒinosawɾu", pista: "Animal gigante que viveu há milhões de anos.", dia: 1 },
  { palavra: "guitarra", artigo: "a", figura: "🎸", alvo: "gitaʁa", pista: "Instrumento de cordas, ligado no amplificador.", dia: 1 },
  { palavra: "tartaruga", artigo: "a", figura: "🐢", alvo: "taɾtaɾuga", pista: "Animal lento, com casco nas costas.", dia: 1 },
  { palavra: "relógio", artigo: "o", figura: "⌚", alvo: "ʁelɔʒiu", pista: "Mostra as horas no pulso.", dia: 1 },
  { palavra: "girassol", artigo: "o", figura: "🌻", alvo: "ʒiɾasɔl", pista: "Flor amarela e grande que acompanha o sol.", dia: 1 },
  { palavra: "microfone", artigo: "o", figura: "🎤", alvo: "mikɾofoni", pista: "Aumenta o som da voz num show.", dia: 1 },
  { palavra: "cachorro", artigo: "o", figura: "🐶", alvo: "kaʃoʁu", pista: "Animal de estimação que late.", dia: 1 },
  { palavra: "abacaxi", artigo: "o", figura: "🍍", alvo: "abakaʃi", pista: "Fruta com coroa de folhas e casca que espeta.", dia: 1 },
  { palavra: "brócolis", artigo: "o", figura: "🥦", alvo: "bɾɔkolis", pista: "Verdura verde que parece uma árvore pequena.", dia: 1 },
  { palavra: "estrela", artigo: "a", figura: "⭐", alvo: "estɾela", pista: "Brilha no céu à noite.", dia: 1 },
  { palavra: "coruja", artigo: "a", figura: "🦉", alvo: "koɾuʒa", pista: "Ave que fica acordada à noite.", dia: 1 },
  { palavra: "zebra", artigo: "a", figura: "🦓", alvo: "zebɾa", pista: "Animal listrado de preto e branco.", dia: 1 },
  { palavra: "milho", artigo: "o", figura: "🌽", alvo: "miʎu", pista: "Grão amarelo que vira pipoca.", dia: 1 },
  { palavra: "flor", artigo: "a", figura: "🌸", alvo: "floɾ", pista: "Parte colorida e cheirosa de uma planta.", dia: 1 },
  { palavra: "porta", artigo: "a", figura: "🚪", alvo: "pɔɾta", pista: "Abre para entrar num cômodo.", dia: 1 },
  // dia 2
  { palavra: "elefante", artigo: "o", figura: "🐘", alvo: "elefɐ̃tʃi", pista: "Maior animal da terra, com tromba.", dia: 2 },
  { palavra: "jacaré", artigo: "o", figura: "🐊", alvo: "ʒakaɾɛ", pista: "Réptil de boca enorme que vive no rio.", dia: 2 },
  { palavra: "tesoura", artigo: "a", figura: "✂️", alvo: "tezowɾa", pista: "Serve para cortar papel.", dia: 2 },
  { palavra: "mochila", artigo: "a", figura: "🎒", alvo: "moʃila", pista: "Bolsa que se leva nas costas para a escola.", dia: 2 },
  { palavra: "sorvete", artigo: "o", figura: "🍦", alvo: "soɾvetʃi", pista: "Sobremesa gelada.", dia: 2 },
  { palavra: "biscoito", artigo: "o", figura: "🍪", alvo: "biskojtu", pista: "Lanche seco e crocante, vem em pacote.", dia: 2 },
  { palavra: "telefone", artigo: "o", figura: "📞", alvo: "telefɔni", pista: "Aparelho antigo de fazer ligação.", dia: 2 },
  { palavra: "palhaço", artigo: "o", figura: "🤡", alvo: "paʎasu", pista: "Artista de circo de nariz vermelho.", dia: 2 },
  { palavra: "aranha", artigo: "a", figura: "🕷️", alvo: "aɾɐɲa", pista: "Tem oito pernas e faz teia.", dia: 2 },
  { palavra: "prato", artigo: "o", figura: "🍽️", alvo: "pɾatu", pista: "Onde se coloca a comida.", dia: 2 },
  { palavra: "cobra", artigo: "a", figura: "🐍", alvo: "kɔbɾa", pista: "Réptil sem pernas.", dia: 2 },
  { palavra: "xícara", artigo: "a", figura: "☕", alvo: "ʃikaɾa", pista: "Onde se toma café.", dia: 2 },
  { palavra: "floresta", artigo: "a", figura: "🌳", alvo: "floɾɛsta", pista: "Lugar com muitas árvores juntas.", dia: 2 },
  { palavra: "globo", artigo: "o", figura: "🌍", alvo: "globu", pista: "Modelo redondo do planeta Terra.", dia: 2 },
  { palavra: "carro", artigo: "o", figura: "🚗", alvo: "kaʁu", pista: "Veículo de quatro rodas.", dia: 2 },
  { palavra: "lápis", artigo: "o", figura: "✏️", alvo: "lapis", pista: "Serve para escrever e dá para apagar.", dia: 2 },
  { palavra: "chave", artigo: "a", figura: "🔑", alvo: "ʃavi", pista: "Abre a fechadura.", dia: 2 },
  { palavra: "galinha", artigo: "a", figura: "🐔", alvo: "galiɲa", pista: "Ave que bota ovo.", dia: 2 },
  { palavra: "garfo", artigo: "o", figura: "🍴", alvo: "gaɾfu", pista: "Talher que espeta a comida.", dia: 2 },
  { palavra: "pudim", artigo: "o", figura: "🍮", alvo: "pudʒĩ", pista: "Sobremesa com calda de caramelo.", dia: 2 },
  { palavra: "caracol", artigo: "o", figura: "🐌", alvo: "kaɾakɔl", pista: "Anda devagar e carrega a casa nas costas.", dia: 2 },
  // dia 3
  { palavra: "borboleta", artigo: "a", figura: "🦋", alvo: "boɾboleta", pista: "Inseto de asas coloridas.", dia: 3 },
  { palavra: "dragão", artigo: "o", figura: "🐉", alvo: "dɾagɐ̃w", pista: "Animal das lendas que solta fogo.", dia: 3 },
  { palavra: "queijo", artigo: "o", figura: "🧀", alvo: "kejʒu", pista: "Alimento feito de leite.", dia: 3 },
  { palavra: "foguete", artigo: "o", figura: "🚀", alvo: "fogetʃi", pista: "Leva astronautas ao espaço.", dia: 3 },
  { palavra: "cenoura", artigo: "a", figura: "🥕", alvo: "senowɾa", pista: "Legume cor de laranja.", dia: 3 },
  { palavra: "tigre", artigo: "o", figura: "🐯", alvo: "tʃigɾi", pista: "Felino grande e listrado.", dia: 3 },
  { palavra: "abelha", artigo: "a", figura: "🐝", alvo: "abeʎa", pista: "Inseto que faz mel.", dia: 3 },
  { palavra: "orelha", artigo: "a", figura: "👂", alvo: "oɾeʎa", pista: "Parte do corpo por onde se ouve.", dia: 3 },
  { palavra: "garrafa", artigo: "a", figura: "🍾", alvo: "gaʁafa", pista: "Guarda água ou refrigerante.", dia: 3 },
  { palavra: "sapato", artigo: "o", figura: "👞", alvo: "sapatu", pista: "Calçado de couro.", dia: 3 },
  { palavra: "lagartixa", artigo: "a", figura: "🦎", alvo: "lagaɾtʃiʃa", pista: "Réptil pequeno que anda pela parede.", dia: 3 },
  { palavra: "esqueleto", artigo: "o", figura: "💀", alvo: "eskeletu", pista: "Conjunto dos ossos do corpo.", dia: 3 },
  { palavra: "calendário", artigo: "o", figura: "📅", alvo: "kalẽdaɾiu", pista: "Mostra os dias do mês.", dia: 3 },
  { palavra: "vassoura", artigo: "a", figura: "🧹", alvo: "vasowɾa", pista: "Usada para varrer o chão.", dia: 3 },
  { palavra: "rato", artigo: "o", figura: "🐭", alvo: "ʁatu", pista: "Roedor pequeno.", dia: 3 },
  { palavra: "nariz", artigo: "o", figura: "👃", alvo: "naɾis", pista: "Parte do rosto para sentir cheiro.", dia: 3 },
  { palavra: "dado", artigo: "o", figura: "🎲", alvo: "dadu", pista: "Cubo com números para jogos.", dia: 3 },
  { palavra: "fogo", artigo: "o", figura: "🔥", alvo: "fogu", pista: "É quente e queima.", dia: 3 },
  { palavra: "uva", artigo: "a", figura: "🍇", alvo: "uva", pista: "Fruta pequena, em cacho.", dia: 3 },
  { palavra: "futebol", artigo: "o", figura: "⚽", alvo: "futʃibɔl", pista: "Esporte com bola e dois gols.", dia: 3 },
  { palavra: "minhoca", artigo: "a", figura: "🪱", alvo: "miɲɔka", pista: "Bicho comprido que vive embaixo da terra.", dia: 3 },
];

/** Quantas oportunidades a lista dá para cada som:posição. */
export function cobertura(lista: EstimuloNomeacao[] = NOMEACAO): Map<string, number> {
  const m = new Map<string, number>();
  for (const e of lista) {
    const segs = segmentar(e.alvo);
    const pos = posicoes(segs);
    segs.forEach((s, i) => {
      if (!ehConsoante(s)) return;
      const k = `${s}:${pos[i] as Posicao}`;
      m.set(k, (m.get(k) ?? 0) + 1);
    });
  }
  return m;
}

/** Sílabas para a prova de estimulabilidade (imitação com modelo). */
export function silabasDeEstimulabilidade(som: string): string[] {
  const vogais = ["a", "i", "u"];
  if (som === "ɾ") return ["ara", "iri", "uru"];
  if (som === "ʎ") return ["alha", "ilha", "olho"];
  if (som === "ɲ") return ["anha", "inha", "unha"];
  const grafia: Record<string, string> = { ʃ: "ch", ʒ: "j", k: "c", ʁ: "rr", tʃ: "t", dʒ: "d", g: "g" };
  const g = grafia[som] ?? som;
  return vogais.map((v) => (som === "k" && v !== "a" ? `qu${v}` : som === "g" && v === "i" ? "gui" : som === "ʁ" ? `r${v}` : `${g}${v}`));
}

/* ------------------------------------------------------------------ */
/* Compreensão oral: trecho curto + pergunta (itens próprios)           */
/* ------------------------------------------------------------------ */
export interface Comando {
  id: string;
  /** 1 literal · 2 sequência · 3 inferência · 4 linguagem figurada */
  nivel: 1 | 2 | 3 | 4;
  /** Trecho lido em voz alta. Vazio quando a pergunta basta. */
  trecho: string;
  pergunta: string;
  /** Resposta certa se a fala do jovem contiver alguma destas (normalizadas). */
  aceitas: string[];
}

export const COMANDOS: Comando[] = [
  { id: "C1a", nivel: 1, trecho: "A Júlia comprou pão, leite e banana na padaria.", pergunta: "O que a Júlia comprou?", aceitas: ["pao", "leite", "banana"] },
  { id: "C1b", nivel: 1, trecho: "O ônibus da escola passa às sete horas, na frente do mercado.", pergunta: "Onde o ônibus passa?", aceitas: ["mercado"] },
  { id: "C1c", nivel: 1, trecho: "O Caio guardou o celular na gaveta da cozinha.", pergunta: "Onde o Caio guardou o celular?", aceitas: ["gaveta", "cozinha"] },
  { id: "C2a", nivel: 2, trecho: "Primeiro o Davi lavou a louça, depois varreu a sala e, por último, saiu para jogar bola.", pergunta: "O que o Davi fez por último?", aceitas: ["bola", "jogar", "saiu"] },
  { id: "C2b", nivel: 2, trecho: "Antes de ir para a escola, a Lia tomou café; depois da aula, ela foi ao posto de saúde.", pergunta: "Aonde a Lia foi depois da aula?", aceitas: ["posto", "saude"] },
  { id: "C2c", nivel: 2, trecho: "O time treinou na segunda, jogou na quarta e descansou na sexta.", pergunta: "Em que dia o time jogou?", aceitas: ["quarta"] },
  { id: "C3a", nivel: 3, trecho: "O Pedro chegou em casa todo molhado e com o guarda-chuva fechado na mão.", pergunta: "Por que será que ele chegou molhado?", aceitas: ["chuva", "chovendo", "choveu", "nao abriu", "esqueceu", "quebrado", "estragado"] },
  { id: "C3b", nivel: 3, trecho: "A professora olhou o relógio, suspirou e disse: de novo, metade da turma atrasada.", pergunta: "Como a professora estava se sentindo?", aceitas: ["brava", "irritada", "chateada", "cansada", "nervosa", "zangada", "triste", "sem paciencia"] },
  { id: "C3c", nivel: 3, trecho: "A Ana abriu a geladeira, viu que estava vazia e pegou a carteira.", pergunta: "O que a Ana provavelmente ia fazer?", aceitas: ["comprar", "mercado", "compras", "feira"] },
  { id: "C4a", nivel: 4, trecho: "", pergunta: "Quando alguém diz que outra pessoa 'pisou na bola', o que isso quer dizer?", aceitas: ["errou", "errar", "erro", "vacilou", "fez besteira", "fez algo errado", "falhou"] },
  { id: "C4b", nivel: 4, trecho: "", pergunta: "O que quer dizer 'estar com a cabeça nas nuvens'?", aceitas: ["distraid", "sonhando", "avoad", "pensando em outra", "desatent", "aereo", "aerea"] },
  { id: "C4c", nivel: 4, trecho: "", pergunta: "Se alguém diz 'esse trabalho é moleza', o trabalho é fácil ou difícil?", aceitas: ["facil"] },
];

/* ------------------------------------------------------------------ */
/* Discriminação de sons (triagem por jogo; não é exame de audição)     */
/* ------------------------------------------------------------------ */
export interface ParDiscriminacao {
  falada: string;
  opcoes: Array<{ palavra: string; figura: string }>;
}

export const DISCRIMINACAO: ParDiscriminacao[] = [
  { falada: "pato", opcoes: [{ palavra: "pato", figura: "🦆" }, { palavra: "gato", figura: "🐱" }] },
  { falada: "vaca", opcoes: [{ palavra: "faca", figura: "🔪" }, { palavra: "vaca", figura: "🐄" }] },
  { falada: "pão", opcoes: [{ palavra: "mão", figura: "✋" }, { palavra: "pão", figura: "🍞" }] },
  { falada: "rato", opcoes: [{ palavra: "rato", figura: "🐭" }, { palavra: "pato", figura: "🦆" }] },
  { falada: "luva", opcoes: [{ palavra: "uva", figura: "🍇" }, { palavra: "luva", figura: "🧤" }] },
  { falada: "gado", opcoes: [{ palavra: "dado", figura: "🎲" }, { palavra: "gado", figura: "🐂" }] },
  { falada: "bolo", opcoes: [{ palavra: "bolo", figura: "🎂" }, { palavra: "bola", figura: "⚽" }] },
  { falada: "chave", opcoes: [{ palavra: "chave", figura: "🔑" }, { palavra: "nave", figura: "🚀" }] },
];

/* ------------------------------------------------------------------ */
/* Consciência fonológica (nível de sílaba e de fonema)                */
/* ------------------------------------------------------------------ */
export interface ItemConsciencia {
  id: string;
  pergunta: string;
  resposta: string; // normalizada
  tipo: "silabas" | "rima" | "supressao" | "substituicao" | "sintese" | "fonemas";
}

export const CONSCIENCIA: ItemConsciencia[] = [
  { id: "S1", tipo: "silabas", pergunta: "Quantas sílabas tem a palavra computador?", resposta: "4" },
  { id: "S2", tipo: "silabas", pergunta: "Quantas sílabas tem a palavra hipopótamo?", resposta: "5" },
  { id: "R1", tipo: "rima", pergunta: "Qual termina igual a janela: panela ou sapato?", resposta: "panela" },
  { id: "P1", tipo: "supressao", pergunta: "Fale a palavra sapato sem o pedaço sa.", resposta: "pato" },
  { id: "P2", tipo: "supressao", pergunta: "Fale a palavra prato sem o som do erre.", resposta: "pato" },
  { id: "T1", tipo: "substituicao", pergunta: "Troque o primeiro som de mala pelo som de b. Que palavra fica?", resposta: "bala" },
  { id: "N1", tipo: "sintese", pergunta: "Junte os sons: s, o, l. Que palavra forma?", resposta: "sol" },
  { id: "F1", tipo: "fonemas", pergunta: "Quantos sons tem a palavra sol?", resposta: "3" },
];
