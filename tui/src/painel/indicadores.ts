/**
 * Painel do gestor municipal (Seções 11 e 15): indicadores AGREGADOS de
 * cobertura, uso, segurança e qualidade da IA.
 *
 * Proteção de dados (LGPD art. 14, ECA): nada que identifique um jovem sai
 * daqui — sem nome, id, data de nascimento ou texto de fala. Toda contagem
 * entre 1 e 4 é suprimida ("menos de 5"), e taxas calculadas sobre grupos
 * pequenos também, para que ninguém seja reconhecido por exclusão.
 */
import type { Repositorio } from "../armazenamento/repositorio.js";
import { contatoNoPrazo } from "../retaguarda/fila.js";
import { idadeEmMeses } from "../clinica/faixa.js";
import type { TipoDecisao } from "../clinica/decisao.js";

export const MINIMO_PARA_MOSTRAR = 5;
/** Sem consulta há este número de dias, depois de ter começado: conta como abandono. */
export const DIAS_PARA_ABANDONO = 14;

/** Número que pode ter sido suprimido. */
export type Contagem = { valor: number } | { suprimido: true };
/** Taxa (0–1) que pode ter sido suprimida por base pequena. */
export type Taxa = { valor: number; base: number } | { suprimido: true };

export function contagem(n: number): Contagem {
  return n > 0 && n < MINIMO_PARA_MOSTRAR ? { suprimido: true } : { valor: n };
}
export function taxa(num: number, base: number): Taxa {
  if (base < MINIMO_PARA_MOSTRAR || (num > 0 && num < MINIMO_PARA_MOSTRAR) || (base - num > 0 && base - num < MINIMO_PARA_MOSTRAR)) return { suprimido: true };
  return { valor: Math.round((num / base) * 1000) / 1000, base };
}

export interface Painel {
  periodo: { de: string; ate: string };
  geradoEm: string;
  cobertura: {
    cadastrados: Contagem;
    ativosNoPeriodo: Contagem;
    avaliacaoConcluida: Contagem;
    porFaixa: Record<"10 a 11 anos" | "12 a 14 anos" | "15 a 17 anos", Contagem>;
  };
  uso: {
    consultasConcluidas: Contagem;
    /** Mediana de consultas por semana entre os ativos. */
    consultasPorSemanaMediana: number | null;
    minutosMedios: number | null;
    tarefasFeitas: Taxa;
    abandono: Taxa;
  };
  seguranca: {
    alertasPorCor: Record<"vermelho" | "amarelo", Contagem>;
    alertasPorSinal: Record<string, Contagem>;
    jovensEncaminhados: Contagem;
    /** Sinais vermelhos que foram à retaguarda e tiveram contato com a família em até 24 h. */
    contatoEm24h: Taxa;
  };
  decisoes: Record<TipoDecisao, Contagem>;
  /** Aceite da Fase 1: quanto custa e quanto demora (null com menos de 5 consultas medidas). */
  custoELatencia: {
    consultasMedidas: Contagem;
    custoMedioPorConsultaUSD: number | null;
    primeiraFalaMedianaMs: number | null;
    transcricaoMedianaMs: number | null;
  };
  qualidadeIA: {
    tentativas: Contagem;
    /** Fração de tentativas que a IA não julgou por falta de confiança ("não sei"). */
    naoSei: Taxa;
  };
  aviso: string;
}

function mediana(xs: number[]): number | null {
  if (xs.length < MINIMO_PARA_MOSTRAR) return null;
  const o = [...xs].sort((a, b) => a - b);
  const m = Math.floor(o.length / 2);
  return o.length % 2 ? o[m]! : (o[m - 1]! + o[m]!) / 2;
}

export function calcularPainel(repo: Repositorio, opcoes: { de: string; ate: string; hoje?: Date }): Painel {
  const hoje = opcoes.hoje ?? new Date();
  const { de, ate } = opcoes;
  const noPeriodo = (d: string) => d >= de && d <= ate;
  const db = repo.dadosAgregaveis();

  const sessoes = db.sessoes.filter((s) => noPeriodo(s.data));
  const concluidas = sessoes.filter((s) => s.estado === "encerrada");
  const ativos = new Set(concluidas.map((s) => s.criancaId));
  const semanas = Math.max(1, (Date.parse(ate) - Date.parse(de) + 86_400_000) / (7 * 86_400_000));

  const porFaixa = { "10 a 11 anos": 0, "12 a 14 anos": 0, "15 a 17 anos": 0 };
  for (const c of db.criancas) {
    const anos = Math.floor(idadeEmMeses(c.nascimento, hoje) / 12);
    if (anos <= 11) porFaixa["10 a 11 anos"]++;
    else if (anos <= 14) porFaixa["12 a 14 anos"]++;
    else porFaixa["15 a 17 anos"]++;
  }

  const porJovem = [...ativos].map((id) => concluidas.filter((s) => s.criancaId === id).length / semanas);
  const minutos = concluidas.map((s) => s.minutosAtivos);

  const tarefas = db.tarefas.filter((t) => noPeriodo(t.data) && t.feita !== undefined);
  const comecaram = new Set(db.sessoes.filter((s) => s.estado === "encerrada").map((s) => s.criancaId));
  const ultimaPorJovem = new Map<string, string>();
  for (const s of db.sessoes) if (s.estado === "encerrada" && (ultimaPorJovem.get(s.criancaId) ?? "") < s.data) ultimaPorJovem.set(s.criancaId, s.data);
  const limiteAbandono = new Date(Date.parse(ate) - DIAS_PARA_ABANDONO * 86_400_000).toISOString().slice(0, 10);
  const encerrados = new Set(db.decisoes.filter((d) => d.tipo === "encerrar_com_manutencao").map((d) => d.criancaId));
  const abandonaram = [...comecaram].filter((id) => !encerrados.has(id) && (ultimaPorJovem.get(id) ?? "") < limiteAbandono).length;

  const alertas = db.alertas.filter((a) => noPeriodo(a.em.slice(0, 10)));
  const porSinal: Record<string, number> = {};
  for (const a of alertas) porSinal[a.codigo] = (porSinal[a.codigo] ?? 0) + 1;
  const decisoes = db.decisoes.filter((d) => noPeriodo(d.em.slice(0, 10)));
  const encaminhados = new Set([...alertas.map((a) => a.criancaId), ...decisoes.filter((d) => d.tipo === "encaminhar").map((d) => d.criancaId)]);
  const tiposDecisao: TipoDecisao[] = ["avancar", "manter", "mudar_estrategia", "encerrar_com_manutencao", "encaminhar"];

  const idsSessao = new Set(sessoes.map((s) => s.id));
  const tentativas = db.tentativas.filter((t) => idsSessao.has(t.sessaoId));

  return {
    periodo: { de, ate },
    geradoEm: hoje.toISOString(),
    cobertura: {
      cadastrados: contagem(db.criancas.length),
      ativosNoPeriodo: contagem(ativos.size),
      avaliacaoConcluida: contagem(db.avaliacoes.filter((a) => a.consolidacao).length),
      porFaixa: {
        "10 a 11 anos": contagem(porFaixa["10 a 11 anos"]),
        "12 a 14 anos": contagem(porFaixa["12 a 14 anos"]),
        "15 a 17 anos": contagem(porFaixa["15 a 17 anos"]),
      },
    },
    uso: {
      consultasConcluidas: contagem(concluidas.length),
      consultasPorSemanaMediana: mediana(porJovem) === null ? null : Math.round(mediana(porJovem)! * 10) / 10,
      minutosMedios: minutos.length >= MINIMO_PARA_MOSTRAR ? Math.round(minutos.reduce((a, b) => a + b, 0) / minutos.length) : null,
      tarefasFeitas: taxa(tarefas.filter((t) => t.feita).length, tarefas.length),
      abandono: taxa(abandonaram, comecaram.size),
    },
    seguranca: {
      alertasPorCor: {
        vermelho: contagem(alertas.filter((a) => a.cor === "vermelho").length),
        amarelo: contagem(alertas.filter((a) => a.cor === "amarelo").length),
      },
      // sinal com menos de 5 casos nem aparece pelo nome: entra em "outros sinais"
      alertasPorSinal: (() => {
        const grandes = Object.entries(porSinal).filter(([, v]) => v >= MINIMO_PARA_MOSTRAR);
        const outros = Object.entries(porSinal).filter(([, v]) => v < MINIMO_PARA_MOSTRAR).reduce((s, [, v]) => s + v, 0);
        return Object.fromEntries([...grandes.map(([k, v]) => [k, contagem(v)] as const), ...(outros ? [["outros sinais", contagem(outros)] as const] : [])]);
      })(),
      jovensEncaminhados: contagem(encaminhados.size),
      contatoEm24h: (() => {
        const r = contatoNoPrazo(repo, noPeriodo);
        return taxa(r.noPrazo, r.casos);
      })(),
    },
    decisoes: Object.fromEntries(tiposDecisao.map((t) => [t, contagem(decisoes.filter((d) => d.tipo === t).length)])) as Painel["decisoes"],
    custoELatencia: (() => {
      const medidas = sessoes.flatMap((x) => (x.metricas ? [x.metricas] : []));
      const basta = medidas.length >= MINIMO_PARA_MOSTRAR;
      const media = (xs: number[]) => (xs.length >= MINIMO_PARA_MOSTRAR ? xs.reduce((a, b) => a + b, 0) / xs.length : null);
      const custo = media(medidas.flatMap((m) => (m.custoUSD === null ? [] : [m.custoUSD])));
      const fala = mediana(medidas.flatMap((m) => (m.primeiraFalaMs.mediana === null ? [] : [m.primeiraFalaMs.mediana])));
      const stt = mediana(medidas.flatMap((m) => (m.transcricaoMs.mediana === null ? [] : [m.transcricaoMs.mediana])));
      return {
        consultasMedidas: contagem(medidas.length),
        custoMedioPorConsultaUSD: custo === null ? null : Math.round(custo * 1000) / 1000,
        primeiraFalaMedianaMs: basta && fala !== null ? Math.round(fala) : null,
        transcricaoMedianaMs: basta && stt !== null ? Math.round(stt) : null,
      };
    })(),
    qualidadeIA: {
      tentativas: contagem(tentativas.length),
      naoSei: taxa(tentativas.filter((t) => t.julgamento === "nao_julgado").length, tentativas.length),
    },
    aviso: `Números entre 1 e ${MINIMO_PARA_MOSTRAR - 1} aparecem como “menos de ${MINIMO_PARA_MOSTRAR}” para proteger os jovens. Dados de pesquisa, sem nomes.`,
  };
}
