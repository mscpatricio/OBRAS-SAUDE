import { ErroLfm, type DocumentoLfm, type EspecieObjeto, type ItemColecao, type ObjetoLfm, type PropriedadeLfm, type ValorLfm } from './tipos';

const IDENT = /[A-Za-z_][A-Za-z0-9_.]*/y;
const NUMERO = /[-+]?(?:\$[0-9A-Fa-f]+|\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)/y;
const ESPECIES = new Set(['object', 'inherited', 'inline']);

/** Converte os codigos #nnn e os trechos entre aspas em texto; bytes acima de 127 em sequencia sao UTF-8. */
function montarTexto(partes: Array<string | number>): string {
  let saida = '';
  let bytes: number[] = [];
  const despejar = (): void => {
    if (bytes.length === 0) return;
    try {
      saida += new TextDecoder('utf-8', { fatal: true }).decode(new Uint8Array(bytes));
    } catch {
      saida += String.fromCharCode(...bytes);
    }
    bytes = [];
  };
  for (const parte of partes) {
    if (typeof parte === 'number' && parte >= 128 && parte <= 255) {
      bytes.push(parte);
      continue;
    }
    despejar();
    saida += typeof parte === 'number' ? String.fromCodePoint(parte) : parte;
  }
  despejar();
  return saida;
}

class Leitor {
  pos = 0;
  constructor(readonly src: string) {}

  erro(mensagem: string, pos = this.pos): ErroLfm {
    const antes = this.src.slice(0, pos);
    const linha = antes.split('\n').length;
    const coluna = pos - antes.lastIndexOf('\n');
    return new ErroLfm(mensagem, linha, coluna);
  }

  espacos(): void {
    while (this.pos < this.src.length && /\s/.test(this.src[this.pos]!)) this.pos++;
  }

  fim(): boolean {
    this.espacos();
    return this.pos >= this.src.length;
  }

  /** Olha o proximo identificador sem consumir. */
  espiarIdent(): string | null {
    this.espacos();
    IDENT.lastIndex = this.pos;
    return IDENT.exec(this.src)?.[0] ?? null;
  }

  ident(oQue: string): string {
    const id = this.espiarIdent();
    if (id === null) throw this.erro(`Esperava ${oQue}`);
    this.pos += id.length;
    return id;
  }

  /** Consome o simbolo se for o proximo. */
  aceitar(simbolo: string): boolean {
    this.espacos();
    if (this.src.startsWith(simbolo, this.pos)) {
      this.pos += simbolo.length;
      return true;
    }
    return false;
  }

  exigir(simbolo: string): void {
    if (!this.aceitar(simbolo)) throw this.erro(`Esperava "${simbolo}"`);
  }

  // ---------- valores ----------

  private texto(): ValorLfm {
    const partes: Array<string | number> = [];
    for (;;) {
      // um literal: trechos '...' e #nn colados
      let leu = false;
      for (;;) {
        const c = this.src[this.pos];
        if (c === "'") {
          let fim = this.pos + 1;
          let trecho = '';
          for (;;) {
            const proxima = this.src.indexOf("'", fim);
            if (proxima === -1 || this.src.slice(fim, proxima).includes('\n')) throw this.erro('Texto sem aspa final');
            trecho += this.src.slice(fim, proxima);
            if (this.src[proxima + 1] === "'") {
              trecho += "'";
              fim = proxima + 2;
              continue;
            }
            fim = proxima + 1;
            break;
          }
          partes.push(trecho);
          this.pos = fim;
          leu = true;
        } else if (c === '#') {
          const m = /#(\$[0-9A-Fa-f]+|\d+)/y;
          m.lastIndex = this.pos;
          const r = m.exec(this.src);
          if (!r) throw this.erro('Código de caractere inválido');
          partes.push(r[1]!.startsWith('$') ? parseInt(r[1]!.slice(1), 16) : Number(r[1]));
          this.pos += r[0].length;
          leu = true;
        } else break;
      }
      if (!leu) throw this.erro('Esperava um texto');
      // continuacao: 'abc' +\n 'def'
      const volta = this.pos;
      if (!this.aceitar('+')) {
        this.pos = volta;
        break;
      }
      this.espacos();
    }
    return { t: 'texto', v: montarTexto(partes) };
  }

  valor(): ValorLfm {
    this.espacos();
    const c = this.src[this.pos];
    if (c === undefined) throw this.erro('Esperava um valor');
    if (c === "'" || c === '#') return this.texto();

    if (c === '[') {
      this.pos++;
      const itens: string[] = [];
      while (!this.aceitar(']')) {
        this.espacos();
        NUMERO.lastIndex = this.pos;
        const num = NUMERO.exec(this.src)?.[0];
        if (num) {
          itens.push(num);
          this.pos += num.length;
        } else itens.push(this.ident('um item do conjunto'));
        this.aceitar(',');
        if (this.pos >= this.src.length) throw this.erro('Conjunto sem "]"');
      }
      return { t: 'conjunto', itens };
    }

    if (c === '(') {
      this.pos++;
      const itens: ValorLfm[] = [];
      while (!this.aceitar(')')) {
        if (this.pos >= this.src.length) throw this.erro('Lista sem ")"');
        itens.push(this.valor());
      }
      return { t: 'lista', itens };
    }

    if (c === '{') {
      const fim = this.src.indexOf('}', this.pos);
      if (fim === -1) throw this.erro('Dados binários sem "}"');
      const hex = this.src.slice(this.pos + 1, fim).replace(/\s+/g, '');
      if (!/^[0-9A-Fa-f]*$/.test(hex)) throw this.erro('Dados binários inválidos');
      this.pos = fim + 1;
      return { t: 'binario', hex };
    }

    if (c === '<') {
      this.pos++;
      const itens: ItemColecao[] = [];
      while (!this.aceitar('>')) {
        const palavra = this.ident('"item"');
        if (palavra.toLowerCase() !== 'item') throw this.erro('Esperava "item"', this.pos - palavra.length);
        // alguns arquivos trazem a ordem do item entre colchetes
        if (this.aceitar('[')) {
          this.valor();
          this.exigir(']');
        }
        itens.push({ propriedades: this.propriedades() });
        this.ident('"end"');
      }
      return { t: 'colecao', itens };
    }

    NUMERO.lastIndex = this.pos;
    const num = NUMERO.exec(this.src)?.[0];
    if (num) {
      this.pos += num.length;
      if (/^[-+]?\$/.test(num)) return { t: 'inteiro', v: parseInt(num.replace('$', ''), 16) };
      if (/[.eE]/.test(num)) return { t: 'real', v: num };
      return { t: 'inteiro', v: Number(num) };
    }

    const antes = this.pos;
    const id = this.ident('um valor');
    if (id.toLowerCase() === 'end' || ESPECIES.has(id.toLowerCase())) throw this.erro('Esperava um valor', antes);
    if (/^true$/i.test(id)) return { t: 'logico', v: true };
    if (/^false$/i.test(id)) return { t: 'logico', v: false };
    return { t: 'ident', v: id };
  }

  /** Le propriedades ate encontrar end ou o inicio de um objeto filho (sem consumi-los). */
  propriedades(): PropriedadeLfm[] {
    const props: PropriedadeLfm[] = [];
    for (;;) {
      const proximo = this.espiarIdent();
      if (proximo === null) throw this.erro('Esperava uma propriedade ou "end"');
      const minusculo = proximo.toLowerCase();
      if (minusculo === 'end' || ESPECIES.has(minusculo)) return props;

      const inicioNome = this.pos;
      const inicioLinha = this.src.lastIndexOf('\n', inicioNome) + 1;
      const recuo = inicioNome - inicioLinha;
      const nome = this.ident('o nome da propriedade');
      this.exigir('=');
      this.espacos();
      const inicioValor = this.pos;
      const valor = this.valor();
      // guarda o texto original; as linhas de continuacao ficam relativas ao recuo da propriedade
      const bruto = this.src
        .slice(inicioValor, this.pos)
        .split(/\r?\n/)
        .map((linha, i) => {
          if (i === 0) return linha;
          let corte = 0;
          while (corte < recuo && linha[corte] === ' ') corte++;
          return linha.slice(corte);
        })
        .join('\n');
      props.push({ nome, valor, bruto });
    }
  }

  objeto(): ObjetoLfm {
    const inicio = this.pos;
    const especie = this.ident('"object"').toLowerCase();
    if (!ESPECIES.has(especie)) throw this.erro('Esperava "object", "inherited" ou "inline"', inicio);
    let nome = '';
    let classe = this.ident('o nome do componente');
    if (this.aceitar(':')) {
      nome = classe;
      classe = this.ident('a classe do componente');
    }
    let indice: number | null = null;
    if (this.aceitar('[')) {
      const v = this.valor();
      if (v.t !== 'inteiro') throw this.erro('Esperava um número entre colchetes');
      indice = v.v;
      this.exigir(']');
    }
    const propriedades = this.propriedades();
    const filhos: ObjetoLfm[] = [];
    for (;;) {
      const proximo = this.espiarIdent()?.toLowerCase();
      if (proximo === 'end') {
        this.ident('"end"');
        break;
      }
      if (proximo === undefined || !ESPECIES.has(proximo)) throw this.erro('Esperava um componente filho ou "end"');
      filhos.push(this.objeto());
    }
    return { especie: especie as EspecieObjeto, nome, classe, indice, propriedades, filhos };
  }
}

/** Le o texto de um .lfm. Lanca ErroLfm, com linha e coluna, quando o texto nao e um formulario valido. */
export function lerLfm(texto: string): DocumentoLfm {
  const leitor = new Leitor(texto.replace(/^﻿/, ''));
  leitor.espacos();
  const raiz = leitor.objeto();
  if (!leitor.fim()) throw leitor.erro('Texto inesperado depois do "end" do formulário');
  return { raiz, fimDeLinha: texto.includes('\r\n') ? '\r\n' : '\n' };
}
