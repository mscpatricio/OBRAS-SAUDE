// Ferramentas compilar e executar.

import { existsSync } from 'node:fs';
import { readFile, stat } from 'node:fs/promises';
import path from 'node:path';
import { executar as rodar, procurarNoPath } from '@pascalina/build';
import type { RelatorioDeBuild } from '../build';
import { ErroFerramenta, type Contexto, type Ferramenta } from '../tipos';

/** Maximo de erros novos devolvidos com contexto; o restante vai resumido. */
const ERROS_COM_CONTEXTO = 10;

/** Pergunta a pessoa quando o mesmo erro sobrevive a tres builds seguidos; devolve a orientacao dela. */
export async function perguntarSobreRepetidos(relatorio: RelatorioDeBuild, ctx: Contexto): Promise<string | null> {
  if (relatorio.errosRepetidos.length === 0 || relatorio.limiteAtingido) return null;
  const lista = relatorio.errosRepetidos
    .slice(0, 3)
    .map((e) => `• ${e.arquivo ?? 'projeto'}${e.linha ? `:${e.linha}` : ''} — ${e.mensagem}`)
    .join('\n');
  const resposta = await ctx.perguntar(
    `O mesmo erro continua depois de 3 tentativas de correção:\n${lista}\n\nComo devo seguir? Escreva uma orientação ou escolha uma opção.`,
    ['Tentar outra abordagem', 'Parar aqui'],
  );
  ctx.builds.zerarRepeticoes();
  return resposta;
}

export function relatorioParaModelo(r: RelatorioDeBuild, orientacao: string | null): string {
  if (r.ok) {
    return JSON.stringify({ ok: true, executavel: 'gerado', avisos: r.avisos, commit_antes_do_build: r.commit });
  }
  if (r.cancelado) return JSON.stringify({ ok: false, cancelado: true });
  return JSON.stringify(
    {
      ok: false,
      tentativa: r.tentativa,
      maximo_de_tentativas: r.maximo,
      ...(r.limiteAtingido
        ? { limite_atingido: 'As tentativas acabaram. Pare de editar e explique à pessoa o que falta resolver.' }
        : {}),
      erros_novos: r.errosNovos.slice(0, ERROS_COM_CONTEXTO),
      ...(r.errosNovos.length > ERROS_COM_CONTEXTO ? { outros_erros_novos: r.errosNovos.length - ERROS_COM_CONTEXTO } : {}),
      erros_que_continuam: r.errosQueContinuam,
      ...(orientacao ? { orientacao_da_pessoa: orientacao } : {}),
    },
    null,
    1,
  );
}

export const compilar: Ferramenta = {
  nome: 'compilar',
  descricao:
    'Compila o projeto com o lazbuild (antes, faz um commit git local do estado atual). ' +
    'Devolve JSON: ok, ou os erros como {arquivo, linha, coluna, nivel, mensagem}. Erros novos trazem as linhas ao redor; ' +
    'os que já tinham aparecido no build anterior vêm em erros_que_continuam. Dicas e notas do compilador são omitidas. ' +
    'Além do compilador, confere se cada .lfm combina com a unit dele. Há um limite de tentativas seguidas com falha.',
  esquema: { type: 'object', properties: {}, additionalProperties: false },
  somenteLeitura: false,
  resumir: () => 'Compilar o projeto',
  async executar(_entrada, ctx) {
    if (ctx.builds.tentativasEsgotadas) {
      throw new ErroFerramenta('As tentativas de build acabaram. Pare e explique à pessoa o que falta resolver.');
    }
    const relatorio = await ctx.builds.compilar(ctx.sinal);
    ctx.evento({
      tipo: 'build',
      ok: relatorio.ok,
      erros: relatorio.errosNovos.length + relatorio.errosQueContinuam.length,
      tentativa: relatorio.tentativa,
      maximo: relatorio.maximo,
      duracaoMs: relatorio.duracaoMs,
    });
    return relatorioParaModelo(relatorio, await perguntarSobreRepetidos(relatorio, ctx));
  },
};

export const executar: Ferramenta = {
  nome: 'executar',
  descricao:
    'Roda o executável do último build por alguns segundos (no máximo 30) e devolve código de saída, stdout e stderr. ' +
    'Só roda o executável do projeto, na pasta dele. Programa com janela não termina sozinho: se ainda estiver aberto ao fim ' +
    'do tempo, é encerrado e o resultado diz que a janela ficou aberta — isso é o esperado. ' +
    'Com argumentos ["--autoteste"], devolve também o conteúdo de autoteste.log gravado pelo programa.',
  esquema: {
    type: 'object',
    properties: {
      argumentos: { type: 'array', items: { type: 'string' }, description: 'Argumentos de linha de comando. Opcional.' },
      segundos: { type: 'integer', description: 'Tempo máximo de execução, de 1 a 30. Padrão: 8.' },
    },
    additionalProperties: false,
  },
  somenteLeitura: false,
  resumir: (e) => `Executar o programa${Array.isArray(e.argumentos) && e.argumentos.length > 0 ? ` (${e.argumentos.join(' ')})` : ''}`,
  async executar(entrada, ctx) {
    const exe = ctx.builds.executavelAtual;
    if (!exe) throw new ErroFerramenta('Não há executável atual: o projeto mudou desde o último build. Chame compilar antes.');
    const args = (entrada.argumentos as string[] | undefined) ?? [];
    const segundos = Math.min(30, Math.max(1, (entrada.segundos as number | undefined) ?? 8));
    // em Linux sem tela (servidor, CI) a janela so abre dentro de um servidor grafico virtual
    const semTela = process.platform === 'linux' && !process.env.DISPLAY;
    const xvfb = semTela ? procurarNoPath('xvfb-run') : null;
    const inicio = Date.now();
    const execucao = xvfb
      ? rodar(xvfb, { args: ['-a', exe, ...args], dirTrabalho: path.dirname(exe), limiteMs: segundos * 1000 })
      : rodar(exe, { args, dirTrabalho: path.dirname(exe), limiteMs: segundos * 1000 });
    const parar = (): void => execucao.parar();
    ctx.sinal?.addEventListener('abort', parar, { once: true });
    const r = await execucao.resultado;
    ctx.sinal?.removeEventListener('abort', parar);

    const cortar = (texto: string): string => (texto.length > 4000 ? `${texto.slice(0, 4000)}\n[... saída cortada]` : texto);
    const saida: Record<string, unknown> = r.expirou
      ? { encerrou_sozinho: false, situacao: `Continuava em execução depois de ${segundos} s (janela aberta); foi encerrado pela IDE.` }
      : { encerrou_sozinho: true, codigo_de_saida: r.codigoSaida };
    if (r.stdout.trim()) saida.stdout = cortar(r.stdout);
    if (r.stderr.trim()) saida.stderr = cortar(r.stderr);
    if (semTela && !xvfb) saida.observacao = 'Esta máquina não tem tela nem xvfb-run: a janela não pode abrir aqui.';
    const registro = path.join(path.dirname(exe), 'autoteste.log');
    if (existsSync(registro) && (await stat(registro)).mtimeMs >= inicio - 1000) {
      saida.autoteste_log = cortar(await readFile(registro, 'utf8'));
    }
    return JSON.stringify(saida, null, 1);
  },
};
