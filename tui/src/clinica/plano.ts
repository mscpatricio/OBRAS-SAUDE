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
  /** 10 a 17 anos: o Tuí conversa direto com o jovem (narrativa, explicação, resumo). */
  | "linguagem_e_narrativa"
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
  /** Sons com estimulabilidade positiva (consegue imitar com modelo). */
  estimulaveis?: string[];
  emeP?: number;
  /** 0–1: proporção de comandos compreendidos na prova receptiva. */
  compreensao?: number;
  turnosPorMinuto?: number;
  restricoes: Restricao[];
  /** Alvos que não entram (já atingidos, ou trocados por falta de progresso). */
  excluir?: string[];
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
  const jovem = idade >= 120;
  // 10+: o adulto fica por perto e apoia; quem conversa com o Tuí é o jovem
  const proporcaoAdultoBrincando = idade < 48 ? 0.7 : idade < 72 ? 0.4 : idade < 120 ? 0.25 : 0.1;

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
    explicacao.push(
      jovem
        ? "Fala travando com esforço ou sofrimento: nada de técnica direta até o atendimento presencial; em casa, conversa sem pressa e sem ninguém completar as frases."
        : "Fala travando com esforço: nada de técnica direta; o adulto aprende a deixar a conversa mais tranquila.",
    );
    alvos.push({
      id: "fluencia-ambiente",
      tipo: "fluencia",
      descricao: jovem
        ? "Conversa sem pressa: ninguém completa as frases nem interrompe; o jovem escolhe quando falar na frente dos outros"
        : "Conversa sem pressa: adulto fala devagar, espera e não pede para repetir",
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
    if (compreensaoBaixa) motivos.push(jovem ? "compreensão de textos ouvidos abaixo do esperado" : "compreensão de pedidos abaixo do esperado");
    if (r.has("manter_modo_ponto")) motivos.push("encaminhamento ao desenvolvimento: Modo Ponto mantido como apoio");
    if (motivos.length === 0) motivos.push("criança pequena com restrição de treino de sons: estimulação de linguagem");
    if (jovem) {
      if (linguagemAbaixo || (!compreensaoBaixa && motivos.length)) {
        alvos.push({
          id: "linguagem-narrativa",
          tipo: "linguagem",
          descricao: "Contar com começo, meio e fim: filmes, jogos, notícias e o próprio dia, ligando as ideias (porque, mas, então, depois)",
          tentativasPorConsulta: 6,
          criterioDeAvanco: `média de palavras por frase na narrativa subir ${Math.max(0.5, Math.round((esperado - (eme ?? 0)) * 5) / 10)} em relação à linha de base, com as partes da história em ordem`,
          motivo: motivos.join("; "),
          regra: "R-LIN-J01",
        });
      }
      if (compreensaoBaixa) {
        alvos.push({
          id: "linguagem-compreensao",
          tipo: "linguagem",
          descricao: "Ouvir um trecho curto e explicar com as próprias palavras: quem, o quê, por quê; depois, frases de duplo sentido",
          tentativasPorConsulta: 8,
          criterioDeAvanco: "80% de respostas aceitas em trechos novos, em duas sondas seguidas",
          motivo: motivos.join("; "),
          regra: "R-REC-J01",
        });
      }
    } else alvos.push({
      id: "linguagem-expansao",
      tipo: "linguagem",
      descricao: "Expandir frases: o adulto repete a fala da criança acrescentando uma palavra",
      tentativasPorConsulta: 20,
      criterioDeAvanco: `média de palavras por frase subir ${Math.max(0.5, Math.round((esperado - (eme ?? 0)) * 5) / 10)} em relação à linha de base`,
      motivo: motivos.join("; "),
      regra: "R-LIN-01",
    });
    if (!jovem && (perfil.turnosPorMinuto ?? 99) < 2) {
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
    const excluidos = new Set(perfil.excluir ?? []);
    const processosFora = m.processos
      .filter((p) => !p.esperadoParaIdade && p.ocorrencias >= 3 && p.processo !== "substituicao_outra")
      .filter((p) => !excluidos.has(`processo-${p.processo}`))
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
        motivo: `${p.ocorrencias} ocorrências; ${p.atipico ? "padrão incomum em qualquer idade" : "já deveria ter sido superado nesta idade"}`,
        regra: p.atipico ? "R-FON-ATIP" : "R-FON-01",
      });
      explicacao.push(`Primeiro alvo: o padrão "${nomeProcesso(p.processo)}", porque afeta muitos sons de uma vez.`);
    }

    // Sons isolados ausentes que já eram esperados
    const sons = m.inventario
      .filter((i) => i.esperadoParaIdade && (i.status === "ausente" || i.status === "em_aquisicao"))
      .filter((i) => !excluidos.has(`som-${i.som}-${i.posicao}`))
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
        tentativasPorConsulta: pequeno ? 40 : jovem ? 100 : 80,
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

  if (perfil.excluir?.length) {
    const fora = new Set(perfil.excluir);
    const ficam = alvos.filter((a) => !fora.has(a.id));
    if (ficam.length < alvos.length) explicacao.push(`Alvos que saem deste plano: ${[...fora].filter((id) => alvos.some((a) => a.id === id)).join(", ")}.`);
    alvos.splice(0, alvos.length, ...ficam);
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
          : jovem
            ? "linguagem_e_narrativa"
            : "modo_ponto_estimulacao_de_linguagem";

  if (alvos.length === 0) {
    explicacao.push(jovem ? "Sem alvo prioritário: manter conversa e leitura no dia a dia e medir de novo no próximo ciclo." : "Sem alvo prioritário: manter brincadeiras de conversa e medir de novo no próximo ciclo.");
    alvos.push({
      id: "manutencao",
      tipo: "linguagem",
      descricao: jovem ? "Conversa e leitura no dia a dia, de assuntos que o jovem escolhe" : "Conversa e leitura compartilhada no dia a dia",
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
        : jovem
          ? "De 10 a 17 anos: o Tuí conversa direto com o jovem; o adulto fica por perto, apoia as tarefas de casa e não corrige na frente dos outros."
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
