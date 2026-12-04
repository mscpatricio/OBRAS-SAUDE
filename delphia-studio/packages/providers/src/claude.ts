// Claude pela API da Anthropic (SDK oficial), com uso de ferramentas e resposta em fluxo.

import Anthropic from '@anthropic-ai/sdk';
import { ErroProvedor, type Bloco, type Mensagem, type MotivoFim, type Pedido, type Provedor, type RespostaModelo } from './tipos';

export const MODELO_CLAUDE_PADRAO = 'claude-sonnet-5-5';
export const MODELOS_CLAUDE = ['claude-sonnet-5-5', 'claude-opus-5-5', 'claude-haiku-5-5'] as const;

export interface OpcoesClaude {
  chave: string;
  modelo?: string;
  /** Endereco da API. Fixo por padrao: variaveis de ambiente da maquina nao redirecionam a IDE. */
  urlBase?: string;
  esforco?: 'low' | 'medium' | 'high';
  maxTokens?: number;
}

/** Modelos que aceitam o recuo automatico para outro modelo quando recusam um pedido. */
const COM_RECUO = /^claude-(sonnet-5-5|opus-5|fable-5)/;
const BETA_RECUO = 'server-side-fallback-2026-07-01';

const FIM: Partial<Record<Anthropic.Beta.BetaStopReason, MotivoFim>> = {
  end_turn: 'fim',
  stop_sequence: 'fim',
  tool_use: 'ferramentas',
  max_tokens: 'limite',
  model_context_window_exceeded: 'limite',
  refusal: 'recusa',
};

function paraApi(m: Mensagem): Anthropic.Beta.BetaMessageParam {
  if (m.papel === 'agente') {
    // a resposta do modelo volta exatamente como veio (raciocinio incluido)
    if (m.bruto) return { role: 'assistant', content: m.bruto as Anthropic.Beta.BetaContentBlockParam[] };
    return {
      role: 'assistant',
      content: m.blocos.flatMap((b): Anthropic.Beta.BetaContentBlockParam[] =>
        b.tipo === 'texto'
          ? [{ type: 'text', text: b.texto }]
          : b.tipo === 'uso'
            ? [{ type: 'tool_use', id: b.id, name: b.nome, input: b.entrada }]
            : [],
      ),
    };
  }
  return {
    role: 'user',
    content: m.blocos.flatMap((b): Anthropic.Beta.BetaContentBlockParam[] =>
      b.tipo === 'texto'
        ? [{ type: 'text', text: b.texto }]
        : b.tipo === 'resultado'
          ? [{ type: 'tool_result', tool_use_id: b.id, content: b.conteudo, is_error: b.erro === true }]
          : [],
    ),
  };
}

function traduzirErro(e: unknown): ErroProvedor {
  if (e instanceof ErroProvedor) return e;
  if (e instanceof Anthropic.APIUserAbortError) return new ErroProvedor('Pedido cancelado.', 'cancelado');
  if (e instanceof Anthropic.AuthenticationError) {
    return new ErroProvedor('A chave da API da Anthropic foi recusada. Confira a chave nas configurações do agente.', 'chave');
  }
  if (e instanceof Anthropic.PermissionDeniedError) {
    return new ErroProvedor(`A chave não tem permissão para este pedido: ${e.message}`, 'chave');
  }
  if (e instanceof Anthropic.NotFoundError) return new ErroProvedor(`Modelo não encontrado na API: ${e.message}`);
  if (e instanceof Anthropic.RateLimitError) {
    return new ErroProvedor('Limite de uso da API atingido. Aguarde um pouco e tente de novo.', 'limite');
  }
  if (e instanceof Anthropic.APIConnectionError) {
    return new ErroProvedor('Não foi possível falar com a API da Anthropic. Verifique a conexão com a internet.', 'rede');
  }
  if (e instanceof Anthropic.APIError) return new ErroProvedor(`Erro ${e.status ?? ''} da API da Anthropic: ${e.message}`);
  return new ErroProvedor(e instanceof Error ? e.message : String(e));
}

export function criarClaude(opcoes: OpcoesClaude): Provedor {
  const modelo = opcoes.modelo ?? MODELO_CLAUDE_PADRAO;
  const cliente = new Anthropic({ apiKey: opcoes.chave, baseURL: opcoes.urlBase ?? 'https://api.anthropic.com' });
  const comRecuo = COM_RECUO.test(modelo);

  return {
    nome: 'claude',
    modelo,
    async conversar(pedido: Pedido): Promise<RespostaModelo> {
      const corpo: Parameters<Anthropic["beta"]["messages"]["stream"]>[0] = {
        model: modelo,
        max_tokens: opcoes.maxTokens ?? 64000,
        system: pedido.sistema,
        // o historico cresce a cada ferramenta: o prefixo ja enviado sai do cache
        cache_control: { type: 'ephemeral' },
        thinking: { type: 'adaptive' },
        output_config: { effort: opcoes.esforco ?? 'medium' },
        messages: pedido.mensagens.map(paraApi),
        tools: pedido.ferramentas.map(
          (f): Anthropic.Beta.BetaTool => ({
            name: f.nome,
            description: f.descricao,
            input_schema: { ...f.esquema },
            // fontes inteiros chegam como entrada de ferramenta: envia a medida que sao gerados
            eager_input_streaming: true,
          }),
        ),
        // se o modelo recusar por politica, a propria API repete o pedido em outro modelo
        ...(comRecuo ? { betas: [BETA_RECUO], fallbacks: 'default' as const } : {}),
      };

      let falhasDeLeitura = 0;
      for (;;) {
        const fluxo = cliente.beta.messages.stream(corpo, { signal: pedido.sinal });
        if (pedido.aoTexto) fluxo.on('text', pedido.aoTexto);
        let resposta: Anthropic.Beta.BetaMessage;
        try {
          resposta = await fluxo.finalMessage();
        } catch (e) {
          // entrada de ferramenta ilegivel ou conexao caida no meio: repete a vez; erro da API sobe
          if (e instanceof Anthropic.APIError || pedido.sinal?.aborted || falhasDeLeitura++ >= 2) throw traduzirErro(e);
          continue;
        }

        const blocos: Bloco[] = [];
        for (const b of resposta.content) {
          if (b.type === 'text') blocos.push({ tipo: 'texto', texto: b.text });
          else if (b.type === 'tool_use') blocos.push({ tipo: 'uso', id: b.id, nome: b.name, entrada: b.input });
        }
        return {
          mensagem: { papel: 'agente', blocos, bruto: resposta.content },
          fim: FIM[resposta.stop_reason ?? 'end_turn'] ?? 'fim',
          uso: {
            entrada:
              resposta.usage.input_tokens +
              (resposta.usage.cache_read_input_tokens ?? 0) +
              (resposta.usage.cache_creation_input_tokens ?? 0),
            saida: resposta.usage.output_tokens,
          },
        };
      }
    },
  };
}
