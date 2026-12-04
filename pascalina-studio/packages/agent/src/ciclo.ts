// Ciclo do agente: conversa com o modelo, roda as ferramentas pedidas e conduz
// Arquiteto -> (aprovacao) -> Construtor -> build -> Corretor -> entrega.

import { appendFile, mkdir } from 'node:fs/promises';
import path from 'node:path';
import type { Toolchain } from '@pascalina/build';
import { ErroProvedor, textoDe, usosDe, type Bloco, type Mensagem, type Provedor } from '@pascalina/providers';
import { ControleDeBuild, type RelatorioDeBuild } from './build';
import { entregar } from './entrega';
import { extrairPlano } from './plano';
import { gravarConfig, lerConfig } from './projeto';
import { sistemaDe } from './prompts';
import { ferramentasDe } from './tools';
import { perguntarSobreRepetidos, relatorioParaModelo } from './tools/build';
import { ErroFerramenta, type Contexto, type EventoAgente, type Ferramenta, type Modo } from './tipos';
import { validarEntrada } from './validar';

/** Modos que a pessoa escolhe; o Corretor entra sozinho quando o build falha. */
export type ModoEscolhido = Exclude<Modo, 'corretor'>;

export type Situacao =
  /** O agente terminou a vez dele. */
  | 'concluido'
  | 'cancelado'
  /** O build continuou falhando ate acabar o numero de tentativas. */
  | 'limite-de-tentativas'
  /** A pessoa mandou parar quando o agente perguntou. */
  | 'parado-pela-pessoa'
  /** O modelo recusou o pedido. */
  | 'recusa'
  /** Voltas demais sem terminar: o agente foi interrompido para nao rodar sem fim. */
  | 'limite-de-voltas'
  | 'erro';

export interface OpcoesAgente {
  modo: ModoEscolhido;
  /** O que a pessoa escreveu. */
  texto: string;
  /** Conversa anterior neste modo; a funcao devolve a conversa atualizada. */
  historico: Mensagem[];
  provedor: Provedor;
  dir: string;
  lpi: string;
  toolchain: Toolchain | null;
  perguntar(pergunta: string, opcoes: string[]): Promise<string>;
  aoEvento(e: EventoAgente): void;
  /** Saida do compilador, linha a linha, para o console da IDE. */
  aoReceberLinhaDoBuild?(linha: string): void;
  sinal?: AbortSignal;
}

export interface ResultadoAgente {
  historico: Mensagem[];
  situacao: Situacao;
  /** Mensagem pronta para a pessoa quando situacao = 'erro'. */
  erro?: string;
  entrega: { executavel: string; leiame: string } | null;
  uso: { entrada: number; saida: number };
}

const MAXIMO_DE_VOLTAS = 150;
export const RESPOSTA_PARAR = 'Parar aqui';

class Cancelado extends Error {}

/** Historico de tudo o que o agente fez, em .pascalina/log/, uma linha JSON por acontecimento. */
class Registro {
  private fila: Promise<void> = Promise.resolve();
  private readonly arquivo: string;

  constructor(dir: string, modo: string) {
    const carimbo = new Date().toISOString().replace(/[:.]/g, '-');
    this.arquivo = path.join(dir, '.pascalina', 'log', `${carimbo}-${modo}.jsonl`);
  }

  escrever(acontecimento: Record<string, unknown>): void {
    const linha = JSON.stringify({ quando: new Date().toISOString(), ...acontecimento }) + '\n';
    this.fila = this.fila
      .then(async () => {
        await mkdir(path.dirname(this.arquivo), { recursive: true });
        await appendFile(this.arquivo, linha, 'utf8');
      })
      // o registro nunca derruba o agente
      .catch(() => undefined);
  }

  terminar(): Promise<void> {
    return this.fila;
  }
}

interface Rodada {
  provedor: Provedor;
  ctx: Contexto;
  registro: Registro;
  uso: { entrada: number; saida: number };
  /** A pessoa respondeu "Parar aqui" a uma pergunta do agente. */
  pediuParar: () => boolean;
}

type FimDaConversa = 'fim' | 'recusa' | 'limite-de-tentativas' | 'parado-pela-pessoa' | 'limite-de-voltas';

/** Conversa com o modelo ate ele terminar a vez, rodando as ferramentas que pedir. */
async function conversar(modo: Modo, mensagens: Mensagem[], ferramentas: Ferramenta[], r: Rodada): Promise<FimDaConversa> {
  const { ctx, registro } = r;
  const sistema = sistemaDe(modo);
  const descricoes = ferramentas.map((f) => ({ nome: f.nome, descricao: f.descricao, esquema: f.esquema }));
  ctx.evento({ tipo: 'modo', modo });

  for (let volta = 0; volta < MAXIMO_DE_VOLTAS; volta++) {
    if (ctx.sinal?.aborted) throw new Cancelado();
    const resposta = await r.provedor.conversar({
      sistema,
      mensagens,
      ferramentas: descricoes,
      aoTexto: (trecho) => ctx.evento({ tipo: 'texto', trecho }),
      sinal: ctx.sinal,
    });
    r.uso.entrada += resposta.uso.entrada;
    r.uso.saida += resposta.uso.saida;
    mensagens.push(resposta.mensagem);
    registro.escrever({ tipo: 'modelo', modo, fim: resposta.fim, texto: textoDe(resposta.mensagem), uso: resposta.uso });

    if (resposta.fim === 'recusa') return 'recusa';
    const usos = usosDe(resposta.mensagem);
    if (usos.length === 0) {
      if (resposta.fim === 'limite') ctx.evento({ tipo: 'aviso', texto: 'A resposta do modelo foi cortada pelo limite de tamanho.' });
      return 'fim';
    }

    // todo pedido de ferramenta recebe um resultado, mesmo que seja um erro: o modelo precisa do par completo
    const resultados: Bloco[] = [];
    let cancelado = false;
    for (const uso of usos) {
      const ferramenta = ferramentas.find((f) => f.nome === uso.nome);
      const entrada = (uso.entrada ?? {}) as Record<string, unknown>;
      let conteudo: string;
      let erro = false;
      if (cancelado || ctx.sinal?.aborted) {
        cancelado = true;
        [conteudo, erro] = ['Cancelado pela pessoa antes de rodar.', true];
      } else if (resposta.fim === 'limite') {
        // entrada cortada costuma parecer valida: nunca roda
        [conteudo, erro] = ['A resposta foi cortada antes de terminar esta chamada. Refaça em partes menores.', true];
      } else if (!ferramenta) {
        [conteudo, erro] = [`A ferramenta "${uso.nome}" não existe neste modo.`, true];
      } else {
        const problema = validarEntrada(ferramenta.esquema, uso.entrada);
        if (problema) {
          [conteudo, erro] = [JSON.stringify({ entrada_invalida: problema, recebido: JSON.stringify(uso.entrada).slice(0, 500) }), true];
        } else {
          ctx.evento({ tipo: 'ferramenta', id: uso.id, nome: uso.nome, resumo: ferramenta.resumir(entrada) });
          try {
            conteudo = await ferramenta.executar(entrada, ctx);
          } catch (e) {
            erro = true;
            conteudo = e instanceof ErroFerramenta ? e.message : `Falha interna da ferramenta: ${e instanceof Error ? e.message : String(e)}`;
          }
          ctx.evento({ tipo: 'resultado', id: uso.id, nome: uso.nome, ok: !erro, resumo: conteudo.split('\n')[0]!.slice(0, 200) });
        }
      }
      registro.escrever({ tipo: 'ferramenta', modo, nome: uso.nome, entrada: uso.entrada, erro, resultado: conteudo });
      resultados.push({ tipo: 'resultado', id: uso.id, nome: uso.nome, conteudo, ...(erro ? { erro: true } : {}) });
    }
    mensagens.push({ papel: 'pessoa', blocos: resultados });

    if (cancelado) throw new Cancelado();
    if (r.pediuParar()) return 'parado-pela-pessoa';
    if (modo === 'construtor' && ctx.builds.tentativasEsgotadas) return 'limite-de-tentativas';
  }
  return 'limite-de-voltas';
}

async function compilarEAvisar(ctx: Contexto): Promise<RelatorioDeBuild> {
  const relatorio = await ctx.builds.compilar(ctx.sinal);
  if (relatorio.cancelado) throw new Cancelado();
  ctx.evento({
    tipo: 'build',
    ok: relatorio.ok,
    erros: relatorio.errosNovos.length + relatorio.errosQueContinuam.length,
    tentativa: relatorio.tentativa,
    maximo: relatorio.maximo,
    duracaoMs: relatorio.duracaoMs,
  });
  return relatorio;
}

/**
 * Modo Corretor: a IDE compila, entrega os erros novos ao modelo, ele edita, a IDE compila de novo.
 * Para quando o build passa, quando as tentativas acabam ou quando a pessoa manda parar.
 */
async function corrigir(relatorio: RelatorioDeBuild, r: Rodada): Promise<{ fim: FimDaConversa; resumo: string }> {
  const { ctx } = r;
  const ferramentas = ferramentasDe('corretor');
  const mensagens: Mensagem[] = [];
  let atual = relatorio;
  while (!atual.ok) {
    if (atual.limiteAtingido) return { fim: 'limite-de-tentativas', resumo: '' };
    const orientacao = await perguntarSobreRepetidos(atual, ctx);
    if (r.pediuParar()) return { fim: 'parado-pela-pessoa', resumo: '' };
    mensagens.push({
      papel: 'pessoa',
      blocos: [{ tipo: 'texto', texto: `O build falhou. Resultado do compilador:\n${relatorioParaModelo(atual, orientacao)}` }],
    });
    const fim = await conversar('corretor', mensagens, ferramentas, r);
    if (fim !== 'fim') return { fim, resumo: '' };
    atual = await compilarEAvisar(ctx);
  }
  const falas = mensagens.filter((m) => m.papel === 'agente').map(textoDe).filter(Boolean);
  return { fim: 'fim', resumo: falas.join(' ') };
}

const SITUACAO: Record<FimDaConversa, Situacao> = {
  fim: 'concluido',
  recusa: 'recusa',
  'limite-de-tentativas': 'limite-de-tentativas',
  'parado-pela-pessoa': 'parado-pela-pessoa',
  'limite-de-voltas': 'limite-de-voltas',
};

/** Roda uma vez do agente no modo escolhido, do pedido da pessoa ate ele terminar. */
export async function executarAgente(opcoes: OpcoesAgente): Promise<ResultadoAgente> {
  const { modo, dir } = opcoes;
  const config = await lerConfig(dir);
  const registro = new Registro(dir, modo);
  const historico = [...opcoes.historico];
  const uso = { entrada: 0, saida: 0 };
  let alterou = false;
  let pediuParar = false;

  const evento = (e: EventoAgente): void => {
    if (e.tipo === 'arquivo') alterou = true;
    if (e.tipo !== 'texto') registro.escrever({ ...e, tipo: 'evento', evento: e.tipo });
    opcoes.aoEvento(e);
  };
  const ctx: Contexto = {
    dir,
    lpi: opcoes.lpi,
    toolchain: opcoes.toolchain,
    builds: new ControleDeBuild(
      dir,
      opcoes.lpi,
      opcoes.toolchain,
      config.tentativasPorBuild,
      (texto) => evento({ tipo: 'aviso', texto }),
      opcoes.aoReceberLinhaDoBuild,
    ),
    async perguntar(pergunta, opcoesDeResposta) {
      registro.escrever({ tipo: 'pergunta', pergunta, opcoes: opcoesDeResposta });
      const resposta = await opcoes.perguntar(pergunta, opcoesDeResposta);
      registro.escrever({ tipo: 'resposta', resposta });
      if (resposta.trim() === RESPOSTA_PARAR) pediuParar = true;
      return resposta;
    },
    evento,
    sinal: opcoes.sinal,
  };
  const rodada: Rodada = { provedor: opcoes.provedor, ctx, registro, uso, pediuParar: () => pediuParar };
  const terminar = async (situacao: Situacao, extra: Partial<ResultadoAgente> = {}): Promise<ResultadoAgente> => {
    registro.escrever({ tipo: 'fim', situacao, uso, ...(extra.erro ? { erro: extra.erro } : {}) });
    await registro.terminar();
    return { historico, situacao, entrega: null, uso, ...extra };
  };

  registro.escrever({ tipo: 'pedido', modo, provedor: opcoes.provedor.nome, modelo: opcoes.provedor.modelo, texto: opcoes.texto });

  try {
    if (modo === 'construtor' && config.plano && !config.planoAprovado) {
      return await terminar('erro', { erro: 'Há um plano proposto que ainda não foi aprovado. Aprove o plano (ou peça mudanças no Modo Arquiteto) antes de construir.' });
    }
    // o plano aprovado abre a conversa do Construtor: e o contrato do que sera construido
    const comPlano = modo === 'construtor' && config.plano && historico.length === 0;
    const texto = comPlano
      ? `Plano aprovado pela pessoa:\n\`\`\`json\n${JSON.stringify(config.plano, null, 2)}\n\`\`\`\n\nPedido: ${opcoes.texto}`
      : opcoes.texto;
    historico.push({ papel: 'pessoa', blocos: [{ tipo: 'texto', texto }] });

    let fim = await conversar(modo, historico, ferramentasDe(modo), rodada);

    if (modo === 'arquiteto' && fim === 'fim') {
      let achado = extrairPlano(textoDe(historico.at(-1)!));
      if (achado && 'erro' in achado) {
        // uma chance de consertar o formato antes de incomodar a pessoa
        historico.push({
          papel: 'pessoa',
          blocos: [{ tipo: 'texto', texto: `A IDE não conseguiu ler o plano: ${achado.erro}. Envie o plano completo de novo, corrigido, no mesmo formato.` }],
        });
        fim = await conversar(modo, historico, ferramentasDe(modo), rodada);
        achado = fim === 'fim' ? extrairPlano(textoDe(historico.at(-1)!)) : null;
      }
      if (achado && 'plano' in achado) {
        await gravarConfig(dir, { ...(await lerConfig(dir)), plano: achado.plano, planoAprovado: false, descricao: config.descricao || opcoes.texto });
        evento({ tipo: 'plano', plano: achado.plano });
      } else if (achado) {
        evento({ tipo: 'aviso', texto: `O plano veio em formato inválido (${achado.erro}). Peça ao Arquiteto para refazer.` });
      }
    }

    if (modo === 'construtor' && fim === 'fim' && alterou) {
      // o trabalho so esta pronto com um build limpo feito pela IDE, nao pela palavra do modelo
      if (!ctx.builds.executavelAtual) {
        const relatorio = await compilarEAvisar(ctx);
        if (!relatorio.ok) {
          const correcao = await corrigir(relatorio, rodada);
          fim = correcao.fim;
          if (fim === 'fim') {
            historico.push({
              papel: 'pessoa',
              blocos: [{ tipo: 'texto', texto: `[IDE] O build final falhou e o Modo Corretor ajustou o projeto, que agora compila. Resumo do Corretor: ${correcao.resumo || 'sem resumo'}` }],
            });
          }
        }
      }
      const executavel = fim === 'fim' ? ctx.builds.executavelAtual : null;
      if (executavel) {
        const entrega = await entregar(dir, executavel, await lerConfig(dir));
        evento({ tipo: 'entrega', ...entrega });
        return await terminar('concluido', { entrega });
      }
    }
    if (fim === 'limite-de-voltas') evento({ tipo: 'aviso', texto: 'O agente foi interrompido depois de muitas voltas sem terminar.' });
    return await terminar(SITUACAO[fim]);
  } catch (e) {
    if (e instanceof Cancelado || (e instanceof ErroProvedor && e.especie === 'cancelado') || opcoes.sinal?.aborted) {
      return await terminar('cancelado');
    }
    return await terminar('erro', { erro: e instanceof Error ? e.message : String(e) });
  }
}

/** A pessoa aprovou o plano proposto: o Construtor passa a poder segui-lo. */
export async function aprovarPlano(dir: string): Promise<void> {
  const config = await lerConfig(dir);
  if (!config.plano) throw new Error('Não há plano para aprovar.');
  await gravarConfig(dir, { ...config, planoAprovado: true });
}
