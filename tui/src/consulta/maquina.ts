/**
 * Máquina de estados da consulta diária de 30 minutos (Seção 4.5).
 * O relógio é do orquestrador, não do modelo: o Claude recebe a etapa atual
 * e o tempo restante a cada turno.
 */

export type Etapa =
  | "preparacao"
  | "acolhida_e_seguranca"
  | "retorno_das_tarefas"
  | "aquecimento"
  | "trabalho_principal"
  | "uso_na_conversa"
  | "sondas_da_semana"
  | "orientacao_a_familia"
  | "fechamento"
  | "encerrada"
  | "interrompida";

export interface JanelaEtapa {
  etapa: Etapa;
  inicioMin: number;
  fimMin: number;
  objetivo: string;
}

const ROTEIRO_BASE: JanelaEtapa[] = [
  { etapa: "acolhida_e_seguranca", inicioMin: 0, fimMin: 3, objetivo: "Cumprimentar pelo nome, perguntar o humor, confirmar o adulto presente e fazer as três perguntas do semáforo." },
  { etapa: "retorno_das_tarefas", inicioMin: 3, fimMin: 6, objetivo: "Perguntar como foram as tarefas de casa de ontem, registrar o que foi feito e as dificuldades." },
  { etapa: "aquecimento", inicioMin: 6, fimMin: 10, objetivo: "Escuta e atenção, respiração, movimentos de lábios e língua." },
  { etapa: "trabalho_principal", inicioMin: 10, fimMin: 20, objetivo: "Alvo do dia com hierarquia de pistas; muitas tentativas, em forma de desafio ou jogo, com temas do jovem." },
  { etapa: "uso_na_conversa", inicioMin: 20, fimMin: 25, objetivo: "Usar o alvo numa conversa, num relato ou numa explicação sobre um assunto que o jovem escolhe." },
  { etapa: "orientacao_a_familia", inicioMin: 25, fimMin: 28, objetivo: "Combinar a tarefa de casa com o jovem e dizer ao adulto como apoiar sem vigiar nem corrigir na frente dos outros." },
  { etapa: "fechamento", inicioMin: 28, fimMin: 30, objetivo: "Resumo em uma frase, celebrar o esforço, entregar tarefas de casa e combinar amanhã." },
];

export interface ConfigConsulta {
  idadeMeses: number;
  diaDeMedir: boolean;
  /** Consultas já concluídas hoje para este jovem. */
  consultasHoje: number;
  adultoConfirmado: boolean;
  /** Bloqueio vindo do semáforo de segurança. */
  semaforoPermite: boolean;
}

export interface Estado {
  etapa: Etapa;
  /** Minutos de atividade (pausas não contam). */
  minutosAtivos: number;
  pausas: number;
  modo: "crianca_e_adulto" | "so_adulto";
  roteiro: JanelaEtapa[];
  eventos: Array<{ minuto: number; tipo: string; detalhe?: string }>;
}

export class ErroConsulta extends Error {}

export function roteiroDoDia(cfg: Pick<ConfigConsulta, "diaDeMedir">): JanelaEtapa[] {
  return ROTEIRO_BASE.map((j) =>
    cfg.diaDeMedir && j.etapa === "uso_na_conversa"
      ? { ...j, etapa: "sondas_da_semana", objetivo: "Sondas rápidas dos alvos, sem pista e sem correção, em palavras não treinadas." }
      : j,
  );
}

/** Regras para abrir a consulta. Lança erro com mensagem para a família. */
export function iniciar(cfg: ConfigConsulta): Estado {
  if (cfg.consultasHoje >= 1) {
    throw new ErroConsulta("A consulta de hoje já foi feita. O resto do dia é das tarefas de casa. Até amanhã!");
  }
  if (!cfg.semaforoPermite) {
    throw new ErroConsulta("Hoje não vamos fazer a consulta. Siga a orientação de segurança que eu li.");
  }
  if (!cfg.adultoConfirmado) {
    throw new ErroConsulta("Preciso de um adulto junto de você para começar.");
  }
  return {
    etapa: "preparacao",
    minutosAtivos: 0,
    pausas: 0,
    modo: "crianca_e_adulto",
    roteiro: roteiroDoDia(cfg),
    eventos: [{ minuto: 0, tipo: "inicio" }],
  };
}

export function etapaPorTempo(estado: Estado): Etapa {
  if (estado.etapa === "encerrada" || estado.etapa === "interrompida" || estado.etapa === "preparacao") return estado.etapa;
  const m = estado.minutosAtivos;
  for (const j of estado.roteiro) if (m >= j.inicioMin && m < j.fimMin) return j.etapa;
  return "fechamento";
}

/** Câmera, luz e ruído conferidos: a consulta começa. */
export function preparacaoConcluida(estado: Estado): Estado {
  if (estado.etapa !== "preparacao") return estado;
  return { ...estado, etapa: "acolhida_e_seguranca", eventos: [...estado.eventos, { minuto: 0, tipo: "preparacao_ok" }] };
}

/** Avança o relógio ativo. */
export function passarTempo(estado: Estado, minutos: number): Estado {
  if (estado.etapa === "encerrada" || estado.etapa === "interrompida" || estado.etapa === "preparacao") return estado;
  const minutosAtivos = Math.min(30, estado.minutosAtivos + Math.max(0, minutos));
  const novo = { ...estado, minutosAtivos };
  return { ...novo, etapa: etapaPorTempo(novo) };
}

export type SinalCansaco = "dispersou" | "chorou" | "recusou";

/**
 * Regra do cansaço: pausa → troca de atividade → passa a orientar só o adulto.
 * Nunca vira cobrança.
 */
export function registrarCansaco(estado: Estado, sinal: SinalCansaco): { estado: Estado; conduta: "pausa" | "trocar_brincadeira" | "orientar_so_adulto" } {
  const pausas = estado.pausas + 1;
  const conduta = sinal === "chorou" || pausas >= 3 ? "orientar_so_adulto" : pausas === 1 ? "pausa" : "trocar_brincadeira";
  return {
    estado: {
      ...estado,
      pausas,
      modo: conduta === "orientar_so_adulto" ? "so_adulto" : estado.modo,
      eventos: [...estado.eventos, { minuto: estado.minutosAtivos, tipo: "cansaco", detalhe: `${sinal} → ${conduta}` }],
    },
    conduta,
  };
}

export function interromper(estado: Estado, motivo: string): Estado {
  return { ...estado, etapa: "interrompida", eventos: [...estado.eventos, { minuto: estado.minutosAtivos, tipo: "interrupcao", detalhe: motivo }] };
}

export function encerrar(estado: Estado): Estado {
  return { ...estado, etapa: "encerrada", eventos: [...estado.eventos, { minuto: estado.minutosAtivos, tipo: "fim" }] };
}

/** Uma consulta por semana é dia de medir (padrão: a cada 7 dias desde a última). */
export function ehDiaDeMedir(diasDesdeUltimaSonda: number | null): boolean {
  return diasDesdeUltimaSonda === null || diasDesdeUltimaSonda >= 7;
}

/** Texto curto que o orquestrador manda ao Claude a cada turno. */
export function resumoParaModelo(estado: Estado, idadeMeses: number): string {
  const etapa = etapaPorTempo(estado);
  const janela = estado.roteiro.find((j) => j.etapa === etapa);
  const restante = Math.max(0, 30 - estado.minutosAtivos);
  const adolescente = idadeMeses >= 144;
  return [
    `Etapa: ${etapa}. Minuto ${Math.floor(estado.minutosAtivos)} de 30 (restam ${Math.ceil(restante)}).`,
    janela ? `Objetivo da etapa: ${janela.objetivo}` : "",
    estado.modo === "so_adulto" ? "Modo: o jovem está cansado ou não quer seguir; respeite, fale só com o adulto e combine a tarefa sem pressão." : "",
    adolescente ? "Adolescente: fale de igual para igual, dê escolhas e não exponha o jovem." : "Pré-adolescente de 10 ou 11 anos: frases simples e diretas, sem infantilizar.",
  ]
    .filter(Boolean)
    .join("\n");
}
