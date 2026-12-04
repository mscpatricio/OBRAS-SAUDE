// Ferramentas de leitura e escrita de fontes: listar_projeto, ler_unit, criar_unit, criar_form, editar_trecho.

import { existsSync } from 'node:fs';
import { readFile, stat } from 'node:fs/promises';
import path from 'node:path';
import { extrairClasses } from '@pascalina/pascal-parser';
import { conferirFormulario } from '../formularios';
import { ehIdentificador, gravar, lerConfig, listarArquivos, registrarUnit, resolver } from '../projeto';
import { ErroFerramenta, type Contexto, type Ferramenta } from '../tipos';

const LIMITE_DE_LEITURA = 400 * 1024;

const numerar = (linhas: string[], primeira: number): string => {
  const largura = String(primeira + linhas.length - 1).length;
  return linhas.map((l, i) => `${String(primeira + i).padStart(largura)} | ${l}`).join('\n');
};

/** O modelo escreve com \n; o arquivo novo sai no padrao da plataforma do projeto (\n). */
const normalizar = (texto: string): string => texto.replace(/\r\n/g, '\n').replace(/\s*$/, '\n');

function avisarArquivos(ctx: Contexto, arquivos: string[], acao: 'criado' | 'alterado'): void {
  ctx.builds.marcarAlteracao();
  for (const arquivo of arquivos) ctx.evento({ tipo: 'arquivo', arquivo, acao });
}

export const listarProjeto: Ferramenta = {
  nome: 'listar_projeto',
  descricao:
    'Lista os arquivos do projeto aberto com número de linhas e, para cada unit Pascal, as classes e interfaces declaradas. ' +
    'Use no começo do trabalho e sempre que precisar lembrar o que já existe.',
  esquema: { type: 'object', properties: {}, additionalProperties: false },
  somenteLeitura: true,
  resumir: () => 'Listar o projeto',
  async executar(_entrada, ctx) {
    const config = await lerConfig(ctx.dir);
    const linhas: string[] = [`Projeto ${config.nome} (programa: ${path.basename(ctx.lpi).replace(/\.lpi$/i, '.lpr')})`];
    for (const arquivo of await listarArquivos(ctx.dir)) {
      const caminho = path.join(ctx.dir, arquivo);
      if ((await stat(caminho)).size > LIMITE_DE_LEITURA) {
        linhas.push(`${arquivo} (grande demais para ler)`);
        continue;
      }
      const texto = await readFile(caminho, 'utf8');
      let detalhe = `${texto.split(/\r?\n/).length} linhas`;
      if (/\.(pas|pp)$/i.test(arquivo)) {
        const classes = extrairClasses(texto).map((c) => `${c.nome}${c.pai ? `(${c.pai})` : ''}`);
        if (classes.length > 0) detalhe += `; declara ${classes.join(', ')}`;
      }
      linhas.push(`${arquivo} — ${detalhe}`);
    }
    linhas.push(config.plano ? `Plano: ${config.planoAprovado ? 'aprovado' : 'proposto, ainda não aprovado'}.` : 'Plano: nenhum.');
    return linhas.join('\n');
  },
};

export const lerUnit: Ferramenta = {
  nome: 'ler_unit',
  descricao:
    'Lê um arquivo do projeto (.pas, .lpr, .lfm, .lpi, .inc, .sql, .txt, .md, .json) e devolve o conteúdo com as linhas numeradas. ' +
    'Os números servem só de referência: não fazem parte do arquivo. Para arquivos longos, peça um intervalo com inicio e fim.',
  esquema: {
    type: 'object',
    properties: {
      arquivo: { type: 'string', description: 'Caminho relativo à pasta do projeto, ex.: uCliente.pas' },
      inicio: { type: 'integer', description: 'Primeira linha (a partir de 1). Opcional.' },
      fim: { type: 'integer', description: 'Última linha, inclusive. Opcional.' },
    },
    required: ['arquivo'],
    additionalProperties: false,
  },
  somenteLeitura: true,
  resumir: (e) => `Ler ${String(e.arquivo)}${e.inicio ? ` (linhas ${String(e.inicio)}–${String(e.fim ?? 'fim')})` : ''}`,
  async executar(entrada, ctx) {
    const caminho = await resolver(ctx.dir, entrada.arquivo as string, 'ler');
    if (!existsSync(caminho)) throw new ErroFerramenta(`${String(entrada.arquivo)} não existe. Use listar_projeto para ver os arquivos.`);
    if ((await stat(caminho)).size > LIMITE_DE_LEITURA) throw new ErroFerramenta('Arquivo grande demais para ler de uma vez.');
    const linhas = (await readFile(caminho, 'utf8')).split(/\r?\n/);
    const inicio = Math.max(1, (entrada.inicio as number | undefined) ?? 1);
    const fim = Math.min(linhas.length, (entrada.fim as number | undefined) ?? linhas.length);
    if (inicio > fim) throw new ErroFerramenta(`Intervalo inválido: o arquivo tem ${linhas.length} linhas.`);
    return `${String(entrada.arquivo)} (linhas ${inicio}–${fim} de ${linhas.length})\n${numerar(linhas.slice(inicio - 1, fim), inicio)}`;
  },
};

function conferirCabecalho(nome: string, fonte: string): void {
  if (!ehIdentificador(nome)) throw new ErroFerramenta(`"${nome}" não é um nome de unit válido (letras sem acento, dígitos e _).`);
  const m = /^\s*(?:\{[^}]*\}\s*|\/\/[^\n]*\n\s*)*unit\s+([A-Za-z_]\w*)\s*;/i.exec(fonte);
  if (!m) throw new ErroFerramenta('O conteúdo deve começar com "unit <nome>;".');
  if (m[1]!.toLowerCase() !== nome.toLowerCase()) {
    throw new ErroFerramenta(`O conteúdo declara "unit ${m[1]};", mas o nome pedido é ${nome}. Os dois devem ser iguais.`);
  }
}

export const criarUnit: Ferramenta = {
  nome: 'criar_unit',
  descricao:
    'Cria uma unit Pascal nova (sem formulário) na pasta do projeto e a inclui no programa (.lpr) e no .lpi. ' +
    'Falha se a unit já existir: para mudar uma unit existente use editar_trecho. ' +
    'O conteúdo é o fonte completo, começando por "unit <nome>;" e com {$mode delphi}{$H+}.',
  esquema: {
    type: 'object',
    properties: {
      nome: { type: 'string', description: 'Nome da unit, sem extensão, ex.: uCliente' },
      conteudo: { type: 'string', description: 'Fonte completo da unit' },
    },
    required: ['nome', 'conteudo'],
    additionalProperties: false,
  },
  somenteLeitura: false,
  resumir: (e) => `Criar a unit ${String(e.nome)}.pas`,
  async executar(entrada, ctx) {
    const nome = entrada.nome as string;
    const conteudo = normalizar(entrada.conteudo as string);
    conferirCabecalho(nome, conteudo);
    const arquivo = `${nome}.pas`;
    const caminho = await resolver(ctx.dir, arquivo, 'gravar');
    if (existsSync(caminho)) throw new ErroFerramenta(`${arquivo} já existe. Leia com ler_unit e altere com editar_trecho.`);
    await gravar(caminho, conteudo);
    const outros = await registrarUnit(ctx.dir, ctx.lpi, nome);
    avisarArquivos(ctx, [arquivo], 'criado');
    avisarArquivos(ctx, outros, 'alterado');
    return `${arquivo} criada (${conteudo.split('\n').length - 1} linhas) e incluída no programa.`;
  },
};

export const criarForm: Ferramenta = {
  nome: 'criar_form',
  descricao:
    'Cria um formulário novo: a unit (.pas) e o desenho (.lfm) juntos, incluídos no programa (.lpr) e no .lpi. ' +
    'Antes de gravar, confere se o .lfm pode ser lido, se cada componente do .lfm é campo da classe do formulário, ' +
    'se cada evento ligado no .lfm tem método na classe e se a unit tem {$R *.lfm}. ' +
    'Falha se a unit já existir: para mudar um formulário existente use editar_trecho no .pas e no .lfm.',
  esquema: {
    type: 'object',
    properties: {
      unit: { type: 'string', description: 'Nome da unit, sem extensão, ex.: uFrmClientes' },
      pas: { type: 'string', description: 'Fonte completo da unit do formulário' },
      lfm: { type: 'string', description: 'Texto completo do .lfm, começando por "object FrmX: TFrmX"' },
      criar_ao_iniciar: {
        type: 'boolean',
        description:
          'true (padrão): o programa cria o formulário ao iniciar com Application.CreateForm. ' +
          'Use false para formulários criados sob demanda no código.',
      },
    },
    required: ['unit', 'pas', 'lfm'],
    additionalProperties: false,
  },
  somenteLeitura: false,
  resumir: (e) => `Criar o formulário ${String(e.unit)} (.pas e .lfm)`,
  async executar(entrada, ctx) {
    const unit = entrada.unit as string;
    const pas = normalizar(entrada.pas as string);
    const lfm = normalizar(entrada.lfm as string);
    conferirCabecalho(unit, pas);
    const caminhoPas = await resolver(ctx.dir, `${unit}.pas`, 'gravar');
    const caminhoLfm = await resolver(ctx.dir, `${unit}.lfm`, 'gravar');
    if (existsSync(caminhoPas) || existsSync(caminhoLfm)) {
      throw new ErroFerramenta(`O formulário ${unit} já existe. Leia com ler_unit e altere com editar_trecho.`);
    }
    const problemas = conferirFormulario(`${unit}.lfm`, lfm, `${unit}.pas`, pas);
    if (problemas.length > 0) {
      throw new ErroFerramenta(`Nada foi gravado. Corrija e chame criar_form de novo:\n${problemas.map((p) => `- ${p.mensagem}`).join('\n')}`);
    }
    const cabecalho = /^\s*object\s+([A-Za-z_]\w*)\s*:\s*([A-Za-z_]\w*)/i.exec(lfm);
    const [variavel, classe] = [cabecalho![1]!, cabecalho![2]!];
    const criarAoIniciar = entrada.criar_ao_iniciar !== false;
    if (criarAoIniciar && !new RegExp(`\\b${variavel}\\s*:\\s*${classe}\\s*;`, 'i').test(pas)) {
      throw new ErroFerramenta(
        `Nada foi gravado. Para criar o formulário ao iniciar, a unit precisa declarar na interface: var ${variavel}: ${classe};`,
      );
    }
    await gravar(caminhoPas, pas);
    await gravar(caminhoLfm, lfm);
    const outros = await registrarUnit(ctx.dir, ctx.lpi, unit, { classe, variavel, criarAoIniciar });
    avisarArquivos(ctx, [`${unit}.pas`, `${unit}.lfm`], 'criado');
    avisarArquivos(ctx, outros, 'alterado');
    return `${unit}.pas e ${unit}.lfm criados e incluídos no programa${criarAoIniciar ? ` (criado ao iniciar como ${variavel})` : ''}.`;
  },
};

/** Diferenca curta entre o trecho antigo e o novo, com o numero da linha onde a troca comeca. */
function diferenca(linha: number, antigo: string, novo: string): string {
  const a = antigo.split('\n');
  const n = novo.split('\n');
  // linhas iguais nas pontas ficam como contexto
  let inicio = 0;
  while (inicio < a.length && inicio < n.length && a[inicio] === n[inicio]) inicio++;
  let fim = 0;
  while (fim < a.length - inicio && fim < n.length - inicio && a[a.length - 1 - fim] === n[n.length - 1 - fim]) fim++;
  return [
    `@@ linha ${linha + inicio} @@`,
    ...a.slice(inicio, a.length - fim).map((l) => `- ${l}`),
    ...n.slice(inicio, n.length - fim).map((l) => `+ ${l}`),
  ].join('\n');
}

export const editarTrecho: Ferramenta = {
  nome: 'editar_trecho',
  descricao:
    'Troca um trecho exato de um arquivo do projeto por outro e devolve a diferença. ' +
    '"antigo" deve ser cópia exata do que está no arquivo (espaços e quebras de linha incluídos, sem os números de linha do ler_unit) ' +
    'e aparecer uma única vez; inclua linhas vizinhas se precisar distinguir. Para inserir, repita em "novo" o trecho antigo com o acréscimo. ' +
    'Para apagar, deixe "novo" vazio. Altere o mínimo necessário: não reescreva o arquivo inteiro.',
  esquema: {
    type: 'object',
    properties: {
      arquivo: { type: 'string', description: 'Caminho relativo à pasta do projeto' },
      antigo: { type: 'string', description: 'Trecho exato a substituir' },
      novo: { type: 'string', description: 'Texto que entra no lugar' },
    },
    required: ['arquivo', 'antigo', 'novo'],
    additionalProperties: false,
  },
  somenteLeitura: false,
  resumir: (e) => `Editar ${String(e.arquivo)}`,
  async executar(entrada, ctx) {
    const arquivo = (entrada.arquivo as string).split(path.sep).join('/');
    const caminho = await resolver(ctx.dir, arquivo, 'gravar');
    if (!existsSync(caminho)) throw new ErroFerramenta(`${arquivo} não existe. Para criar use criar_unit ou criar_form.`);
    const original = await readFile(caminho, 'utf8');
    // o arquivo pode estar em CRLF (Windows); o modelo sempre escreve LF
    const crlf = original.includes('\r\n');
    const texto = crlf ? original.replace(/\r\n/g, '\n') : original;
    const antigo = (entrada.antigo as string).replace(/\r\n/g, '\n');
    const novo = (entrada.novo as string).replace(/\r\n/g, '\n');
    if (antigo === '') throw new ErroFerramenta('"antigo" não pode ser vazio.');
    if (antigo === novo) throw new ErroFerramenta('"antigo" e "novo" são iguais: nada a trocar.');
    const onde = texto.indexOf(antigo);
    if (onde === -1) {
      throw new ErroFerramenta(
        `O trecho não foi encontrado em ${arquivo}. Ele precisa ser cópia exata, com os mesmos espaços. Leia o arquivo de novo com ler_unit antes de tentar outra vez.`,
      );
    }
    if (texto.indexOf(antigo, onde + 1) !== -1) {
      const vezes = texto.split(antigo).length - 1;
      throw new ErroFerramenta(`O trecho aparece ${vezes} vezes em ${arquivo}. Inclua linhas vizinhas para que ele seja único.`);
    }
    const resultado = texto.slice(0, onde) + novo + texto.slice(onde + antigo.length);
    if (/\.lfm$/i.test(arquivo)) {
      // um .lfm que nao pode ser lido derruba o programa ao abrir: recusa a edicao
      const unit = arquivo.replace(/\.lfm$/i, '.pas');
      const pas = existsSync(path.join(ctx.dir, unit)) ? await readFile(path.join(ctx.dir, unit), 'utf8') : null;
      const ilegivel = conferirFormulario(arquivo, resultado, unit, pas ?? '').find((p) => p.arquivo === arquivo && /não pôde ser lido/.test(p.mensagem));
      if (ilegivel) throw new ErroFerramenta(`Nada foi gravado: com essa troca ${ilegivel.mensagem}`);
    }
    await gravar(caminho, crlf ? resultado.replace(/\n/g, '\r\n') : resultado);
    avisarArquivos(ctx, [arquivo], 'alterado');
    const linha = texto.slice(0, onde).split('\n').length;
    return `${arquivo} alterado.\n${diferenca(linha, antigo, novo)}`;
  },
};
