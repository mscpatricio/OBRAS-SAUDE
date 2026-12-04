import type { Toolchain } from '@pascalina/build';
import type { EsquemaJson } from '@pascalina/providers';
import type { ControleDeBuild } from './build';
import type { Plano } from './plano';

export type Modo = 'arquiteto' | 'construtor' | 'corretor' | 'revisor' | 'professor';

/** O que o agente conta para a IDE enquanto trabalha. */
export type EventoAgente =
  | { tipo: 'modo'; modo: Modo }
  | { tipo: 'texto'; trecho: string }
  | { tipo: 'ferramenta'; id: string; nome: string; resumo: string }
  | { tipo: 'resultado'; id: string; nome: string; ok: boolean; resumo: string }
  | { tipo: 'arquivo'; arquivo: string; acao: 'criado' | 'alterado' }
  | { tipo: 'plano'; plano: Plano }
  | { tipo: 'build'; ok: boolean; erros: number; tentativa: number; maximo: number; duracaoMs: number }
  | { tipo: 'entrega'; executavel: string; leiame: string }
  | { tipo: 'aviso'; texto: string };

/** O que as ferramentas enxergam do projeto e da IDE. */
export interface Contexto {
  /** Pasta do projeto aberto; nenhuma ferramenta le ou grava fora dela. */
  dir: string;
  lpi: string;
  toolchain: Toolchain | null;
  builds: ControleDeBuild;
  /** Pergunta a pessoa e espera a resposta (texto livre ou uma das opcoes). */
  perguntar(pergunta: string, opcoes: string[]): Promise<string>;
  evento(e: EventoAgente): void;
  sinal?: AbortSignal;
}

export interface Ferramenta {
  nome: string;
  descricao: string;
  esquema: EsquemaJson;
  /** Ferramentas que nao mudam o projeto ficam disponiveis nos modos de leitura. */
  somenteLeitura: boolean;
  /** Linha curta para o chat: o que esta chamada faz. */
  resumir(entrada: Record<string, unknown>): string;
  executar(entrada: Record<string, unknown>, ctx: Contexto): Promise<string>;
}

/** Erro que volta ao modelo como resultado de ferramenta com falha. */
export class ErroFerramenta extends Error {}
