// Edicoes cirurgicas na unit de um formulario: campos dos componentes, metodos de evento e uses.
// Trabalha linha a linha e so toca nas linhas necessarias; o restante do fonte sai intacto.

import { limpar } from './declaracoes';

interface Fonte {
  linhas: string[];
  fimDeLinha: string;
}

function abrir(fonte: string): Fonte {
  return { linhas: fonte.split(/\r?\n/), fimDeLinha: fonte.includes('\r\n') ? '\r\n' : '\n' };
}

const fechar = (f: Fonte): string => f.linhas.join(f.fimDeLinha);

function escapar(texto: string): string {
  return texto.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

const SECAO = /^\s*(?:strict\s+)?(?:private|protected|public|published)\b/i;
const FIM_CLASSE = /^\s*end\s*;/i;
const CAMPO = /^\s*[A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)*\s*:\s*[^;]+;/;
const METODO = /^\s*(?:class\s+)?(?:procedure|function|constructor|destructor)\b/i;

interface Secao {
  /** Linha do cabecalho "TFrmX = class(TForm)". */
  cabecalho: number;
  /** Primeira linha depois da secao inicial (onde comeca private/public ou o end da classe). */
  fim: number;
  recuo: string;
}

/** Secao inicial da classe do formulario: e nela que a LCL espera os componentes e os eventos. */
function secaoDoFormulario(f: Fonte, classe: string): Secao {
  const cabecalho = f.linhas.findIndex((l) => new RegExp(`^\\s*${escapar(classe)}\\s*=\\s*class\\b`, 'i').test(limpar(l)));
  if (cabecalho === -1) throw new Error(`A classe ${classe} não foi encontrada na unit.`);
  let fim = cabecalho + 1;
  while (fim < f.linhas.length && !SECAO.test(limpar(f.linhas[fim]!)) && !FIM_CLASSE.test(limpar(f.linhas[fim]!))) fim++;
  if (fim >= f.linhas.length) throw new Error(`A classe ${classe} não tem "end;".`);
  const recuoClasse = /^\s*/.exec(f.linhas[cabecalho]!)![0];
  // usa o recuo de um membro existente; sem membros, dois espacos alem do cabecalho
  let recuo = recuoClasse + '  ';
  for (let i = cabecalho + 1; i < fim; i++) {
    if (f.linhas[i]!.trim() !== '') {
      recuo = /^\s*/.exec(f.linhas[i]!)![0];
      break;
    }
  }
  return { cabecalho, fim, recuo };
}

function linhaDoCampo(f: Fonte, s: Secao, nome: string): number {
  const padrao = new RegExp(`^\\s*(?:\\w+\\s*,\\s*)*${escapar(nome)}\\s*(?:,\\s*\\w+\\s*)*:`, 'i');
  for (let i = s.cabecalho + 1; i < s.fim; i++) {
    if (padrao.test(limpar(f.linhas[i]!))) return i;
  }
  return -1;
}

/** Declara o componente na classe do formulario (nada muda se ele ja estiver declarado). */
export function adicionarCampo(fonte: string, classe: string, nome: string, tipo: string): string {
  const f = abrir(fonte);
  const s = secaoDoFormulario(f, classe);
  if (linhaDoCampo(f, s, nome) !== -1) return fonte;
  // campos vem antes dos metodos: entra depois do ultimo campo, ou logo abaixo do cabecalho
  let onde = s.cabecalho + 1;
  for (let i = s.cabecalho + 1; i < s.fim; i++) {
    const linha = limpar(f.linhas[i]!);
    if (METODO.test(linha)) break;
    if (CAMPO.test(linha)) onde = i + 1;
  }
  f.linhas.splice(onde, 0, `${s.recuo}${nome}: ${tipo};`);
  return fechar(f);
}

/** Tira a declaracao do componente da classe do formulario. */
export function removerCampo(fonte: string, classe: string, nome: string): string {
  const f = abrir(fonte);
  const s = secaoDoFormulario(f, classe);
  const i = linhaDoCampo(f, s, nome);
  if (i === -1) return fonte;
  const linha = f.linhas[i]!;
  const [nomes] = linha.split(':');
  const lista = nomes!.split(',').map((n) => n.trim());
  if (lista.length === 1) f.linhas.splice(i, 1);
  else {
    // "edtA, edtB: TEdit;" -> tira so o nome pedido
    const restantes = lista.filter((n) => n.toLowerCase() !== nome.toLowerCase());
    f.linhas[i] = `${/^\s*/.exec(linha)![0]}${restantes.join(', ')}:${linha.slice(linha.indexOf(':') + 1)}`;
  }
  return fechar(f);
}

/** Troca o nome do componente na declaracao e em todo o codigo da unit (fora de textos e comentarios). */
export function renomearIdentificador(fonte: string, antigo: string, novo: string): string {
  const f = abrir(fonte);
  const padrao = new RegExp(`\\b${escapar(antigo)}\\b`, 'gi');
  f.linhas = f.linhas.map((linha) => {
    const mascara = limpar(linha);
    let saida = '';
    let ultimo = 0;
    for (const m of mascara.matchAll(padrao)) {
      // "Obj.Nome" de outro objeto nao e o componente; "Self.Nome" e
      const antes = mascara.slice(0, m.index).trimEnd();
      if (antes.endsWith('.') && !/\bself\s*\.$/i.test(antes)) continue;
      saida += linha.slice(ultimo, m.index) + novo;
      ultimo = m.index + m[0].length;
    }
    return saida + linha.slice(ultimo);
  });
  return fechar(f);
}

export interface ManipuladorCriado {
  fonte: string;
  /** Linha e coluna (a partir de 1) onde o cursor deve ficar: dentro do begin..end do metodo. */
  linha: number;
  coluna: number;
  /** false quando o metodo ja existia e nada foi escrito. */
  criado: boolean;
}

/**
 * Garante o metodo de evento na unit: declaracao na classe do formulario e corpo vazio
 * no fim da implementation. Se o corpo ja existir, apenas devolve onde ele esta.
 */
export function adicionarManipulador(fonte: string, classe: string, metodo: string, assinatura: string): ManipuladorCriado {
  const f = abrir(fonte);
  const corpo = new RegExp(`^\\s*procedure\\s+${escapar(classe)}\\s*\\.\\s*${escapar(metodo)}\\b`, 'i');
  const acharCorpo = (): number => f.linhas.findIndex((l) => corpo.test(limpar(l)));
  const cursorNoCorpo = (inicio: number): { linha: number; coluna: number } => {
    for (let i = inicio; i < f.linhas.length; i++) {
      if (/^\s*begin\b/i.test(limpar(f.linhas[i]!))) return { linha: i + 2, coluna: 3 };
    }
    return { linha: inicio + 1, coluna: 1 };
  };

  let criado = false;
  const s = secaoDoFormulario(f, classe);
  const declaracao = new RegExp(`^\\s*procedure\\s+${escapar(metodo)}\\b`, 'i');
  let declarado = false;
  for (let i = s.cabecalho + 1; i < s.fim; i++) {
    if (declaracao.test(limpar(f.linhas[i]!))) declarado = true;
  }
  if (!declarado) {
    // metodos de evento ficam no fim da secao inicial, depois dos campos e dos outros metodos
    let onde = s.fim;
    while (onde > s.cabecalho + 1 && f.linhas[onde - 1]!.trim() === '') onde--;
    f.linhas.splice(onde, 0, `${s.recuo}procedure ${metodo}${assinatura};`);
    criado = true;
  }

  let noCorpo = acharCorpo();
  if (noCorpo === -1) {
    // antes de initialization/finalization, se houver; senao antes do "end." final
    let onde = -1;
    for (let i = f.linhas.length - 1; i >= 0; i--) {
      const linha = limpar(f.linhas[i]!);
      if (/^end\s*\./i.test(linha) && onde === -1) onde = i;
      if (/^(initialization|finalization)\b/i.test(linha)) onde = i;
      if (/^implementation\b/i.test(linha)) break;
    }
    if (onde === -1) throw new Error('A unit não tem "end." final.');
    // a linha do corpo ja vem recuada, para o cursor cair no lugar de digitar
    const bloco = [`procedure ${classe}.${metodo}${assinatura};`, 'begin', '  ', 'end;', ''];
    if (onde > 0 && f.linhas[onde - 1]!.trim() !== '') bloco.unshift('');
    f.linhas.splice(onde, 0, ...bloco);
    criado = true;
    noCorpo = acharCorpo();
  }
  return { fonte: fechar(f), ...cursorNoCorpo(noCorpo), criado };
}

/** Garante a unit na clausula uses da interface (onde a classe do formulario e declarada). */
export function garantirUses(fonte: string, unit: string): string {
  const f = abrir(fonte);
  const interfaceEm = f.linhas.findIndex((l) => /^\s*interface\b/i.test(limpar(l)));
  if (interfaceEm === -1) throw new Error('A unit não tem seção interface.');
  let usesEm = -1;
  for (let i = interfaceEm + 1; i < f.linhas.length; i++) {
    const linha = limpar(f.linhas[i]!);
    if (/^\s*uses\b/i.test(linha)) {
      usesEm = i;
      break;
    }
    if (/^\s*(type|const|var|implementation|procedure|function|resourcestring)\b/i.test(linha)) break;
  }
  if (usesEm === -1) {
    f.linhas.splice(interfaceEm + 1, 0, '', 'uses', `  ${unit};`);
    return fechar(f);
  }
  const palavra = new RegExp(`\\b${escapar(unit)}\\b`, 'i');
  for (let i = usesEm; i < f.linhas.length; i++) {
    const linha = limpar(f.linhas[i]!);
    if (palavra.test(i === usesEm ? linha.replace(/^\s*uses\b/i, '') : linha)) return fonte;
    const pontoEVirgula = linha.indexOf(';');
    if (pontoEVirgula !== -1) {
      const original = f.linhas[i]!;
      f.linhas[i] = `${original.slice(0, pontoEVirgula).trimEnd()}, ${unit}${original.slice(pontoEVirgula)}`;
      return fechar(f);
    }
  }
  throw new Error('A cláusula uses não termina com ponto e vírgula.');
}

/** Garante a unit na clausula uses do programa (.lpr). */
export function garantirUsesDoPrograma(fonte: string, unit: string): string {
  const f = abrir(fonte);
  const usesEm = f.linhas.findIndex((l) => /^\s*uses\b/i.test(limpar(l)));
  if (usesEm === -1) throw new Error('O programa não tem cláusula uses.');
  const palavra = new RegExp(`\\b${escapar(unit)}\\b`, 'i');
  for (let i = usesEm; i < f.linhas.length; i++) {
    const linha = limpar(f.linhas[i]!);
    if (palavra.test(i === usesEm ? linha.replace(/^\s*uses\b/i, '') : linha)) return fonte;
    const pontoEVirgula = linha.indexOf(';');
    if (pontoEVirgula !== -1) {
      const original = f.linhas[i]!;
      f.linhas[i] = `${original.slice(0, pontoEVirgula).trimEnd()}, ${unit}${original.slice(pontoEVirgula)}`;
      return fechar(f);
    }
  }
  throw new Error('A cláusula uses do programa não termina com ponto e vírgula.');
}

/** Garante "Application.CreateForm(TClasse, Variavel);" no programa, depois dos formularios ja criados. */
export function garantirCriacaoDoFormulario(fonte: string, classe: string, variavel: string): string {
  const f = abrir(fonte);
  const ja = new RegExp(`Application\\s*\\.\\s*CreateForm\\s*\\(\\s*${escapar(classe)}\\s*,`, 'i');
  if (f.linhas.some((l) => ja.test(limpar(l)))) return fonte;
  const executa = f.linhas.findIndex((l) => /^\s*Application\s*\.\s*Run\s*;/i.test(limpar(l)));
  if (executa === -1) throw new Error('O programa não tem "Application.Run;".');
  const recuo = /^\s*/.exec(f.linhas[executa]!)![0];
  f.linhas.splice(executa, 0, `${recuo}Application.CreateForm(${classe}, ${variavel});`);
  return fechar(f);
}
