// Apoio dos testes: um provedor que segue um roteiro em vez de chamar um modelo.

import type { Bloco, Mensagem, Pedido, Provedor, RespostaModelo } from '@pascalina/providers';

export type Passo = (pedido: Pedido) => Bloco[] | Promise<Bloco[]>;

export const usar = (nome: string, entrada: Record<string, unknown> = {}): Bloco => ({
  tipo: 'uso',
  id: `uso-${Math.random().toString(36).slice(2, 10)}`,
  nome,
  entrada,
});

export const dizer = (texto: string): Bloco => ({ tipo: 'texto', texto });

/** Texto dos resultados de ferramenta da ultima mensagem que o "modelo" recebeu. */
export function ultimosResultados(pedido: Pedido): string {
  const ultima = pedido.mensagens.at(-1) as Mensagem;
  return ultima.blocos.map((b) => (b.tipo === 'resultado' ? b.conteudo : b.tipo === 'texto' ? b.texto : '')).join('\n---\n');
}

export interface ProvedorRoteirizado extends Provedor {
  /** Pedidos recebidos, na ordem. */
  pedidos: Pedido[];
  restantes(): number;
}

/** Cada chamada ao modelo consome um passo do roteiro; passo com uso de ferramenta pede ferramentas. */
export function roteiro(passos: Passo[]): ProvedorRoteirizado {
  const fila = [...passos];
  const pedidos: Pedido[] = [];
  return {
    nome: 'roteiro',
    modelo: 'teste',
    pedidos,
    restantes: () => fila.length,
    async conversar(pedido: Pedido): Promise<RespostaModelo> {
      // copia: o historico continua crescendo depois da chamada
      pedidos.push({ ...pedido, mensagens: [...pedido.mensagens] });
      const passo = fila.shift();
      if (!passo) throw new Error('O roteiro acabou, mas o agente chamou o modelo de novo.');
      const blocos = await passo(pedido);
      for (const b of blocos) if (b.tipo === 'texto') pedido.aoTexto?.(b.texto);
      return {
        mensagem: { papel: 'agente', blocos },
        fim: blocos.some((b) => b.tipo === 'uso') ? 'ferramentas' : 'fim',
        uso: { entrada: 10, saida: 5 },
      };
    },
  };
}
