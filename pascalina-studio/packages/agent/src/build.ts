// Controle dos builds do agente: commit antes de compilar, quais erros sao novos, quantas
// tentativas ja foram e quando um erro se repete a ponto de precisar da pessoa.

import { existsSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { compilar, errosDeOrigem, type MensagemCompilador, type Toolchain } from '@pascalina/build';
import { conferirFormularios } from './formularios';
import { registrarCommit } from './git';

/** Erro de build como o modelo recebe. */
export interface ErroDeBuild {
  arquivo: string | null;
  linha: number | null;
  coluna: number | null;
  nivel: 'fatal' | 'erro';
  mensagem: string;
  /** Linhas ao redor do erro, numeradas; so nos erros novos. */
  contexto?: string;
}

export interface RelatorioDeBuild {
  ok: boolean;
  cancelado: boolean;
  /** Falhas seguidas ate aqui, contando esta. Volta a zero quando um build passa. */
  tentativa: number;
  maximo: number;
  /** true quando as tentativas acabaram: o agente deve parar e relatar. */
  limiteAtingido: boolean;
  errosNovos: ErroDeBuild[];
  errosQueContinuam: ErroDeBuild[];
  /** Erros presentes em 3 builds seguidos: e hora de perguntar a pessoa. */
  errosRepetidos: ErroDeBuild[];
  avisos: number;
  executavel: string | null;
  commit: string | null;
  duracaoMs: number;
}

const LINHAS_DE_CONTEXTO = 20;
const REPETICOES_PARA_PERGUNTAR = 3;

/** Identidade de um erro entre builds: a linha muda a cada edicao, arquivo e mensagem nao. */
const chave = (e: { arquivo: string | null; mensagem: string }): string => `${e.arquivo ?? ''}|${e.mensagem}`;

export async function contextoDoErro(dir: string, arquivo: string | null, linha: number | null): Promise<string | undefined> {
  if (!arquivo || !linha) return undefined;
  const caminho = path.resolve(dir, arquivo);
  if (path.relative(dir, caminho).startsWith('..') || !existsSync(caminho)) return undefined;
  const linhas = (await readFile(caminho, 'utf8')).split(/\r?\n/);
  const inicio = Math.max(1, linha - LINHAS_DE_CONTEXTO / 2);
  const fim = Math.min(linhas.length, inicio + LINHAS_DE_CONTEXTO);
  const largura = String(fim).length;
  return linhas
    .slice(inicio - 1, fim)
    .map((texto, i) => `${inicio + i === linha ? '>' : ' '}${String(inicio + i).padStart(largura)} | ${texto}`)
    .join('\n');
}

export class ControleDeBuild {
  private falhasSeguidas = 0;
  private numeroDoBuild = 0;
  /** Em quantos builds seguidos cada erro apareceu. */
  private repeticoes = new Map<string, number>();
  private ultimoOk: { executavel: string } | null = null;
  /** Mudou algum fonte desde o ultimo build que passou? */
  private sujo = true;
  private avisouSemGit = false;

  constructor(
    private readonly dir: string,
    private readonly lpi: string,
    private readonly toolchain: Toolchain | null,
    readonly maximo: number,
    private readonly avisar: (texto: string) => void = () => {},
    private readonly aoReceberLinha?: (linha: string) => void,
  ) {}

  /** Uma ferramenta alterou o projeto: o ultimo build ja nao vale. */
  marcarAlteracao(): void {
    this.sujo = true;
  }

  /** Executavel do ultimo build que passou, se nada mudou desde entao. */
  get executavelAtual(): string | null {
    return !this.sujo && this.ultimoOk && existsSync(this.ultimoOk.executavel) ? this.ultimoOk.executavel : null;
  }

  get tentativasEsgotadas(): boolean {
    return this.falhasSeguidas >= this.maximo;
  }

  /** A pessoa orientou o agente: a contagem de repeticoes recomeca. */
  zerarRepeticoes(): void {
    this.repeticoes.clear();
  }

  /** A pessoa mandou continuar depois do limite: nova rodada de tentativas. */
  zerarTentativas(): void {
    this.falhasSeguidas = 0;
    this.repeticoes.clear();
  }

  async compilar(sinal?: AbortSignal): Promise<RelatorioDeBuild> {
    if (!this.toolchain) throw new Error('Toolchain não encontrada: instale o Lazarus ou aponte a pasta dele na IDE.');
    this.numeroDoBuild++;
    const commit = await registrarCommit(this.dir, `agente: antes do build ${this.numeroDoBuild}`);
    if (!commit.ok && !this.avisouSemGit) {
      this.avisouSemGit = true;
      this.avisar(`Sem commits automáticos: ${commit.motivo ?? 'git indisponível'}.`);
    }

    // primeiro os formularios: se o .lfm e a unit nao combinam, nem adianta chamar o compilador
    const inicio = Date.now();
    let mensagens: MensagemCompilador[] = await conferirFormularios(this.dir);
    let executavel: string | null = null;
    let cancelado = false;
    if (mensagens.length === 0) {
      const build = await compilar(this.toolchain, this.lpi, { sinal, aoReceberLinha: this.aoReceberLinha });
      mensagens = build.mensagens;
      executavel = build.ok ? build.executavel : null;
      cancelado = build.cancelado;
      if (!build.ok && !cancelado && errosDeOrigem(mensagens).length === 0) {
        // falhou sem mensagem reconhecida (ex.: lazbuild nao abriu o projeto): devolve o fim da saida
        mensagens = [
          { arquivo: null, linha: null, coluna: null, nivel: 'fatal', codigo: null, mensagem: build.saida.trim().split(/\r?\n/).slice(-8).join(' / ') },
        ];
      }
    }
    const base = { cancelado, maximo: this.maximo, avisos: mensagens.filter((m) => m.nivel === 'aviso').length, commit: commit.commit, duracaoMs: Date.now() - inicio };

    if (executavel) {
      this.falhasSeguidas = 0;
      this.repeticoes.clear();
      this.ultimoOk = { executavel };
      this.sujo = false;
      return { ...base, ok: true, tentativa: 0, limiteAtingido: false, errosNovos: [], errosQueContinuam: [], errosRepetidos: [], executavel };
    }
    if (cancelado) {
      return { ...base, ok: false, tentativa: this.falhasSeguidas, limiteAtingido: false, errosNovos: [], errosQueContinuam: [], errosRepetidos: [], executavel: null };
    }

    this.falhasSeguidas++;
    const erros = errosDeOrigem(mensagens);
    const anteriores = this.repeticoes;
    this.repeticoes = new Map();
    const errosNovos: ErroDeBuild[] = [];
    const errosQueContinuam: ErroDeBuild[] = [];
    const errosRepetidos: ErroDeBuild[] = [];
    for (const m of erros) {
      const e: ErroDeBuild = { arquivo: m.arquivo, linha: m.linha, coluna: m.coluna, nivel: m.nivel === 'fatal' ? 'fatal' : 'erro', mensagem: m.mensagem };
      const k = chave(e);
      const vezes = (anteriores.get(k) ?? 0) + 1;
      this.repeticoes.set(k, Math.max(vezes, this.repeticoes.get(k) ?? 0));
      if (vezes === 1) errosNovos.push({ ...e, contexto: await contextoDoErro(this.dir, e.arquivo, e.linha) });
      else errosQueContinuam.push(e);
      if (vezes >= REPETICOES_PARA_PERGUNTAR) errosRepetidos.push(e);
    }
    return {
      ...base,
      ok: false,
      tentativa: this.falhasSeguidas,
      limiteAtingido: this.falhasSeguidas >= this.maximo,
      errosNovos,
      errosQueContinuam,
      errosRepetidos,
      executavel: null,
    };
  }
}
