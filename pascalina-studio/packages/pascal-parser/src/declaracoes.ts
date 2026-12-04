// Localiza declaracoes por leitura linha a linha, sem montar arvore sintatica.
// E o bastante para "ir para declaracao"; nao depende do Node e roda tambem no renderer.

export type TipoDeclaracao = 'unit' | 'tipo' | 'rotina' | 'implementacao' | 'propriedade' | 'variavel';

export interface Declaracao {
  tipo: TipoDeclaracao;
  /** Linha e coluna a partir de 1, apontando para o identificador. */
  linha: number;
  coluna: number;
  /** Texto da linha, sem espacos nas pontas. */
  trecho: string;
}

function escapar(texto: string): string {
  return texto.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

/** Tira comentarios de linha e de bloco na mesma linha, e o conteudo de strings, preservando as colunas. */
export function limpar(linha: string): string {
  return linha
    .replace(/'(?:[^']|'')*'/g, (s) => "'" + ' '.repeat(s.length - 2) + "'")
    .replace(/\{[^$}][^}]*\}|\(\*.*?\*\)/g, (s) => ' '.repeat(s.length))
    .replace(/\/\/.*$/, (s) => ' '.repeat(s.length));
}

/**
 * Encontra as declaracoes de um identificador em um fonte Pascal (sem diferenciar maiusculas).
 * A ordem do resultado e a ordem de preferencia: tipo, corpo da rotina, cabecalho, propriedade, variavel.
 */
export function encontrarDeclaracoes(fonte: string, identificador: string): Declaracao[] {
  if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(identificador)) return [];
  const n = escapar(identificador);
  const padroes: Array<[TipoDeclaracao, RegExp]> = [
    ['unit', new RegExp(`^(\\s*(?:unit|program|library)\\s+)(${n})\\s*;`, 'i')],
    // TCliente = class(...) | IRepositorio = interface | TLista<T> = class
    ['tipo', new RegExp(`^(\\s*)(${n})\\s*(?:<[^>]*>\\s*)?=\\s*(?!\\s*$)`, 'i')],
    // procedure TFrmX.btnClick(...) — corpo na secao implementation
    [
      'implementacao',
      new RegExp(`^(\\s*(?:class\\s+)?(?:procedure|function|constructor|destructor|operator)\\s+(?:\\w+(?:<[^>]*>)?\\.)+)(${n})\\b`, 'i'),
    ],
    ['rotina', new RegExp(`^(\\s*(?:class\\s+)?(?:procedure|function|constructor|destructor)\\s+)(${n})\\b(?!\\s*(?:<[^>]*>)?\\.)`, 'i')],
    ['propriedade', new RegExp(`^(\\s*(?:class\\s+)?property\\s+)(${n})\\b`, 'i')],
    // FNome: string;  |  edtNome, edtFone: TEdit;  |  (const ANome: string)
    ['variavel', new RegExp(`^((?:.*[\\s(;,])?)(${n})\\s*(?:,\\s*\\w+\\s*)*:\\s*(?!=)`, 'i')],
  ];
  const ordem: TipoDeclaracao[] = ['unit', 'tipo', 'implementacao', 'rotina', 'propriedade', 'variavel'];

  const achados: Declaracao[] = [];
  const linhas = fonte.split(/\r?\n/);
  linhas.forEach((original, i) => {
    const linha = limpar(original);
    for (const [tipo, padrao] of padroes) {
      const m = padrao.exec(linha);
      if (!m) continue;
      achados.push({ tipo, linha: i + 1, coluna: m[1]!.length + 1, trecho: original.trim() });
      break;
    }
  });
  return achados.sort((a, b) => ordem.indexOf(a.tipo) - ordem.indexOf(b.tipo) || a.linha - b.linha);
}
