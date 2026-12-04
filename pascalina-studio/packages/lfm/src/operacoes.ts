// Edicoes sobre a arvore do formulario. Todas alteram o documento recebido; quem chama
// gera o texto de novo com gerarLfm e o grava no .lfm, que continua sendo a fonte da verdade.

import { descricaoDe, FORMULARIO, propriedadesIniciais, type DescComponente, type DescPropriedade } from './catalogo';
import type { ObjetoLfm, ValorLfm } from './tipos';

const igual = (a: string, b: string): boolean => a.toLowerCase() === b.toLowerCase();

export function percorrer(raiz: ObjetoLfm, visitar: (obj: ObjetoLfm, pai: ObjetoLfm | null) => void, pai: ObjetoLfm | null = null): void {
  visitar(raiz, pai);
  for (const filho of raiz.filhos) percorrer(filho, visitar, raiz);
}

export function encontrar(raiz: ObjetoLfm, nome: string): { obj: ObjetoLfm; pai: ObjetoLfm | null } | null {
  let achado: { obj: ObjetoLfm; pai: ObjetoLfm | null } | null = null;
  percorrer(raiz, (obj, pai) => {
    if (!achado && obj.nome !== '' && igual(obj.nome, nome)) achado = { obj, pai };
  });
  return achado;
}

/** Descricao do componente: a do formulario para a raiz, a do catalogo para os demais (null se desconhecido). */
export function descricaoDoObjeto(raiz: ObjetoLfm, obj: ObjetoLfm): DescComponente | null {
  return obj === raiz ? FORMULARIO : descricaoDe(obj.classe);
}

// ---------- leitura de propriedades ----------

export function valorDe(obj: ObjetoLfm, nome: string): ValorLfm | undefined {
  return obj.propriedades.find((p) => igual(p.nome, nome))?.valor;
}

export function inteiroDe(obj: ObjetoLfm, nome: string, padrao = 0): number {
  const v = valorDe(obj, nome);
  return v?.t === 'inteiro' ? v.v : padrao;
}

export function textoDe(obj: ObjetoLfm, nome: string, padrao = ''): string {
  const v = valorDe(obj, nome);
  return v?.t === 'texto' ? v.v : padrao;
}

export function logicoDe(obj: ObjetoLfm, nome: string, padrao = false): boolean {
  const v = valorDe(obj, nome);
  return v?.t === 'logico' ? v.v : padrao;
}

export function identDe(obj: ObjetoLfm, nome: string, padrao = ''): string {
  const v = valorDe(obj, nome);
  return v?.t === 'ident' ? v.v : padrao;
}

export function linhasDe(obj: ObjetoLfm, nome: string): string[] {
  const v = valorDe(obj, nome);
  return v?.t === 'lista' ? v.itens.map((i) => (i.t === 'texto' ? i.v : '')) : [];
}

// ---------- escrita de propriedades ----------

const ORDEM_LIMITES = ['left', 'height', 'top', 'width'];

/** Define (ou, com null, remove) uma propriedade. Propriedade nova entra na posicao em que o Lazarus a gravaria. */
export function definir(obj: ObjetoLfm, nome: string, valor: ValorLfm | null): void {
  const i = obj.propriedades.findIndex((p) => igual(p.nome, nome));
  if (valor === null) {
    if (i >= 0) obj.propriedades.splice(i, 1);
    return;
  }
  if (i >= 0) {
    obj.propriedades[i] = { nome: obj.propriedades[i]!.nome, valor };
    return;
  }
  // limites primeiro (Left, Height, Top, Width), depois ordem alfabetica; LCLVersion fica sempre no fim
  const chave = nome.toLowerCase();
  const posLimite = ORDEM_LIMITES.indexOf(chave);
  let onde = obj.propriedades.length;
  for (let k = 0; k < obj.propriedades.length; k++) {
    const atual = obj.propriedades[k]!.nome.toLowerCase();
    const limiteAtual = ORDEM_LIMITES.indexOf(atual);
    const vemDepois =
      posLimite >= 0
        ? limiteAtual === -1 || limiteAtual > posLimite
        : limiteAtual === -1 && (atual === 'lclversion' || atual > chave);
    if (vemDepois) {
      onde = k;
      break;
    }
  }
  obj.propriedades.splice(onde, 0, { nome, valor });
}

export type ValorEditor = string | number | boolean | string[];

/** Valor de uma propriedade do catalogo no formato do inspetor, aplicando o padrao da LCL. */
export function lerNoEditor(obj: ObjetoLfm, desc: DescPropriedade): ValorEditor {
  switch (desc.tipo) {
    case 'texto':
      return textoDe(obj, desc.nome, String(desc.padrao ?? ''));
    case 'inteiro':
      return inteiroDe(obj, desc.nome, Number(desc.padrao ?? 0));
    case 'logico':
      return logicoDe(obj, desc.nome, desc.padrao === true);
    case 'enum':
    case 'referencia':
      return identDe(obj, desc.nome, String(desc.padrao ?? ''));
    case 'linhas':
      return linhasDe(obj, desc.nome);
  }
}

/** Grava o valor vindo do inspetor; valor igual ao padrao da LCL sai do arquivo, como faz o Lazarus. */
export function gravarDoEditor(obj: ObjetoLfm, desc: DescPropriedade, valor: ValorEditor): void {
  if (desc.padrao !== undefined && valor === desc.padrao) {
    definir(obj, desc.nome, null);
    return;
  }
  switch (desc.tipo) {
    case 'texto':
      definir(obj, desc.nome, { t: 'texto', v: String(valor) });
      break;
    case 'inteiro':
      definir(obj, desc.nome, { t: 'inteiro', v: Math.trunc(Number(valor)) || 0 });
      break;
    case 'logico':
      definir(obj, desc.nome, { t: 'logico', v: valor === true });
      break;
    case 'enum':
    case 'referencia':
      definir(obj, desc.nome, String(valor) === '' ? null : { t: 'ident', v: String(valor) });
      break;
    case 'linhas': {
      const linhas = Array.isArray(valor) ? valor : [];
      definir(obj, desc.nome, linhas.length === 0 ? null : { t: 'lista', itens: linhas.map((v) => ({ t: 'texto', v })) });
      break;
    }
  }
}

// ---------- nomes ----------

export function nomesDe(raiz: ObjetoLfm): string[] {
  const nomes: string[] = [];
  percorrer(raiz, (obj) => {
    if (obj.nome !== '') nomes.push(obj.nome);
  });
  return nomes;
}

/** Primeiro nome livre com o prefixo: btn1, btn2... */
export function nomeLivre(raiz: ObjetoLfm, prefixo: string): string {
  const usados = new Set(nomesDe(raiz).map((n) => n.toLowerCase()));
  for (let n = 1; ; n++) {
    const candidato = `${prefixo}${n}`;
    if (!usados.has(candidato.toLowerCase())) return candidato;
  }
}

/** Mensagem de erro, ou null quando o nome pode ser usado para um componente. */
export function validarNomeComponente(raiz: ObjetoLfm, nome: string, atual?: string): string | null {
  if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(nome)) return 'Use letras sem acento, números e sublinhado, começando por letra.';
  if (atual !== undefined && igual(nome, atual)) return null;
  if (nomesDe(raiz).some((n) => igual(n, nome))) return `Já existe um componente chamado ${nome}.`;
  return null;
}

// ---------- estrutura ----------

export interface NovoComponente {
  obj: ObjetoLfm;
  desc: DescComponente;
}

/**
 * Cria um componente do catalogo dentro de nomePai, na posicao dada (relativa ao pai).
 * Lanca erro quando o pai nao aceita filhos daquela classe.
 */
export function adicionar(raiz: ObjetoLfm, nomePai: string, classe: string, posicao: { left: number; top: number }): NovoComponente {
  const desc = descricaoDe(classe);
  if (!desc) throw new Error(`Componente desconhecido: ${classe}`);
  const alvo = encontrar(raiz, nomePai);
  if (!alvo) throw new Error(`Componente ${nomePai} não encontrado.`);
  const pai = alvo.obj;
  const descPai = descricaoDoObjeto(raiz, pai);

  if (desc.paiObrigatorio) {
    if (!desc.paiObrigatorio.some((c) => igual(c, pai.classe))) throw new Error(`${desc.rotulo} só pode ficar dentro de ${desc.paiObrigatorio.join(' ou ')}.`);
  } else if (!desc.visual) {
    if (pai !== raiz) throw new Error(`${desc.rotulo} fica direto no formulário.`);
  } else if (!descPai?.recipiente) {
    throw new Error(`${pai.nome} não aceita componentes dentro.`);
  }

  const nome = nomeLivre(raiz, desc.prefixo);
  const obj: ObjetoLfm = { especie: 'object', nome, classe: desc.classe, indice: null, propriedades: [], filhos: [] };
  if (desc.visual && desc.largura > 0) {
    definir(obj, 'Left', { t: 'inteiro', v: Math.max(0, Math.round(posicao.left)) });
    definir(obj, 'Height', { t: 'inteiro', v: desc.altura });
    definir(obj, 'Top', { t: 'inteiro', v: Math.max(0, Math.round(posicao.top)) });
    definir(obj, 'Width', { t: 'inteiro', v: desc.largura });
  } else if (!desc.visual && !desc.paiObrigatorio) {
    // componente nao visual: so a posicao do icone no designer
    definir(obj, 'Left', { t: 'inteiro', v: Math.max(0, Math.round(posicao.left)) });
    definir(obj, 'Top', { t: 'inteiro', v: Math.max(0, Math.round(posicao.top)) });
  }
  for (const [prop, valor] of propriedadesIniciais(desc, nome)) definir(obj, prop, valor);
  if (desc.focavel) {
    const ordem = pai.filhos.filter((f) => valorDe(f, 'TabOrder') !== undefined).length;
    definir(obj, 'TabOrder', { t: 'inteiro', v: ordem });
  }
  pai.filhos.push(obj);

  if (igual(desc.classe, 'TMainMenu') && valorDe(raiz, 'Menu') === undefined) definir(raiz, 'Menu', { t: 'ident', v: nome });
  if (igual(desc.classe, 'TTabSheet') && valorDe(pai, 'ActivePage') === undefined) {
    definir(pai, 'ActivePage', { t: 'ident', v: nome });
    definir(pai, 'TabIndex', { t: 'inteiro', v: 0 });
  }
  return { obj, desc };
}

/** Remove o componente e os filhos; devolve os nomes removidos. As referencias a eles tambem saem. */
export function remover(raiz: ObjetoLfm, nome: string): string[] {
  const alvo = encontrar(raiz, nome);
  if (!alvo || !alvo.pai) return [];
  const removidos = nomesDe(alvo.obj);
  alvo.pai.filhos.splice(alvo.pai.filhos.indexOf(alvo.obj), 1);
  const fora = new Set(removidos.map((n) => n.toLowerCase()));
  percorrer(raiz, (obj) => {
    const sobraPagina = obj.filhos.find((f) => igual(f.classe, 'TTabSheet'));
    for (const prop of [...obj.propriedades]) {
      if (prop.valor.t !== 'ident' || !fora.has(prop.valor.v.toLowerCase())) continue;
      // a pagina ativa passa a ser a primeira que sobrou
      if (igual(prop.nome, 'ActivePage') && sobraPagina) definir(obj, 'ActivePage', { t: 'ident', v: sobraPagina.nome });
      else definir(obj, prop.nome, null);
    }
    if (igual(obj.classe, 'TPageControl')) {
      if (!sobraPagina) definir(obj, 'TabIndex', null);
      else if (valorDe(obj, 'TabIndex') !== undefined) {
        const paginas = obj.filhos.filter((f) => igual(f.classe, 'TTabSheet'));
        const ativa = paginas.findIndex((p) => igual(p.nome, identDe(obj, 'ActivePage')));
        definir(obj, 'TabIndex', { t: 'inteiro', v: Math.max(0, ativa) });
      }
    }
  });
  return removidos;
}

/** Troca o nome do componente e as referencias a ele (ActivePage, Menu, DataSource...). */
export function renomear(raiz: ObjetoLfm, antigo: string, novo: string): void {
  const erro = validarNomeComponente(raiz, novo, antigo);
  if (erro) throw new Error(erro);
  const alvo = encontrar(raiz, antigo);
  if (!alvo) throw new Error(`Componente ${antigo} não encontrado.`);
  percorrer(raiz, (obj) => {
    for (const prop of obj.propriedades) {
      // nomes de metodos (OnClick = btn1Click) tambem sao identificadores, mas nunca iguais ao nome de um componente
      if (prop.valor.t === 'ident' && igual(prop.valor.v, antigo) && !/^on[A-Z]/i.test(prop.nome)) {
        definir(obj, prop.nome, { t: 'ident', v: novo });
      }
    }
  });
  alvo.obj.nome = novo;
}

/** Nomes dos metodos ligados a eventos em todo o formulario. */
export function manipuladoresDe(raiz: ObjetoLfm): string[] {
  const nomes = new Set<string>();
  percorrer(raiz, (obj) => {
    for (const prop of obj.propriedades) {
      if (prop.valor.t === 'ident' && /^On[A-Z]/.test(prop.nome)) nomes.add(prop.valor.v);
    }
  });
  return [...nomes];
}
