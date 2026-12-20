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
  figura: string;
  alvo: string; // IPA
  /** Pista semântica se a criança não nomear (nunca dá a palavra pronta antes). */
  pista: string;
  dia: 1 | 2 | 3;
}

export const NOMEACAO: EstimuloNomeacao[] = [
  // dia 1
  { palavra: "sapo", figura: "🐸", alvo: "sapu", pista: "Ele pula e mora na lagoa.", dia: 1 },
  { palavra: "casa", figura: "🏠", alvo: "kaza", pista: "É onde a gente mora.", dia: 1 },
  { palavra: "gato", figura: "🐱", alvo: "gatu", pista: "Ele faz miau.", dia: 1 },
  { palavra: "chave", figura: "🔑", alvo: "ʃavi", pista: "Serve para abrir a porta.", dia: 1 },
  { palavra: "vaca", figura: "🐄", alvo: "vaka", pista: "Ela dá leite e faz muu.", dia: 1 },
  { palavra: "rato", figura: "🐭", alvo: "ʁatu", pista: "Ele é pequeno e gosta de queijo.", dia: 1 },
  { palavra: "bola", figura: "⚽", alvo: "bɔla", pista: "A gente chuta.", dia: 1 },
  { palavra: "pato", figura: "🦆", alvo: "patu", pista: "Ele nada e faz quá quá.", dia: 1 },
  { palavra: "dado", figura: "🎲", alvo: "dadu", pista: "A gente joga para ver o número.", dia: 1 },
  { palavra: "milho", figura: "🌽", alvo: "miʎu", pista: "É amarelo e vira pipoca.", dia: 1 },
  { palavra: "zebra", figura: "🦓", alvo: "zebɾa", pista: "É um cavalo listrado.", dia: 1 },
  { palavra: "prato", figura: "🍽️", alvo: "pɾatu", pista: "A gente come a comida nele.", dia: 1 },
  { palavra: "flor", figura: "🌸", alvo: "floɾ", pista: "Nasce no jardim e é cheirosa.", dia: 1 },
  { palavra: "porta", figura: "🚪", alvo: "pɔɾta", pista: "A gente abre para entrar.", dia: 1 },
  { palavra: "girafa", figura: "🦒", alvo: "ʒiɾafa", pista: "Tem o pescoço bem comprido.", dia: 1 },
  { palavra: "galinha", figura: "🐔", alvo: "galiɲa", pista: "Ela bota ovo.", dia: 1 },
  { palavra: "estrela", figura: "⭐", alvo: "estɾela", pista: "Brilha no céu de noite.", dia: 1 },
  { palavra: "lápis", figura: "✏️", alvo: "lapis", pista: "Serve para escrever.", dia: 1 },
  { palavra: "nariz", figura: "👃", alvo: "naɾis", pista: "A gente cheira com ele.", dia: 1 },
  { palavra: "uva", figura: "🍇", alvo: "uva", pista: "É uma fruta pequena, em cacho.", dia: 1 },
  // dia 2
  { palavra: "sino", figura: "🔔", alvo: "sinu", pista: "Faz dlim dlom.", dia: 2 },
  { palavra: "cama", figura: "🛏️", alvo: "kɐma", pista: "A gente dorme nela.", dia: 2 },
  { palavra: "fogo", figura: "🔥", alvo: "fogu", pista: "É quente e queima.", dia: 2 },
  { palavra: "chuva", figura: "🌧️", alvo: "ʃuva", pista: "Cai água do céu.", dia: 2 },
  { palavra: "carro", figura: "🚗", alvo: "kaʁu", pista: "Anda na rua e tem rodas.", dia: 2 },
  { palavra: "lua", figura: "🌙", alvo: "lua", pista: "Aparece no céu de noite.", dia: 2 },
  { palavra: "jacaré", figura: "🐊", alvo: "ʒakaɾɛ", pista: "Tem a boca grande e mora no rio.", dia: 2 },
  { palavra: "dente", figura: "🦷", alvo: "dẽtʃi", pista: "A gente escova depois de comer.", dia: 2 },
  { palavra: "telefone", figura: "📞", alvo: "telefɔni", pista: "Serve para ligar para alguém.", dia: 2 },
  { palavra: "coelho", figura: "🐰", alvo: "kueʎu", pista: "Tem orelha comprida e come cenoura.", dia: 2 },
  { palavra: "livro", figura: "📖", alvo: "livɾu", pista: "Tem histórias para ler.", dia: 2 },
  { palavra: "bruxa", figura: "🧙", alvo: "bɾuʃa", pista: "Voa de vassoura nas histórias.", dia: 2 },
  { palavra: "blusa", figura: "👚", alvo: "bluza", pista: "A gente veste no corpo.", dia: 2 },
  { palavra: "garfo", figura: "🍴", alvo: "gaɾfu", pista: "A gente espeta a comida com ele.", dia: 2 },
  { palavra: "máscara", figura: "🎭", alvo: "maskaɾa", pista: "A gente usa no rosto no carnaval.", dia: 2 },
  { palavra: "peixe", figura: "🐟", alvo: "pejʃi", pista: "Ele nada no rio.", dia: 2 },
  { palavra: "aranha", figura: "🕷️", alvo: "aɾɐɲa", pista: "Tem oito pernas e faz teia.", dia: 2 },
  { palavra: "relógio", figura: "⌚", alvo: "ʁelɔʒiu", pista: "Mostra as horas.", dia: 2 },
  { palavra: "cobra", figura: "🐍", alvo: "kɔbɾa", pista: "Não tem pernas e se arrasta.", dia: 2 },
  { palavra: "abelha", figura: "🐝", alvo: "abeʎa", pista: "Faz mel.", dia: 2 },
  // dia 3
  { palavra: "xícara", figura: "☕", alvo: "ʃikaɾa", pista: "A gente toma café nela.", dia: 3 },
  { palavra: "foguete", figura: "🚀", alvo: "fogetʃi", pista: "Vai até a lua.", dia: 3 },
  { palavra: "olho", figura: "👁️", alvo: "oʎu", pista: "A gente vê com ele.", dia: 3 },
  { palavra: "bicicleta", figura: "🚲", alvo: "bisiklɛta", pista: "Tem duas rodas e a gente pedala.", dia: 3 },
  { palavra: "árvore", figura: "🌳", alvo: "aɾvoɾi", pista: "Dá sombra e frutas.", dia: 3 },
  { palavra: "esquilo", figura: "🐿️", alvo: "eskilu", pista: "Come nozes e sobe em árvore.", dia: 3 },
  { palavra: "tesoura", figura: "✂️", alvo: "tezowɾa", pista: "Serve para cortar papel.", dia: 3 },
  { palavra: "cenoura", figura: "🥕", alvo: "senowɾa", pista: "É laranja e o coelho come.", dia: 3 },
  { palavra: "tigre", figura: "🐯", alvo: "tʃigɾi", pista: "É um gato grande e listrado.", dia: 3 },
  { palavra: "banana", figura: "🍌", alvo: "banɐna", pista: "É amarela e o macaco gosta.", dia: 3 },
  { palavra: "unha", figura: "💅", alvo: "uɲa", pista: "Fica na ponta do dedo.", dia: 3 },
  { palavra: "cachorro", figura: "🐶", alvo: "kaʃoʁu", pista: "Ele faz au au.", dia: 3 },
  { palavra: "queijo", figura: "🧀", alvo: "kejʒu", pista: "É amarelo e o rato gosta.", dia: 3 },
  { palavra: "joaninha", figura: "🐞", alvo: "ʒoaɲiɲa", pista: "É vermelha com bolinhas pretas.", dia: 3 },
  { palavra: "garrafa", figura: "🍾", alvo: "gaʁafa", pista: "Guarda água ou suco.", dia: 3 },
  { palavra: "rosa", figura: "🌹", alvo: "ʁɔza", pista: "É uma flor com espinhos.", dia: 3 },
  { palavra: "borboleta", figura: "🦋", alvo: "boɾboleta", pista: "Voa e tem asas coloridas.", dia: 3 },
  { palavra: "macaco", figura: "🐒", alvo: "makaku", pista: "Pula nos galhos e come banana.", dia: 3 },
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
/* Compreensão: comandos com objetos que toda casa tem (itens próprios) */
/* ------------------------------------------------------------------ */
export interface Comando {
  id: string;
  nivel: 1 | 2 | 3 | 4;
  texto: string;
  idadeMinMeses: number;
}

export const COMANDOS: Comando[] = [
  { id: "C1a", nivel: 1, texto: "Mostra o seu nariz.", idadeMinMeses: 18 },
  { id: "C1b", nivel: 1, texto: "Me dá a colher.", idadeMinMeses: 18 },
  { id: "C1c", nivel: 1, texto: "Cadê o seu pé?", idadeMinMeses: 18 },
  { id: "C2a", nivel: 2, texto: "Pega a colher e coloca dentro do copo.", idadeMinMeses: 24 },
  { id: "C2b", nivel: 2, texto: "Bate palma e depois mostra a sua mão.", idadeMinMeses: 24 },
  { id: "C2c", nivel: 2, texto: "Pega o copo e entrega para o adulto.", idadeMinMeses: 24 },
  { id: "C3a", nivel: 3, texto: "Coloca a colher embaixo do copo.", idadeMinMeses: 36 },
  { id: "C3b", nivel: 3, texto: "Coloca o copo atrás de você.", idadeMinMeses: 36 },
  { id: "C3c", nivel: 3, texto: "Me mostra o que a gente usa para beber água.", idadeMinMeses: 36 },
  { id: "C4a", nivel: 4, texto: "Antes de pegar o copo, bate palma duas vezes.", idadeMinMeses: 54 },
  { id: "C4b", nivel: 4, texto: "Se você tiver um irmão, levanta a mão. Se não tiver, bate o pé.", idadeMinMeses: 60 },
  { id: "C4c", nivel: 4, texto: "Pega a colher, coloca no copo e depois fecha os olhos.", idadeMinMeses: 54 },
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
/* Consciência fonológica (5 anos ou mais)                             */
/* ------------------------------------------------------------------ */
export interface ItemConsciencia {
  id: string;
  pergunta: string;
  resposta: string; // normalizada
  tipo: "silabas" | "rima" | "som_inicial";
}

export const CONSCIENCIA: ItemConsciencia[] = [
  { id: "S1", tipo: "silabas", pergunta: "Olha: sa-pa-to tem três palmas. Agora você: quantas palmas tem a palavra cavalo?", resposta: "3" },
  { id: "S2", tipo: "silabas", pergunta: "Quantas palmas tem a palavra borboleta?", resposta: "4" },
  { id: "S3", tipo: "silabas", pergunta: "Quantas palmas tem a palavra pé?", resposta: "1" },
  { id: "R1", tipo: "rima", pergunta: "Qual termina igual a pão: mão ou pé?", resposta: "mao" },
  { id: "R2", tipo: "rima", pergunta: "Qual termina igual a janela: panela ou sapato?", resposta: "panela" },
  { id: "I1", tipo: "som_inicial", pergunta: "Qual começa igual a macaco: mala ou bola?", resposta: "mala" },
  { id: "I2", tipo: "som_inicial", pergunta: "Qual começa igual a sapo: sino ou dado?", resposta: "sino" },
];
