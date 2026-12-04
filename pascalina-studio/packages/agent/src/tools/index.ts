import type { Ferramenta, Modo } from '../tipos';
import { criarForm, criarUnit, editarTrecho, lerUnit, listarProjeto } from './arquivos';
import { compilar, executar } from './build';
import { diagramaClasses, perguntarPessoa } from './outras';

export const FERRAMENTAS: Ferramenta[] = [
  listarProjeto,
  lerUnit,
  criarUnit,
  criarForm,
  editarTrecho,
  compilar,
  executar,
  diagramaClasses,
  perguntarPessoa,
];

/** Ferramentas de cada modo: so o Construtor altera e compila; o Corretor so le e edita trechos. */
export function ferramentasDe(modo: Modo): Ferramenta[] {
  if (modo === 'construtor') return FERRAMENTAS;
  if (modo === 'corretor') return [editarTrecho, lerUnit];
  return FERRAMENTAS.filter((f) => f.somenteLeitura);
}
