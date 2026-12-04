// Extrai classes e interfaces de um fonte Pascal: nome, ancestral, interfaces e membros.
// Leitura linha a linha, como o restante do pacote; serve ao diagrama de classes.

import { limpar } from './declaracoes';

export type Visibilidade = 'private' | 'protected' | 'public' | 'published';

export interface MembroClasse {
  especie: 'campo' | 'metodo' | 'propriedade';
  nome: string;
  /** Tipo do campo ou da propriedade, ou do retorno da funcao; vazio para procedure. */
  tipo: string;
  visibilidade: Visibilidade;
}

export interface ClassePascal {
  especie: 'classe' | 'interface';
  nome: string;
  /** Ancestral declarado; vazio quando a classe nao declara (herda de TObject). */
  pai: string;
  interfaces: string[];
  membros: MembroClasse[];
  /** Linha do cabecalho, a partir de 1. */
  linha: number;
}

const CABECALHO = /^\s*([A-Za-z_]\w*)\s*(?:<[^>]*>)?\s*=\s*(class|interface)\b(?!\s+of\b)\s*(?:\(([^)]*)\))?\s*(.*)$/i;
const SECAO = /^\s*(?:strict\s+)?(private|protected|public|published)\b/i;
const METODO = /^\s*(?:class\s+)?(procedure|function|constructor|destructor)\s+([A-Za-z_]\w*)\s*(?:\([^)]*\))?\s*(?::\s*([^;]+))?/i;
const PROPRIEDADE = /^\s*(?:class\s+)?property\s+([A-Za-z_]\w*)\s*(?:\[[^\]]*\])?\s*(?::\s*([A-Za-z_][\w.<>, ]*?))?\s*(?:\bread\b|\bwrite\b|\bdefault\b|;|$)/i;
const CAMPO = /^\s*([A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)*)\s*:\s*([^;]+);/;

export function extrairClasses(fonte: string): ClassePascal[] {
  const linhas = fonte.split(/\r?\n/).map(limpar);
  const classes: ClassePascal[] = [];
  for (let i = 0; i < linhas.length; i++) {
    const m = CABECALHO.exec(linhas[i]!);
    if (!m) continue;
    const resto = m[4]!.trim();
    // "TCliente = class;" e so um anuncio: a declaracao de verdade vem depois
    if (!m[3] && resto.startsWith(';')) continue;
    const ancestrais = (m[3] ?? '')
      .split(',')
      .map((a) => a.trim())
      .filter(Boolean);
    const ehInterface = m[2]!.toLowerCase() === 'interface';
    const classe: ClassePascal = {
      especie: ehInterface ? 'interface' : 'classe',
      nome: m[1]!,
      pai: ancestrais[0] ?? '',
      interfaces: ancestrais.slice(1),
      membros: [],
      linha: i + 1,
    };
    classes.push(classe);
    // "EErro = class(Exception);" nao tem corpo
    if (resto.startsWith(';')) continue;

    // sem secao declarada: published na classe (componentes do formulario), public na interface
    let visibilidade: Visibilidade = ehInterface ? 'public' : 'published';
    for (i++; i < linhas.length; i++) {
      const linha = linhas[i]!;
      if (/^\s*end\s*;/i.test(linha)) break;
      const s = SECAO.exec(linha);
      if (s) {
        visibilidade = s[1]!.toLowerCase() as Visibilidade;
        continue;
      }
      const metodo = METODO.exec(linha);
      if (metodo) {
        classe.membros.push({ especie: 'metodo', nome: metodo[2]!, tipo: (metodo[3] ?? '').trim(), visibilidade });
        continue;
      }
      const prop = PROPRIEDADE.exec(linha);
      if (prop) {
        classe.membros.push({ especie: 'propriedade', nome: prop[1]!, tipo: (prop[2] ?? '').trim(), visibilidade });
        continue;
      }
      const campo = CAMPO.exec(linha);
      if (campo) {
        for (const nome of campo[1]!.split(',')) {
          classe.membros.push({ especie: 'campo', nome: nome.trim(), tipo: campo[2]!.trim(), visibilidade });
        }
      }
    }
  }
  return classes;
}
