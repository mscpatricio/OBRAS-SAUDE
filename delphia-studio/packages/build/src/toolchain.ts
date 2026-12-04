import { execFile } from 'node:child_process';
import { existsSync, readdirSync, statSync } from 'node:fs';
import path from 'node:path';

/** De onde veio a toolchain em uso. */
export type OrigemToolchain = 'configurada' | 'embarcada' | 'sistema';

export interface Toolchain {
  origem: OrigemToolchain;
  /** Caminho do lazbuild. */
  lazbuild: string;
  /** Caminho do fpc, quando foi possivel determinar. */
  fpc: string | null;
  /** Pasta do Lazarus (fontes da LCL); null quando o lazbuild do sistema ja sabe onde ela fica. */
  dirLazarus: string | null;
  /** Argumentos que todo comando do lazbuild precisa receber antes do projeto. */
  argsBase: string[];
  versaoFpc: string | null;
  versaoLazarus: string | null;
}

export interface OpcoesLocalizar {
  /** Pasta do Lazarus apontada pela pessoa (tem prioridade). */
  dirConfigurado?: string | null;
  /** Pasta resources/toolchain da IDE. */
  dirEmbarcado?: string | null;
  /** Pasta de configuracao propria do lazbuild, para nao mexer no Lazarus da pessoa. */
  dirConfigLazarus?: string | null;
  env?: NodeJS.ProcessEnv;
  plataforma?: NodeJS.Platform;
}

function nomeExecutavel(base: string, plataforma: NodeJS.Platform): string {
  return plataforma === 'win32' ? `${base}.exe` : base;
}

function ehArquivo(caminho: string): boolean {
  try {
    return statSync(caminho).isFile();
  } catch {
    return false;
  }
}

/** Procura um executavel nas pastas do PATH. */
export function procurarNoPath(
  nome: string,
  env: NodeJS.ProcessEnv = process.env,
  plataforma: NodeJS.Platform = process.platform,
): string | null {
  const separador = plataforma === 'win32' ? ';' : ':';
  const pastas = (env.PATH ?? env.Path ?? '').split(separador).filter(Boolean);
  const arquivo = nomeExecutavel(nome, plataforma);
  for (const pasta of pastas) {
    const candidato = path.join(pasta, arquivo);
    if (ehArquivo(candidato)) return candidato;
  }
  return null;
}

/**
 * Procura o fpc dentro de uma pasta do Lazarus. O instalador oficial do Windows
 * guarda o compilador em fpc/<versao>/bin/<cpu-os>/fpc.exe.
 */
export function procurarFpcEmLazarus(dirLazarus: string, plataforma: NodeJS.Platform): string | null {
  const arquivo = nomeExecutavel('fpc', plataforma);
  const raiz = path.join(dirLazarus, 'fpc');
  if (!existsSync(raiz)) return null;
  const listar = (pasta: string): string[] => {
    try {
      return readdirSync(pasta).sort().reverse();
    } catch {
      return [];
    }
  };
  for (const versao of listar(raiz)) {
    const bin = path.join(raiz, versao, 'bin');
    const direto = path.join(bin, arquivo);
    if (ehArquivo(direto)) return direto;
    for (const alvo of listar(bin)) {
      const candidato = path.join(bin, alvo, arquivo);
      if (ehArquivo(candidato)) return candidato;
    }
  }
  return null;
}

function capturar(comando: string, args: string[]): Promise<string | null> {
  return new Promise((resolve) => {
    execFile(comando, args, { timeout: 20_000, windowsHide: true }, (erro, stdout) => {
      if (erro) return resolve(null);
      resolve(String(stdout));
    });
  });
}

async function lerVersoes(tc: Toolchain): Promise<void> {
  const [saidaLaz, saidaFpc] = await Promise.all([
    capturar(tc.lazbuild, [...tc.argsBase, '--version']),
    tc.fpc ? capturar(tc.fpc, ['-iV']) : Promise.resolve(null),
  ]);
  // o lazbuild pode imprimir avisos antes; a versao e a ultima linha que parece um numero
  const linhaVersao = (saidaLaz ?? '')
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter((l) => /^\d+(\.\d+)+/.test(l))
    .pop();
  tc.versaoLazarus = linhaVersao ?? null;
  tc.versaoFpc = saidaFpc?.trim() || null;
}

function deDirLazarus(
  dirLazarus: string,
  origem: OrigemToolchain,
  plataforma: NodeJS.Platform,
  env: NodeJS.ProcessEnv,
  dirConfigLazarus: string | null | undefined,
): Toolchain | null {
  const lazbuild = path.join(dirLazarus, nomeExecutavel('lazbuild', plataforma));
  if (!ehArquivo(lazbuild)) return null;
  const fpc = procurarFpcEmLazarus(dirLazarus, plataforma) ?? procurarNoPath('fpc', env, plataforma);
  const argsBase = [`--lazarusdir=${dirLazarus}`];
  if (fpc) argsBase.push(`--compiler=${fpc}`);
  if (dirConfigLazarus) argsBase.push(`--primary-config-path=${dirConfigLazarus}`);
  return { origem, lazbuild, fpc, dirLazarus, argsBase, versaoFpc: null, versaoLazarus: null };
}

/**
 * Localiza a toolchain na ordem: pasta configurada pela pessoa, pasta embarcada
 * na IDE e, por fim, Lazarus instalado no sistema. Devolve null se nao houver nenhuma.
 */
export async function localizarToolchain(opcoes: OpcoesLocalizar = {}): Promise<Toolchain | null> {
  const plataforma = opcoes.plataforma ?? process.platform;
  const env = opcoes.env ?? process.env;
  let tc: Toolchain | null = null;

  if (opcoes.dirConfigurado) {
    tc = deDirLazarus(opcoes.dirConfigurado, 'configurada', plataforma, env, opcoes.dirConfigLazarus);
  }
  if (!tc && opcoes.dirEmbarcado) {
    tc = deDirLazarus(
      path.join(opcoes.dirEmbarcado, 'lazarus'),
      'embarcada',
      plataforma,
      env,
      opcoes.dirConfigLazarus,
    );
  }
  if (!tc) {
    const noPath = procurarNoPath('lazbuild', env, plataforma);
    if (noPath) {
      tc = {
        origem: 'sistema',
        lazbuild: noPath,
        fpc: procurarNoPath('fpc', env, plataforma),
        dirLazarus: null,
        argsBase: [],
        versaoFpc: null,
        versaoLazarus: null,
      };
    }
  }
  if (!tc) {
    // instalacoes comuns fora do PATH
    const comuns =
      plataforma === 'win32'
        ? ['C:\\lazarus']
        : plataforma === 'darwin'
          ? ['/Applications/Lazarus', '/usr/local/share/lazarus']
          : ['/usr/lib/lazarus/default', '/usr/share/lazarus'];
    for (const dir of comuns) {
      tc = deDirLazarus(dir, 'sistema', plataforma, env, null);
      if (tc) break;
    }
  }
  if (!tc) return null;
  await lerVersoes(tc);
  return tc;
}
