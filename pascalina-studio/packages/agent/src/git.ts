// Commits locais do projeto: um antes de cada build, para que toda tentativa do agente possa ser desfeita.

import { execFile } from 'node:child_process';
import { existsSync } from 'node:fs';
import { realpath, writeFile } from 'node:fs/promises';
import path from 'node:path';

const IGNORAR = 'lib/\nbin/\ndist/\nbackup/\n*.res\n*.lps\n*.compiled\n*.pascalina-tmp\n.pascalina/log/\n';

function git(dir: string, args: string[]): Promise<{ ok: boolean; saida: string }> {
  return new Promise((resolver) => {
    execFile(
      'git',
      // identidade propria: o commit funciona mesmo em maquina sem git configurado
      ['-c', 'user.name=PASCALINA Studio', '-c', 'user.email=agente@pascalina.local', '-c', 'commit.gpgsign=false', ...args],
      { cwd: dir, windowsHide: true },
      (erro, stdout, stderr) => resolver({ ok: !erro, saida: `${stdout}${stderr}`.trim() }),
    );
  });
}

/** O projeto precisa de repositorio proprio: um repositorio de pasta acima nao serve. */
async function garantirRepositorio(dir: string): Promise<boolean> {
  const topo = await git(dir, ['rev-parse', '--show-toplevel']);
  if (topo.ok && path.resolve(topo.saida) === (await realpath(dir))) return true;
  if (!existsSync(path.join(dir, '.gitignore'))) await writeFile(path.join(dir, '.gitignore'), IGNORAR, 'utf8');
  return (await git(dir, ['init', '-q'])).ok;
}

export interface ResultadoCommit {
  /** false quando nao ha git na maquina ou o commit falhou. */
  ok: boolean;
  /** Identificador curto do commit; null se nao havia nada a registrar. */
  commit: string | null;
  motivo?: string;
}

/** Registra tudo o que mudou no projeto. Sem git instalado, devolve ok=false e o agente segue sem commits. */
export async function registrarCommit(dir: string, mensagem: string): Promise<ResultadoCommit> {
  try {
    if (!(await garantirRepositorio(dir))) return { ok: false, commit: null, motivo: 'git não está disponível' };
    await git(dir, ['add', '-A']);
    const pendente = await git(dir, ['status', '--porcelain']);
    if (pendente.ok && pendente.saida === '') return { ok: true, commit: null };
    const feito = await git(dir, ['commit', '-q', '-m', mensagem]);
    if (!feito.ok) return { ok: false, commit: null, motivo: feito.saida };
    return { ok: true, commit: (await git(dir, ['rev-parse', '--short', 'HEAD'])).saida };
  } catch (e) {
    return { ok: false, commit: null, motivo: e instanceof Error ? e.message : String(e) };
  }
}
