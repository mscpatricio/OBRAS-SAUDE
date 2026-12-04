import { spawn, type ChildProcess } from 'node:child_process';

/** Encerra o processo e os filhos dele (o lazbuild chama o fpc; o xvfb-run chama o programa). */
export function encerrarArvore(filho: ChildProcess): void {
  if (filho.pid === undefined || filho.exitCode !== null) return;
  if (process.platform === 'win32') {
    spawn('taskkill', ['/pid', String(filho.pid), '/T', '/F'], { windowsHide: true });
    return;
  }
  try {
    // o processo foi criado como lider de grupo (detached), entao o sinal vai para o grupo todo
    process.kill(-filho.pid, 'SIGTERM');
  } catch {
    filho.kill('SIGTERM');
  }
}

/** Entrega a saida de um stream linha a linha, sem quebrar linhas no meio. */
export function porLinha(aoReceber: (linha: string) => void): { escrever(dado: Buffer | string): void; fim(): void } {
  let resto = '';
  return {
    escrever(dado) {
      resto += dado.toString();
      const partes = resto.split(/\r?\n/);
      resto = partes.pop() ?? '';
      for (const linha of partes) aoReceber(linha);
    },
    fim() {
      if (resto !== '') aoReceber(resto);
      resto = '';
    },
  };
}
