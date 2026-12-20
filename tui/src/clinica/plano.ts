/**
 * Motor de plano (Seção 4.4). Determinístico e explicável: cada escolha
 * carrega o motivo e a regra que a produziu.
 */
import { REGRAS } from "./versao.js";
import type { MapaFonologico, Processo, Posicao } from "./fonologia.js";
import { IDADE_AQUISICAO_MESES } from "./fonologia.js";
import type { Restricao } from "./semaforo.js";
import { emeEsperada } from "./linguagem.js";

export type Abordagem =
  | "modo_ponto_estimulacao_de_linguagem"
  | "contraste_fonologico"
  | "ensino_de_som_com_hierarquia_de_pistas"
  | "estimulacao_geral_e_orientacao_familiar"
  | "higiene_vocal"
  | "orientacao_ambiental_de_fluencia";

export type DegrauHierarquia = "som_isolado" | "silaba" | "palavra" | "frase" | "conversa";

export const HIERARQUIA_DE_PISTAS = [
  "modelo (Tuí faz o som)",
  "pista visual (boca animada e espelho)",
  "pista descrita ao adulto (toque, objeto, ar na mão)",
  "imitação (fazer junto)",
  "produção sozinha",
] as const;

export interface Alvo {
  id: string;
  tipo: "som" | "processo" | "linguagem" | "interacao" | "voz" | "fluencia";
  descricao: string;
  som?: string;
  posicao?: Posicao;
  processo?: Processo;
  degrauInicial?: DegrauHierarquia;
  tentativasPorConsulta: number;
  criterioDeAvanco: string;
  motivo: string;
  regra: string;
}

export interface Plano {
  abordagem: Abordagem;
  alvos: Alvo[];
  frequencia: string;
  duracaoMinutos: number;
  proporcaoAdultoBrincando: number;
  cicloSemanas: number;
  explicacao: string[];
  regrasVersao: string;
}

export interface PerfilParaPlano {
  idadeMeses: number;
  mapa?: MapaFonologico;
  /** Sons com estimulabilidade positiva (a criança consegue imitar com modelo). */
  estimulaveis?: string[];
  emeP?: number;
  /** 0–1: proporção de comandos compreendidos na prova receptiva. */
  compreensao?: number;
  turnosPorMinuto?: number;
  restricoes: Restricao[];
}

/** Ganho aproximado de inteligibilidade por som (frequência no PB). REVISAR. */
const PESO_FREQUENCIA: Record<string, number> = {
  s: 10, t: 9, d: 9, k: 8, ɾ: 8, n: 7, m: 7, l: 7, p: 6, ʁ: 5, v: 5, b: 5, z: 5, g: 4, f: 4, ʃ: 4, ʒ: 3, ɲ: 2, ʎ: 2,
};

const CRITERIO_PADRAO = "80% de acerto sem pista em duas sondas seguidas, em palavras não treinadas";

export function gerarPlano(perfil: PerfilParaPlano): Plano {
  const explicacao: string[] = [];
  const alvos: Alvo[] = [];
  const r = new Set(perfil.restricoes);
  const idade = perfil.idadeMeses;
  const pequeno = idade < 48;
  const proporcaoAdultoBrincando = idade < 48 ? 0.7 : idade < 72 ? 0.4 : 0.25;

  // Restrições do semáforo mandam no plano.
  if (r.has("so_higiene_vocal")) {
    explicacao.push("Há sinal de voz que precisa de exame médico; até lá, só cuidados com a voz.");
    alvos.push({
      id: "voz-higiene",
      tipo: "voz",
      descricao: "Cuidados com a voz no dia a dia",
      tentativasPorConsulta: 0,
      criterioDeAvanco: "manter até o exame",
      motivo: "rouquidão persistente encaminhada",
      regra: "R-SEG-VOZ",
    });
    return fechar("higiene_vocal");
  }

  const soLinguagem = r.has("so_estimulacao_de_linguagem") || r.has("so_estimulacao_geral");
  if (r.has("sem_tecnica_direta_de_fluencia")) {
    explicacao.push("Fala travando com esforço: nada de técnica direta; o adulto aprende a deixar a conversa mais tranquila.");
    alvos.push({
      id: "fluencia-ambiente",
      tipo: "fluencia",
      descricao: "Conversa sem pressa: adulto fala devagar, espera e não pede para repetir",
      tentativasPorConsulta: 0,
      criterioDeAvanco: "manter até atendimento presencial",
      motivo: "gagueira com esforço ou sofrimento encaminhada",
      regra: "R-SEG-FLU",
    });
  }

  // Linguagem e interação
  const eme = perfil.emeP;
  const esperado = emeEsperada(idade);
  const linguagemAbaixo = eme !== undefined && eme < esperado * 0.75;
  const compreensaoBaixa = perfil.compreensao !== undefined && perfil.compreensao < 0.7;
  if (linguagemAbaixo || compreensaoBaixa || r.has("manter_modo_ponto") || (pequeno && soLinguagem)) {
    const motivos: string[] = [];
    if (linguagemAbaixo) motivos.push(`frases com média de ${eme} palavras, abaixo do esperado (~${esperado}) para a idade`);
    if (compreensaoBaixa) motivos.push("compreensão de pedidos abaixo do esperado");
    if (r.has("manter_modo_ponto")) motivos.push("encaminhamento ao desenvolvimento: Modo Ponto mantido como apoio");
    if (motivos.length === 0) motivos.push("criança pequena com restrição de treino de sons: estimulação de linguagem");
    alvos.push({
      id: "linguagem-expansao",
      tipo: "linguagem",
      descricao: "Expandir frases: o adulto repete a fala da criança acrescentando uma palavra",
      tentativasPorConsulta: 20,
      criterioDeAvanco: `média de palavras por frase subir ${Math.max(0.5, Math.round((esperado - (eme ?? 0)) * 5) / 10)} em relação à linha de base`,
      motivo: motivos.join("; "),
      regra: "R-LIN-01",
    });
    if ((perfil.turnosPorMinuto ?? 99) < 2) {
      alvos.push({
        id: "interacao-espera",
        tipo: "interacao",
        descricao: "Esperar cinco segundos e seguir o interesse da criança",
        tentativasPorConsulta: 10,
        criterioDeAvanco: "pelo menos 2 turnos de conversa por minuto na brincadeira gravada",
        motivo: `poucos turnos de conversa (${perfil.turnosPorMinuto ?? "?"} por minuto)`,
        regra: "R-INT-01",
      });
    }
  }

  // Sons da fala (só se não houver restrição)
  if (!soLinguagem && perfil.mapa) {
    const m = perfil.mapa;
    const estimulaveis = new Set(perfil.estimulaveis ?? []);
    const processosFora = m.processos
      .filter((p) => !p.esperadoParaIdade && p.ocorrencias >= 3 && p.processo !== "substituicao_outra")
      .sort((a, b) => b.ocorrencias - a.ocorrencias);

    if (processosFora.length > 0) {
      const p = processosFora[0]!;
      alvos.push({
        id: `processo-${p.processo}`,
        tipo: "processo",
        processo: p.processo,
        descricao: `Trabalhar o padrão "${nomeProcesso(p.processo)}" com pares de palavras que mudam de sentido`,
        degrauInicial: "palavra",
        tentativasPorConsulta: 60,
        criterioDeAvanco: CRITERIO_PADRAO,
        motivo: `${p.ocorrencias} ocorrências; ${p.atipico ? "padrão incomum em qualquer idade" : "já deveria ter sido superado na idade da criança"}`,
        regra: p.atipico ? "R-FON-ATIP" : "R-FON-01",
      });
      explicacao.push(`Primeiro alvo: o padrão "${nomeProcesso(p.processo)}", porque afeta muitos sons de uma vez.`);
    }

    // Sons isolados ausentes que já eram esperados
    const sons = m.inventario
      .filter((i) => i.esperadoParaIdade && (i.status === "ausente" || i.status === "em_aquisicao"))
      .map((i) => ({
        ...i,
        pontuacao:
          (PESO_FREQUENCIA[i.som] ?? 3) +
          (estimulaveis.has(i.som) ? 6 : 0) + // estimulável primeiro: mais chance de sucesso rápido
          (i.status === "em_aquisicao" ? 2 : 0) +
          Math.max(0, (idade - (IDADE_AQUISICAO_MESES[`${i.som}:${i.posicao}`] ?? 60)) / 12),
      }))
      .sort((a, b) => b.pontuacao - a.pontuacao);

    const maxSons = alvos.some((a) => a.tipo === "processo") ? 1 : 2;
    for (const s of sons.slice(0, maxSons)) {
      const est = estimulaveis.has(s.som);
      alvos.push({
        id: `som-${s.som}-${s.posicao}`,
        tipo: "som",
        som: s.som,
        posicao: s.posicao,
        descricao: `Som /${s.som}/ (${s.posicao === "coda" ? "fim de sílaba" : s.posicao === "onset_complexo" ? "encontro" : "início de sílaba"})`,
        degrauInicial: est ? "silaba" : "som_isolado",
        tentativasPorConsulta: pequeno ? 40 : 80,
        criterioDeAvanco: CRITERIO_PADRAO,
        motivo:
          `${s.acertos}/${s.tentativas} acertos; esperado a partir de ~${Math.round((IDADE_AQUISICAO_MESES[`${s.som}:${s.posicao}`] ?? 60) / 12 * 10) / 10} anos` +
          (est ? "; consegue imitar com modelo (estimulável)" : "; ainda não imita: começa pelo som isolado"),
        regra: "R-SOM-01",
      });
    }
    if (sons.length === 0 && processosFora.length === 0) {
      explicacao.push("Nenhum som fora do esperado para a idade com dados suficientes.");
    }
    const incertos = m.inventario.filter((i) => i.status === "incerto").map((i) => i.som);
    if (incertos.length) {
      explicacao.push(`Sons com poucas tentativas para julgar (${[...new Set(incertos)].join(", ")}): serão medidos de novo.`);
    }
  }

  const temSom = alvos.some((a) => a.tipo === "som" || a.tipo === "processo");
  const abordagem: Abordagem = r.has("so_estimulacao_geral")
    ? "estimulacao_geral_e_orientacao_familiar"
    : r.has("sem_tecnica_direta_de_fluencia") && !temSom
      ? "orientacao_ambiental_de_fluencia"
      : alvos.some((a) => a.tipo === "processo")
        ? "contraste_fonologico"
        : temSom && !pequeno
          ? "ensino_de_som_com_hierarquia_de_pistas"
          : "modo_ponto_estimulacao_de_linguagem";

  if (alvos.length === 0) {
    explicacao.push("Sem alvo prioritário: manter brincadeiras de conversa e medir de novo no próximo ciclo.");
    alvos.push({
      id: "manutencao",
      tipo: "linguagem",
      descricao: "Conversa e leitura compartilhada no dia a dia",
      tentativasPorConsulta: 10,
      criterioDeAvanco: "reavaliar no fim do ciclo",
      motivo: "nenhum alvo fora do esperado com dados suficientes",
      regra: "R-MAN-01",
    });
  }
  return fechar(abordagem);

  function fechar(abordagemFinal: Abordagem): Plano {
    explicacao.push(
      pequeno
        ? "Criança pequena: a maior parte da consulta é o adulto brincando, guiado pelo Tuí."
        : "A partir de 4 anos, cresce a parte em que o Tuí conversa direto com a criança, com o adulto ao lado.",
    );
    return {
      abordagem: abordagemFinal,
      alvos: alvos.slice(0, 3),
      frequencia: "1 consulta por dia, 7 dias por semana, mais 1 a 3 tarefas de casa por dia",
      duracaoMinutos: 30,
      proporcaoAdultoBrincando,
      cicloSemanas: 4,
      explicacao,
      regrasVersao: REGRAS.versao,
    };
  }
}

export function nomeProcesso(p: Processo): string {
  const nomes: Record<Processo, string> = {
    reducao_de_encontro_consonantal: "tirar um som do encontro (prato → pato)",
    apagamento_de_coda: "tirar o som do fim da sílaba (porta → pota)",
    apagamento_de_consoante_inicial: "tirar o som do começo (bola → ola)",
    plosivacao: "trocar som de sopro por som de estouro (sapo → tapo)",
    frontalizacao_de_velares: "trocar sons do fundo pelos da frente (casa → tasa)",
    frontalizacao_de_palatais: "trocar o chiado pelo s (chave → save)",
    posteriorizacao: "trocar sons da frente pelos do fundo (tatu → cacu)",
    ensurdecimento: "tirar o vozeamento (gato → cato)",
    sonorizacao: "colocar vozeamento (pato → bato)",
    simplificacao_de_liquidas: "trocar l e r (barata → balata)",
    substituicao_outra: "outras trocas",
  };
  return nomes[p];
}
