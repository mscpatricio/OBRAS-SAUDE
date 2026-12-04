import path from 'node:path';

export type NivelMensagem = 'fatal' | 'erro' | 'aviso' | 'dica' | 'nota';

export interface MensagemCompilador {
  /** Arquivo relativo a pasta do projeto quando esta dentro dela; null se a mensagem nao aponta arquivo. */
  arquivo: string | null;
  linha: number | null;
  coluna: number | null;
  nivel: NivelMensagem;
  /** Numero da mensagem do FPC, ex.: 5000. */
  codigo: number | null;
  mensagem: string;
}

const NIVEIS: Record<string, NivelMensagem> = {
  Fatal: 'fatal',
  Error: 'erro',
  Warning: 'aviso',
  Hint: 'dica',
  Note: 'nota',
};

// arquivo(linha,coluna) Nivel: (codigo) mensagem
const COM_POSICAO = /^(.+?)\((\d+),(\d+)\)\s+(Fatal|Error|Warning|Hint|Note):\s*(?:\((\d+)\)\s*)?(.*)$/;
// Nivel: (codigo) mensagem   — sem arquivo, ex.: "Fatal: (10026) There were 1 errors compiling module"
const SEM_POSICAO = /^(Fatal|Error|Warning):\s*(?:\((\d+)\)\s*)?(.*)$/;

function relativoAoProjeto(arquivo: string, dirProjeto: string | undefined): string {
  if (!dirProjeto || !path.isAbsolute(arquivo)) return arquivo;
  const rel = path.relative(dirProjeto, arquivo);
  if (rel.startsWith('..') || path.isAbsolute(rel)) return arquivo;
  return rel.split(path.sep).join('/');
}

/** Interpreta uma linha da saida do fpc/lazbuild; devolve null se nao for mensagem do compilador. */
export function interpretarLinha(linha: string, dirProjeto?: string): MensagemCompilador | null {
  const texto = linha.trim();
  const a = COM_POSICAO.exec(texto);
  if (a) {
    return {
      arquivo: relativoAoProjeto(a[1]!, dirProjeto),
      linha: Number(a[2]),
      coluna: Number(a[3]),
      nivel: NIVEIS[a[4]!]!,
      codigo: a[5] ? Number(a[5]) : null,
      mensagem: a[6]!.trim(),
    };
  }
  const b = SEM_POSICAO.exec(texto);
  if (b) {
    return {
      arquivo: null,
      linha: null,
      coluna: null,
      nivel: NIVEIS[b[1]!]!,
      codigo: b[2] ? Number(b[2]) : null,
      mensagem: b[3]!.trim(),
    };
  }
  return null;
}

/** Interpreta a saida inteira de um build. */
export function interpretarSaida(saida: string, dirProjeto?: string): MensagemCompilador[] {
  const mensagens: MensagemCompilador[] = [];
  for (const linha of saida.split(/\r?\n/)) {
    const m = interpretarLinha(linha, dirProjeto);
    if (m) mensagens.push(m);
  }
  return mensagens;
}

/** Erros que impedem o executavel de sair. */
export function apenasErros(mensagens: MensagemCompilador[]): MensagemCompilador[] {
  return mensagens.filter((m) => m.nivel === 'erro' || m.nivel === 'fatal');
}

/**
 * Erros de origem: os que apontam arquivo e linha. O fpc e o lazbuild repetem a falha em
 * linhas-resumo sem posicao ("Compilation aborted", "failed compiling of project"); elas so
 * contam quando nao ha nenhum erro com posicao (ex.: unit nao encontrada, falha do linker).
 */
export function errosDeOrigem(mensagens: MensagemCompilador[]): MensagemCompilador[] {
  const erros = apenasErros(mensagens);
  const comPosicao = erros.filter((m) => m.arquivo !== null && m.linha !== null);
  return comPosicao.length > 0 ? comPosicao : erros;
}
