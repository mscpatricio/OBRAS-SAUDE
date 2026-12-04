// Modelo em memoria de um .lfm. O arquivo de texto e a fonte da verdade: este modelo existe
// apenas entre ler e regravar, e guarda o texto original de cada valor para nao perder nada.

export type ValorLfm =
  | { t: 'texto'; v: string }
  | { t: 'inteiro'; v: number }
  /** Numero real, guardado como foi escrito. */
  | { t: 'real'; v: string }
  | { t: 'logico'; v: boolean }
  /** Enumerado (alClient), nil ou referencia a outro componente (DataSource1). */
  | { t: 'ident'; v: string }
  | { t: 'conjunto'; itens: string[] }
  /** Dados binarios (imagens, icones) em hexadecimal. */
  | { t: 'binario'; hex: string }
  /** Lista entre parenteses, como Lines.Strings. */
  | { t: 'lista'; itens: ValorLfm[] }
  /** Colecao entre < >, como as colunas de um TDBGrid. */
  | { t: 'colecao'; itens: ItemColecao[] };

export interface ItemColecao {
  propriedades: PropriedadeLfm[];
}

export interface PropriedadeLfm {
  nome: string;
  valor: ValorLfm;
  /**
   * Texto original do valor (linhas de continuacao relativas a indentacao da propriedade).
   * Enquanto existir, o gerador o reescreve tal como veio; alterar o valor apaga este campo.
   */
  bruto?: string;
}

export type EspecieObjeto = 'object' | 'inherited' | 'inline';

export interface ObjetoLfm {
  especie: EspecieObjeto;
  /** Vazio quando o objeto nao tem nome (object TClasse). */
  nome: string;
  classe: string;
  /** Posicao entre colchetes de objetos herdados: inherited Nome: TClasse [2]. */
  indice: number | null;
  propriedades: PropriedadeLfm[];
  filhos: ObjetoLfm[];
}

export interface DocumentoLfm {
  raiz: ObjetoLfm;
  fimDeLinha: '\n' | '\r\n';
}

export class ErroLfm extends Error {
  constructor(
    mensagem: string,
    public readonly linha: number,
    public readonly coluna: number,
  ) {
    super(`${mensagem} (linha ${linha}, coluna ${coluna})`);
    this.name = 'ErroLfm';
  }
}
