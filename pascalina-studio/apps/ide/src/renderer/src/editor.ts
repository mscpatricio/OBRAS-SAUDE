// Monaco: configuracao, modelos (um por arquivo aberto) e marcadores de erro do compilador.
// Fica fora do React porque o Monaco guarda estado proprio (modelos, marcadores, historico de desfazer).

import * as monaco from 'monaco-editor/editor/editor.api';
import 'monaco-editor/features/register.all';
import 'monaco-editor/languages/definitions/pascal/register';
import 'monaco-editor/languages/definitions/xml/register';
import EditorWorker from 'monaco-editor/editor/editor.worker?worker';
import type { MensagemCompilador } from '../../comum/api';

export { monaco };

self.MonacoEnvironment = { getWorker: () => new EditorWorker() };

const DONO_MARCADORES = 'fpc';

// ---------- linguagens e tema ----------

// .lfm: texto de formulario da LCL (object ... end, propriedades e valores)
monaco.languages.register({ id: 'lfm', extensions: ['.lfm', '.dfm'], aliases: ['Formulário LCL'] });
monaco.languages.setMonarchTokensProvider('lfm', {
  ignoreCase: true,
  tokenizer: {
    root: [
      [/\b(object|inherited|inline|end|item)\b/, 'keyword'],
      [/\b(True|False|nil)\b/, 'constant'],
      [/'(?:[^']|'')*'/, 'string'],
      [/#\d+/, 'string.escape'],
      [/\$[0-9A-Fa-f]+/, 'number.hex'],
      [/-?\d+(\.\d+)?/, 'number'],
      [/[A-Za-z_][\w.]*(?=\s*=)/, 'attribute.name'],
      [/[A-Za-z_]\w*(?=\s*:)/, 'variable'],
      [/[A-Za-z_]\w*/, 'type'],
      [/[=:<>[\](),]/, 'delimiter'],
    ],
  },
});
monaco.languages.setLanguageConfiguration('lfm', {
  brackets: [
    ['(', ')'],
    ['[', ']'],
    ['<', '>'],
  ],
});

monaco.editor.defineTheme('pascalina', {
  base: 'vs-dark',
  inherit: true,
  rules: [],
  colors: {
    'editor.background': '#14161b',
    'editor.lineHighlightBackground': '#1b1e25',
    'editorLineNumber.foreground': '#5b6377',
    'editorLineNumber.activeForeground': '#9aa3b5',
    'editorGutter.background': '#14161b',
  },
});

const LINGUAGENS: Record<string, string> = {
  pas: 'pascal',
  pp: 'pascal',
  lpr: 'pascal',
  inc: 'pascal',
  lfm: 'lfm',
  lpi: 'xml',
  lps: 'xml',
  sql: 'sql',
  md: 'markdown',
};

export function linguagemDe(nome: string): string {
  return LINGUAGENS[nome.split('.').pop()?.toLowerCase() ?? ''] ?? 'plaintext';
}

// ---------- modelos ----------

/** Versao do conteudo que esta no disco, por arquivo; diferente da atual = alteracoes nao salvas. */
const versaoSalva = new Map<string, number>();
let mensagensDoBuild: MensagemCompilador[] = [];

const uriDe = (nome: string): monaco.Uri => monaco.Uri.from({ scheme: 'pascalina', path: `/${nome}` });

export function modeloDe(nome: string): monaco.editor.ITextModel | null {
  return monaco.editor.getModel(uriDe(nome));
}

export function criarModelo(nome: string, conteudo: string): monaco.editor.ITextModel {
  const modelo = monaco.editor.createModel(conteudo, linguagemDe(nome), uriDe(nome));
  versaoSalva.set(nome, modelo.getAlternativeVersionId());
  marcar(nome, modelo);
  return modelo;
}

export function estaSujo(nome: string): boolean {
  const modelo = modeloDe(nome);
  return modelo !== null && modelo.getAlternativeVersionId() !== versaoSalva.get(nome);
}

/** Registra a versao que foi para o disco (a que existia quando a gravacao comecou). */
export function marcarSalvo(nome: string, versao: number): void {
  if (versaoSalva.has(nome)) versaoSalva.set(nome, versao);
}

export function arquivosSujos(): string[] {
  return [...versaoSalva.keys()].filter(estaSujo);
}

export function fecharModelo(nome: string): void {
  modeloDe(nome)?.dispose();
  versaoSalva.delete(nome);
}

export function fecharTodos(): void {
  for (const nome of [...versaoSalva.keys()]) fecharModelo(nome);
  mensagensDoBuild = [];
}

// ---------- marcadores ----------

const SEVERIDADE: Record<MensagemCompilador['nivel'], monaco.MarkerSeverity> = {
  fatal: monaco.MarkerSeverity.Error,
  erro: monaco.MarkerSeverity.Error,
  aviso: monaco.MarkerSeverity.Warning,
  nota: monaco.MarkerSeverity.Info,
  dica: monaco.MarkerSeverity.Hint,
};

function marcar(nome: string, modelo: monaco.editor.ITextModel): void {
  const marcadores: monaco.editor.IMarkerData[] = [];
  for (const m of mensagensDoBuild) {
    if (m.arquivo !== nome || m.linha === null || m.linha > modelo.getLineCount()) continue;
    const coluna = Math.min(m.coluna ?? 1, modelo.getLineMaxColumn(m.linha));
    // o FPC aponta o inicio (ou o fim) do simbolo: sublinha a palavra inteira; sem palavra, o resto da linha
    const palavra =
      modelo.getWordAtPosition({ lineNumber: m.linha, column: coluna }) ??
      modelo.getWordAtPosition({ lineNumber: m.linha, column: Math.max(1, coluna - 1) });
    marcadores.push({
      severity: SEVERIDADE[m.nivel],
      message: m.mensagem,
      code: m.codigo !== null ? String(m.codigo) : undefined,
      source: 'FPC',
      startLineNumber: m.linha,
      endLineNumber: m.linha,
      startColumn: palavra?.startColumn ?? coluna,
      endColumn: palavra?.endColumn ?? modelo.getLineMaxColumn(m.linha),
    });
  }
  monaco.editor.setModelMarkers(modelo, DONO_MARCADORES, marcadores);
}

/** Troca os marcadores de todos os arquivos abertos pelas mensagens do ultimo build. */
export function aplicarMensagens(mensagens: MensagemCompilador[]): void {
  mensagensDoBuild = mensagens;
  for (const nome of versaoSalva.keys()) {
    const modelo = modeloDe(nome);
    if (modelo) marcar(nome, modelo);
  }
}

// ---------- acesso ao texto para o designer ----------

export function textoDe(nome: string): string | null {
  return modeloDe(nome)?.getValue() ?? null;
}

/** Troca o texto do arquivo como uma edicao comum: entra no desfazer e marca o arquivo como alterado. */
export function substituirTexto(nome: string, texto: string): void {
  const modelo = modeloDe(nome);
  if (!modelo || modelo.getValue() === texto) return;
  modelo.pushStackElement();
  modelo.pushEditOperations([], [{ range: modelo.getFullModelRange(), text: texto }], () => null);
  modelo.pushStackElement();
}

/** O arquivo mudou no disco (o agente editou): o editor passa a mostrar o conteudo novo, ja como salvo. */
export function recarregar(nome: string, conteudo: string): void {
  const modelo = modeloDe(nome);
  if (!modelo) return;
  substituirTexto(nome, conteudo);
  versaoSalva.set(nome, modelo.getAlternativeVersionId());
}

// undo/redo existem no modelo de texto do Monaco, mas nao estao na tipagem publica
type ModeloComHistorico = monaco.editor.ITextModel & { undo(): void | Promise<void>; redo(): void | Promise<void> };

export function desfazer(nome: string): void {
  void (modeloDe(nome) as ModeloComHistorico | null)?.undo();
}

export function refazer(nome: string): void {
  void (modeloDe(nome) as ModeloComHistorico | null)?.redo();
}

/** Avisa a cada mudanca de conteudo do arquivo; devolve a funcao que cancela o aviso. */
export function aoMudar(nome: string, ouvinte: () => void): () => void {
  const assinatura = modeloDe(nome)?.onDidChangeContent(ouvinte);
  return () => assinatura?.dispose();
}
