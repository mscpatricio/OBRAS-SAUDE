import { spawn, type ChildProcess } from 'node:child_process';
import path from 'node:path';
import { encerrarArvore, porLinha } from './processo';

export interface OpcoesExecutar {
  args?: string[];
  /** Pasta de trabalho; por padrao, a pasta do executavel. */
  dirTrabalho?: string;
  /** Limite de tempo; o modo agente usa 30 s. Sem limite quando a pessoa clica em Executar. */
  limiteMs?: number;
  env?: NodeJS.ProcessEnv;
  aoReceberSaida?: (linha: string, canal: 'stdout' | 'stderr') => void;
}

export interface ResultadoExecucao {
  codigoSaida: number | null;
  /** true quando o programa foi encerrado pelo limite de tempo ou por parar(). */
  interrompido: boolean;
  /** true quando o encerramento veio do limite de tempo. */
  expirou: boolean;
  stdout: string;
  stderr: string;
  duracaoMs: number;
}

export interface Execucao {
  processo: ChildProcess;
  resultado: Promise<ResultadoExecucao>;
  parar(): void;
}

/** Roda o executavel gerado, capturando a saida. */
export function executar(executavel: string, opcoes: OpcoesExecutar = {}): Execucao {
  const inicio = Date.now();
  let interrompido = false;
  let expirou = false;
  const stdout: string[] = [];
  const stderr: string[] = [];

  const processo = spawn(executavel, opcoes.args ?? [], {
    cwd: opcoes.dirTrabalho ?? path.dirname(executavel),
    env: opcoes.env ?? process.env,
    windowsHide: false,
    detached: process.platform !== 'win32',
  });

  const saida = porLinha((l) => {
    stdout.push(l);
    opcoes.aoReceberSaida?.(l, 'stdout');
  });
  const erro = porLinha((l) => {
    stderr.push(l);
    opcoes.aoReceberSaida?.(l, 'stderr');
  });
  processo.stdout?.on('data', (d) => saida.escrever(d));
  processo.stderr?.on('data', (d) => erro.escrever(d));

  const parar = (): void => {
    interrompido = true;
    encerrarArvore(processo);
  };

  const relogio =
    opcoes.limiteMs !== undefined
      ? setTimeout(() => {
          expirou = true;
          parar();
        }, opcoes.limiteMs)
      : null;

  const resultado = new Promise<ResultadoExecucao>((resolve) => {
    const terminar = (codigoSaida: number | null): void => {
      if (relogio) clearTimeout(relogio);
      saida.fim();
      erro.fim();
      resolve({
        codigoSaida,
        interrompido,
        expirou,
        stdout: stdout.join('\n'),
        stderr: stderr.join('\n'),
        duracaoMs: Date.now() - inicio,
      });
    };
    processo.on('error', (e) => {
      stderr.push(`não foi possível iniciar o programa (${e.message})`);
      terminar(null);
    });
    processo.on('close', (codigo) => terminar(codigo));
  });

  return { processo, resultado, parar };
}
