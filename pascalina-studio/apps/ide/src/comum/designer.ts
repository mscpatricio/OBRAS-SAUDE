// Acoes do designer que mexem ao mesmo tempo no .lfm (layout) e no .pas (classe do formulario).
// Sao funcoes puras sobre os dois textos: a IDE as aplica nos modelos do editor e os testes
// as usam para montar um formulario e compilar de verdade.

import {
  adicionar,
  descricaoDe,
  descricaoDoObjeto,
  encontrar,
  gerarLfm,
  identDe,
  lerLfm,
  definir,
  remover,
  renomear,
  type ObjetoLfm,
} from '@pascalina/lfm';
import { adicionarCampo, adicionarManipulador, garantirUses, removerCampo, renomearIdentificador } from '@pascalina/pascal-parser';

export interface ParDeFontes {
  lfm: string;
  pas: string;
}

/** Aplica uma edicao que so toca no layout. */
export function editarLfm(lfm: string, editar: (raiz: ObjetoLfm) => void): string {
  const doc = lerLfm(lfm);
  editar(doc.raiz);
  return gerarLfm(doc);
}

function declarar(pas: string, classeForm: string, obj: ObjetoLfm): string {
  const desc = descricaoDe(obj.classe);
  let fonte = adicionarCampo(pas, classeForm, obj.nome, obj.classe);
  if (desc) fonte = garantirUses(fonte, desc.unit);
  return fonte;
}

/** Cria o componente no layout e o declara na classe do formulario. Devolve o nome que ele recebeu. */
export function adicionarComponente(
  par: ParDeFontes,
  nomePai: string,
  classe: string,
  posicao: { left: number; top: number },
): { par: ParDeFontes; nome: string } {
  const doc = lerLfm(par.lfm);
  const { obj } = adicionar(doc.raiz, nomePai, classe, posicao);
  let pas = declarar(par.pas, doc.raiz.classe, obj);
  // abas nascem com uma pagina, para ja aceitarem componentes
  if (obj.classe === 'TPageControl') {
    const pagina = adicionar(doc.raiz, obj.nome, 'TTabSheet', { left: 0, top: 0 }).obj;
    pas = declarar(pas, doc.raiz.classe, pagina);
  }
  return { par: { lfm: gerarLfm(doc), pas }, nome: obj.nome };
}

/** Remove o componente (e os filhos) do layout e da classe. Os metodos de evento ficam no codigo. */
export function removerComponente(par: ParDeFontes, nome: string): ParDeFontes {
  const doc = lerLfm(par.lfm);
  let pas = par.pas;
  for (const removido of remover(doc.raiz, nome)) pas = removerCampo(pas, doc.raiz.classe, removido);
  return { lfm: gerarLfm(doc), pas };
}

/** Renomeia o componente no layout e no codigo da unit. */
export function renomearComponente(par: ParDeFontes, antigo: string, novo: string): ParDeFontes {
  const doc = lerLfm(par.lfm);
  renomear(doc.raiz, antigo, novo);
  return { lfm: gerarLfm(doc), pas: renomearIdentificador(par.pas, antigo, novo) };
}

export interface EventoLigado {
  par: ParDeFontes;
  metodo: string;
  /** Onde colocar o cursor no .pas: dentro do corpo do metodo. */
  linha: number;
  coluna: number;
}

/** Nome padrao do metodo: btnSalvar + OnClick -> btnSalvarClick; no formulario, FormCreate. */
export function nomePadraoDoMetodo(raiz: ObjetoLfm, obj: ObjetoLfm, evento: string): string {
  return `${obj === raiz ? 'Form' : obj.nome}${evento.replace(/^On/, '')}`;
}

/** Liga o evento a um metodo, criando declaracao e corpo vazio no .pas se ainda nao existirem. */
export function ligarEvento(par: ParDeFontes, nomeComponente: string, evento: string, metodo?: string): EventoLigado {
  const doc = lerLfm(par.lfm);
  const alvo = encontrar(doc.raiz, nomeComponente);
  if (!alvo) throw new Error(`Componente ${nomeComponente} não encontrado.`);
  const desc = descricaoDoObjeto(doc.raiz, alvo.obj);
  const descEvento = desc?.eventos.find((e) => e.nome === evento);
  if (!descEvento) throw new Error(`${alvo.obj.classe} não tem o evento ${evento} no catálogo.`);
  const nome = metodo?.trim() || identDe(alvo.obj, evento) || nomePadraoDoMetodo(doc.raiz, alvo.obj, evento);
  if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(nome)) throw new Error('Nome de método inválido: use letras sem acento, números e sublinhado.');
  definir(alvo.obj, evento, { t: 'ident', v: nome });
  const r = adicionarManipulador(par.pas, doc.raiz.classe, nome, descEvento.assinatura);
  return { par: { lfm: gerarLfm(doc), pas: r.fonte }, metodo: nome, linha: r.linha, coluna: r.coluna };
}

/** Desliga o evento no layout; o metodo continua no codigo. */
export function desligarEvento(lfm: string, nomeComponente: string, evento: string): string {
  return editarLfm(lfm, (raiz) => {
    const alvo = encontrar(raiz, nomeComponente);
    if (alvo) definir(alvo.obj, evento, null);
  });
}
