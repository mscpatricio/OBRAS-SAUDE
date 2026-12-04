import type { DocumentoLfm, ObjetoLfm, PropriedadeLfm, ValorLfm } from './tipos';

const LARGURA_TEXTO = 64;
const LARGURA_BINARIO = 64;

/** Escreve um texto como o Lazarus: trechos entre aspas, caracteres de controle como #nn. */
function literal(texto: string): string {
  if (texto === '') return "''";
  let saida = '';
  let aberto = false;
  for (const ch of texto) {
    const codigo = ch.codePointAt(0)!;
    if (codigo < 32 || codigo === 127) {
      if (aberto) saida += "'";
      aberto = false;
      saida += `#${codigo}`;
    } else {
      if (!aberto) saida += "'";
      aberto = true;
      saida += ch === "'" ? "''" : ch;
    }
  }
  return aberto ? saida + "'" : saida;
}

function textoCanonico(texto: string, recuo: string): string {
  const caracteres = [...texto];
  if (caracteres.length <= LARGURA_TEXTO) return literal(texto);
  // textos longos sao quebrados em varios literais ligados por +
  const partes: string[] = [];
  for (let i = 0; i < caracteres.length; i += LARGURA_TEXTO) {
    partes.push(literal(caracteres.slice(i, i + LARGURA_TEXTO).join('')));
  }
  return partes.join(` +\n${recuo}  `);
}

/** Texto de um valor na forma que o Lazarus grava; recuo e a indentacao da propriedade. */
export function valorCanonico(valor: ValorLfm, recuo: string): string {
  switch (valor.t) {
    case 'texto':
      return textoCanonico(valor.v, recuo);
    case 'inteiro':
      return String(valor.v);
    case 'real':
      return valor.v;
    case 'logico':
      return valor.v ? 'True' : 'False';
    case 'ident':
      return valor.v;
    case 'conjunto':
      return `[${valor.itens.join(', ')}]`;
    case 'binario': {
      const linhas: string[] = [];
      for (let i = 0; i < valor.hex.length; i += LARGURA_BINARIO) linhas.push(`${recuo}  ${valor.hex.slice(i, i + LARGURA_BINARIO)}`);
      return `{\n${linhas.join('\n')}\n${recuo}}`;
    }
    case 'lista':
      if (valor.itens.length === 0) return '()';
      return `(\n${valor.itens.map((item) => `${recuo}  ${valorCanonico(item, recuo + '  ')}`).join('\n')}\n${recuo})`;
    case 'colecao': {
      if (valor.itens.length === 0) return '<>';
      const itens = valor.itens.map((item) => {
        const props = item.propriedades.map((p) => linhaPropriedade(p, recuo + '    ')).join('\n');
        return `${recuo}  item\n${props === '' ? '' : props + '\n'}${recuo}  end`;
      });
      return `<\n${itens.join('\n')}>`;
    }
  }
}

function linhaPropriedade(prop: PropriedadeLfm, recuo: string): string {
  const valor =
    prop.bruto !== undefined
      ? prop.bruto
          .split('\n')
          .map((linha, i) => (i === 0 ? linha : recuo + linha))
          .join('\n')
      : valorCanonico(prop.valor, recuo);
  return `${recuo}${prop.nome} = ${valor}`;
}

function linhasObjeto(obj: ObjetoLfm, recuo: string, saida: string[]): void {
  const nome = obj.nome === '' ? '' : `${obj.nome}: `;
  const indice = obj.indice === null ? '' : `[${obj.indice}]`;
  saida.push(`${recuo}${obj.especie} ${nome}${obj.classe}${indice}`);
  for (const prop of obj.propriedades) saida.push(linhaPropriedade(prop, recuo + '  '));
  for (const filho of obj.filhos) linhasObjeto(filho, recuo + '  ', saida);
  saida.push(`${recuo}end`);
}

/** Gera o texto do .lfm. O que nao foi alterado desde a leitura sai exatamente como entrou. */
export function gerarLfm(doc: DocumentoLfm): string {
  const linhas: string[] = [];
  linhasObjeto(doc.raiz, '', linhas);
  return linhas.join('\n').replace(/\n/g, doc.fimDeLinha) + doc.fimDeLinha;
}
