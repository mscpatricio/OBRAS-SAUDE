import { spawn } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { apenasErros, interpretarLinha, type MensagemCompilador } from './erros';
import { encerrarArvore, porLinha } from './processo';
import type { Toolchain } from './toolchain';

export interface OpcoesCompilar {
  /** Reconstrucao completa (-B). */
  reconstruir?: boolean;
  /** Modo de build do .lpi; os modelos do PASCALINA trazem "Release". */
  modo?: string;
  /** Chamado a cada linha da saida, para o console de build. */
  aoReceberLinha?: (linha: string) => void;
  /** Permite cancelar o build. */
  sinal?: AbortSignal;
}

export interface ResultadoBuild {
  ok: boolean;
  codigoSaida: number | null;
  cancelado: boolean;
  mensagens: MensagemCompilador[];
  /** Caminho do executavel gerado; null se o build falhou. */
  executavel: string | null;
  saida: string;
  duracaoMs: number;
}

const LIGANDO = /^(?:\(\d+\)\s*)?Linking\s+(.+)$/;

/** Le do .lpi o nome do executavel (Target/Filename), para quando o lazbuild nao religa. */
export function executavelDoLpi(lpi: string, plataforma: NodeJS.Platform = process.platform): string | null {
  let xml: string;
  try {
    xml = readFileSync(lpi, 'utf8');
  } catch {
    return null;
  }
  const m = /<Target>\s*<Filename\s+Value="([^"]+)"/.exec(xml);
  if (!m) return null;
  let alvo = path.resolve(path.dirname(lpi), m[1]!);
  if (plataforma === 'win32' && path.extname(alvo) === '') alvo += '.exe';
  return alvo;
}

/** Compila um projeto Lazarus com o lazbuild e devolve os erros ja estruturados. */
export function compilar(tc: Toolchain, lpi: string, opcoes: OpcoesCompilar = {}): Promise<ResultadoBuild> {
  const dirProjeto = path.dirname(lpi);
  const args = [...tc.argsBase, `--build-mode=${opcoes.modo ?? 'Release'}`];
  if (opcoes.reconstruir) args.push('-B');
  args.push(lpi);

  return new Promise((resolve) => {
    const inicio = Date.now();
    const mensagens: MensagemCompilador[] = [];
    const linhas: string[] = [];
    let ligado: string | null = null;
    let cancelado = false;

    const terminar = (codigoSaida: number | null): void => {
      const semErros = apenasErros(mensagens).length === 0;
      let executavel = ligado ?? executavelDoLpi(lpi);
      if (executavel && !existsSync(executavel)) executavel = null;
      const ok = !cancelado && codigoSaida === 0 && semErros && executavel !== null;
      resolve({
        ok,
        codigoSaida,
        cancelado,
        mensagens,
        executavel: ok ? executavel : null,
        saida: linhas.join('\n'),
        duracaoMs: Date.now() - inicio,
      });
    };

    const aoReceber = (linha: string): void => {
      linhas.push(linha);
      opcoes.aoReceberLinha?.(linha);
      const msg = interpretarLinha(linha, dirProjeto);
      if (msg) mensagens.push(msg);
      const l = LIGANDO.exec(linha.trim());
      if (l) ligado = path.resolve(dirProjeto, l[1]!.trim());
    };

    const filho = spawn(tc.lazbuild, args, {
      cwd: dirProjeto,
      windowsHide: true,
      detached: process.platform !== 'win32',
    });
    const saida = porLinha(aoReceber);
    const erro = porLinha(aoReceber);
    filho.stdout.on('data', (d) => saida.escrever(d));
    filho.stderr.on('data', (d) => erro.escrever(d));

    const aoAbortar = (): void => {
      cancelado = true;
      encerrarArvore(filho);
    };
    if (opcoes.sinal?.aborted) aoAbortar();
    opcoes.sinal?.addEventListener('abort', aoAbortar, { once: true });

    filho.on('error', (e) => {
      aoReceber(`Fatal: não foi possível iniciar o lazbuild (${e.message})`);
      terminar(null);
    });
    filho.on('close', (codigo) => {
      saida.fim();
      erro.fim();
      opcoes.sinal?.removeEventListener('abort', aoAbortar);
      terminar(codigo);
    });
  });
}
