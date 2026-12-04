// Plano do Arquiteto: o que sera construido, em JSON, antes de qualquer codigo.

export interface CampoEntidade {
  nome: string;
  tipo: string;
  obrigatorio?: boolean;
}

export interface Plano {
  /** Uma ou duas frases: o que o sistema faz. */
  resumo: string;
  entidades: Array<{ nome: string; descricao?: string; campos: CampoEntidade[] }>;
  classes: Array<{
    nome: string;
    unit: string;
    responsabilidade: string;
    herda?: string;
    interfaces?: string[];
    padrao?: string;
  }>;
  formularios: Array<{ nome: string; unit: string; titulo: string; descricao: string; componentes?: string[] }>;
  tabelas: Array<{ nome: string; colunas: Array<{ nome: string; tipo: string; restricoes?: string }> }>;
  /** Padroes de projeto adotados e por que. */
  padroes?: string[];
}

const ehTexto = (v: unknown): v is string => typeof v === 'string' && v.trim() !== '';
const ehLista = (v: unknown): v is Array<Record<string, unknown>> =>
  Array.isArray(v) && v.every((i) => typeof i === 'object' && i !== null);

/** Confere o formato do plano; devolve o problema encontrado ou null. */
export function validarPlano(p: unknown): string | null {
  if (typeof p !== 'object' || p === null || Array.isArray(p)) return 'o plano deve ser um objeto JSON';
  const plano = p as Record<string, unknown>;
  if (!ehTexto(plano.resumo)) return 'falta "resumo"';
  for (const lista of ['entidades', 'classes', 'formularios', 'tabelas'] as const) {
    if (!ehLista(plano[lista])) return `"${lista}" deve ser uma lista de objetos`;
  }
  for (const c of plano.classes as Array<Record<string, unknown>>) {
    if (!ehTexto(c.nome) || !ehTexto(c.unit)) return 'toda classe precisa de "nome" e "unit"';
  }
  for (const f of plano.formularios as Array<Record<string, unknown>>) {
    if (!ehTexto(f.nome) || !ehTexto(f.unit)) return 'todo formulário precisa de "nome" e "unit"';
  }
  for (const e of plano.entidades as Array<Record<string, unknown>>) {
    if (!ehTexto(e.nome) || !ehLista(e.campos)) return 'toda entidade precisa de "nome" e de uma lista "campos"';
  }
  for (const t of plano.tabelas as Array<Record<string, unknown>>) {
    if (!ehTexto(t.nome) || !ehLista(t.colunas)) return 'toda tabela precisa de "nome" e de uma lista "colunas"';
  }
  if ((plano.classes as unknown[]).length + (plano.formularios as unknown[]).length === 0) {
    return 'o plano não tem classes nem formulários';
  }
  return null;
}

/**
 * Procura o plano na resposta do Arquiteto: o ultimo bloco ```json. Devolve null quando a
 * resposta nao traz plano (o Arquiteto pode estar so tirando uma duvida).
 */
export function extrairPlano(texto: string): { plano: Plano } | { erro: string } | null {
  const blocos = [...texto.matchAll(/```json\s*\n([\s\S]*?)```/g)];
  const ultimo = blocos.at(-1)?.[1];
  if (!ultimo) return null;
  let lido: unknown;
  try {
    lido = JSON.parse(ultimo);
  } catch (e) {
    return { erro: `o JSON do plano não pôde ser lido (${e instanceof Error ? e.message : String(e)})` };
  }
  const problema = validarPlano(lido);
  return problema ? { erro: problema } : { plano: lido as Plano };
}
