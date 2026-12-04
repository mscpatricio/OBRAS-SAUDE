// Ollama local (http://localhost:11434), pela API /api/chat com ferramentas. Sem dependencia: usa fetch.

import { ErroProvedor, type Bloco, type Mensagem, type Pedido, type Provedor, type RespostaModelo } from './tipos';

export const MODELO_OLLAMA_PADRAO = 'qwen2.5-coder';
export const MODELOS_OLLAMA = ['qwen2.5-coder', 'deepseek-coder'] as const;
export const URL_OLLAMA_PADRAO = 'http://localhost:11434';

export interface OpcoesOllama {
  modelo?: string;
  url?: string;
  /** Tamanho do contexto pedido ao Ollama; o padrao dele (4096) nao comporta um projeto. */
  contexto?: number;
}

interface ChamadaOllama {
  function: { name: string; arguments: unknown };
}

interface MensagemOllama {
  role: 'system' | 'user' | 'assistant' | 'tool';
  content: string;
  tool_calls?: ChamadaOllama[];
  tool_name?: string;
}

interface PedacoOllama {
  message?: { content?: string; tool_calls?: ChamadaOllama[] };
  done?: boolean;
  done_reason?: string;
  prompt_eval_count?: number;
  eval_count?: number;
  error?: string;
}

function paraOllama(m: Mensagem): MensagemOllama[] {
  if (m.papel === 'agente') {
    const usos = m.blocos.filter((b) => b.tipo === 'uso');
    return [
      {
        role: 'assistant',
        content: m.blocos.map((b) => (b.tipo === 'texto' ? b.texto : '')).join(''),
        ...(usos.length > 0
          ? { tool_calls: usos.map((b) => ({ function: { name: b.nome, arguments: b.entrada } })) }
          : {}),
      },
    ];
  }
  const saida: MensagemOllama[] = [];
  for (const b of m.blocos) {
    if (b.tipo === 'resultado') saida.push({ role: 'tool', content: b.conteudo, tool_name: b.nome });
    else if (b.tipo === 'texto') saida.push({ role: 'user', content: b.texto });
  }
  return saida;
}

export function criarOllama(opcoes: OpcoesOllama = {}): Provedor {
  const modelo = opcoes.modelo ?? MODELO_OLLAMA_PADRAO;
  const url = (opcoes.url ?? URL_OLLAMA_PADRAO).replace(/\/+$/, '');
  let sequencia = 0;

  return {
    nome: 'ollama',
    modelo,
    async conversar(pedido: Pedido): Promise<RespostaModelo> {
      let resposta: Response;
      try {
        resposta = await fetch(`${url}/api/chat`, {
          method: 'POST',
          headers: { 'content-type': 'application/json' },
          signal: pedido.sinal,
          body: JSON.stringify({
            model: modelo,
            stream: true,
            options: { num_ctx: opcoes.contexto ?? 32768 },
            messages: [{ role: 'system', content: pedido.sistema }, ...pedido.mensagens.flatMap(paraOllama)],
            tools: pedido.ferramentas.map((f) => ({
              type: 'function',
              function: { name: f.nome, description: f.descricao, parameters: f.esquema },
            })),
          }),
        });
      } catch (e) {
        if (pedido.sinal?.aborted) throw new ErroProvedor('Pedido cancelado.', 'cancelado');
        throw new ErroProvedor(
          `Não foi possível falar com o Ollama em ${url}. Verifique se ele está em execução (${e instanceof Error ? e.message : String(e)}).`,
          'rede',
        );
      }
      if (!resposta.ok || !resposta.body) {
        const texto = await resposta.text().catch(() => '');
        let detalhe = texto;
        try {
          detalhe = (JSON.parse(texto) as PedacoOllama).error ?? texto;
        } catch {
          // corpo que nao e JSON: mostra como veio
        }
        throw new ErroProvedor(
          resposta.status === 404
            ? `O Ollama não tem o modelo "${modelo}". Baixe com: ollama pull ${modelo}`
            : `Erro ${resposta.status} do Ollama: ${detalhe}`,
        );
      }

      // a resposta vem em linhas JSON; texto e chamadas de ferramenta chegam aos pedacos
      let texto = '';
      const chamadas: ChamadaOllama[] = [];
      let final: PedacoOllama = {};
      const tratar = (linha: string): void => {
        if (linha.trim() === '') return;
        const pedaco = JSON.parse(linha) as PedacoOllama;
        if (pedaco.error) throw new ErroProvedor(`Erro do Ollama: ${pedaco.error}`);
        const trecho = pedaco.message?.content ?? '';
        if (trecho) {
          texto += trecho;
          pedido.aoTexto?.(trecho);
        }
        if (pedaco.message?.tool_calls) chamadas.push(...pedaco.message.tool_calls);
        if (pedaco.done) final = pedaco;
      };
      const decodificador = new TextDecoder();
      let resto = '';
      try {
        for await (const parte of resposta.body as unknown as AsyncIterable<Uint8Array>) {
          resto += decodificador.decode(parte, { stream: true });
          const linhas = resto.split('\n');
          resto = linhas.pop() ?? '';
          linhas.forEach(tratar);
        }
        tratar(resto);
      } catch (e) {
        if (e instanceof ErroProvedor) throw e;
        if (pedido.sinal?.aborted) throw new ErroProvedor('Pedido cancelado.', 'cancelado');
        throw new ErroProvedor(`A resposta do Ollama foi interrompida: ${e instanceof Error ? e.message : String(e)}`, 'rede');
      }

      const blocos: Bloco[] = [];
      if (texto) blocos.push({ tipo: 'texto', texto });
      for (const c of chamadas) {
        let entrada = c.function.arguments;
        // alguns modelos mandam os argumentos como texto JSON
        if (typeof entrada === 'string') {
          try {
            entrada = JSON.parse(entrada);
          } catch {
            // fica como texto: a validacao da ferramenta devolve o erro ao modelo
          }
        }
        // o Ollama nao numera as chamadas: a IDE cria o identificador
        blocos.push({ tipo: 'uso', id: `ollama-${++sequencia}`, nome: c.function.name, entrada });
      }
      return {
        mensagem: { papel: 'agente', blocos },
        fim: chamadas.length > 0 ? 'ferramentas' : final.done_reason === 'length' ? 'limite' : 'fim',
        uso: { entrada: final.prompt_eval_count ?? 0, saida: final.eval_count ?? 0 },
      };
    },
  };
}
