// Confere a entrada de uma ferramenta contra o esquema dela. A entrada vem do modelo e pode
// chegar incompleta (resposta cortada) ou com tipos errados: nada roda sem passar por aqui.

interface No {
  type?: string;
  enum?: unknown[];
  properties?: Record<string, No>;
  required?: string[];
  items?: No;
  additionalProperties?: boolean;
}

function conferir(valor: unknown, no: No, caminho: string): string | null {
  switch (no.type) {
    case 'string':
      if (typeof valor !== 'string') return `${caminho} deve ser texto`;
      break;
    case 'integer':
      if (typeof valor !== 'number' || !Number.isInteger(valor)) return `${caminho} deve ser número inteiro`;
      break;
    case 'boolean':
      if (typeof valor !== 'boolean') return `${caminho} deve ser true ou false`;
      break;
    case 'array': {
      if (!Array.isArray(valor)) return `${caminho} deve ser uma lista`;
      for (const [i, item] of valor.entries()) {
        const erro = no.items ? conferir(item, no.items, `${caminho}[${i}]`) : null;
        if (erro) return erro;
      }
      break;
    }
    case 'object': {
      if (typeof valor !== 'object' || valor === null || Array.isArray(valor)) return `${caminho} deve ser um objeto`;
      const objeto = valor as Record<string, unknown>;
      for (const nome of no.required ?? []) {
        if (objeto[nome] === undefined) return `falta ${caminho === 'entrada' ? '' : caminho + '.'}${nome}`;
      }
      for (const [nome, v] of Object.entries(objeto)) {
        const filho = no.properties?.[nome];
        if (!filho) {
          if (no.additionalProperties === false) return `${caminho} não aceita o campo "${nome}"`;
          continue;
        }
        const erro = conferir(v, filho, caminho === 'entrada' ? nome : `${caminho}.${nome}`);
        if (erro) return erro;
      }
      break;
    }
  }
  if (no.enum && !no.enum.includes(valor)) return `${caminho} deve ser um de: ${no.enum.join(', ')}`;
  return null;
}

/** Devolve a descricao do primeiro problema, ou null se a entrada obedece ao esquema. */
export function validarEntrada(esquema: unknown, entrada: unknown): string | null {
  return conferir(entrada, esquema as No, 'entrada');
}
