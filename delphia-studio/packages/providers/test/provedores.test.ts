import http from 'node:http';
import type { AddressInfo } from 'node:net';
import { afterEach, describe, expect, it } from 'vitest';
import { criarClaude, criarOllama, ErroProvedor, type DescricaoFerramenta, type Mensagem } from '../src';

// Os dois adaptadores contra servidores HTTP locais que imitam o formato de cada API.
// Confere o que a IDE envia e como a resposta em fluxo vira blocos de texto e de ferramenta.

const FERRAMENTA: DescricaoFerramenta = {
  nome: 'ler_unit',
  descricao: 'Lê um arquivo',
  esquema: { type: 'object', properties: { arquivo: { type: 'string' } }, required: ['arquivo'], additionalProperties: false },
};

interface Recebido {
  url: string;
  cabecalhos: http.IncomingHttpHeaders;
  corpo: Record<string, unknown>;
}

let servidor: http.Server | null = null;

async function subir(responder: (res: http.ServerResponse, pedido: Recebido) => void): Promise<{ url: string; recebidos: Recebido[] }> {
  const recebidos: Recebido[] = [];
  servidor = http.createServer((req, res) => {
    let texto = '';
    req.on('data', (d) => (texto += d));
    req.on('end', () => {
      const pedido = { url: req.url ?? '', cabecalhos: req.headers, corpo: JSON.parse(texto || '{}') as Record<string, unknown> };
      recebidos.push(pedido);
      responder(res, pedido);
    });
  });
  await new Promise<void>((ok) => servidor!.listen(0, '127.0.0.1', ok));
  return { url: `http://127.0.0.1:${(servidor.address() as AddressInfo).port}`, recebidos };
}

afterEach(async () => {
  await new Promise((ok) => (servidor ? servidor.close(ok) : ok(null)));
  servidor = null;
});

const CONVERSA: Mensagem[] = [
  { papel: 'pessoa', blocos: [{ tipo: 'texto', texto: 'Leia a unit.' }] },
  { papel: 'agente', blocos: [{ tipo: 'texto', texto: 'Vou ler.' }, { tipo: 'uso', id: 'u1', nome: 'ler_unit', entrada: { arquivo: 'a.pas' } }] },
  { papel: 'pessoa', blocos: [{ tipo: 'resultado', id: 'u1', nome: 'ler_unit', conteudo: '1 | unit a;' }] },
];

describe('Ollama', () => {
  it('envia sistema, histórico e ferramentas; lê texto e chamadas em fluxo', async () => {
    const { url, recebidos } = await subir((res) => {
      res.writeHead(200, { 'content-type': 'application/x-ndjson' });
      res.write(JSON.stringify({ message: { role: 'assistant', content: 'Abrindo ' }, done: false }) + '\n');
      // um pedaco JSON partido em dois pacotes
      const segundo = JSON.stringify({ message: { role: 'assistant', content: 'a unit.' }, done: false }) + '\n';
      res.write(segundo.slice(0, 20));
      res.write(segundo.slice(20));
      res.write(JSON.stringify({ message: { role: 'assistant', content: '', tool_calls: [{ function: { name: 'ler_unit', arguments: { arquivo: 'b.pas' } } }] }, done: false }) + '\n');
      res.end(JSON.stringify({ message: { role: 'assistant', content: '' }, done: true, done_reason: 'stop', prompt_eval_count: 120, eval_count: 30 }) + '\n');
    });
    const trechos: string[] = [];
    const provedor = criarOllama({ url, modelo: 'qwen2.5-coder' });
    const r = await provedor.conversar({ sistema: 'Você é o agente.', mensagens: CONVERSA, ferramentas: [FERRAMENTA], aoTexto: (t) => trechos.push(t) });

    expect(recebidos[0]!.url).toBe('/api/chat');
    const corpo = recebidos[0]!.corpo as { model: string; stream: boolean; messages: Array<Record<string, unknown>>; tools: Array<{ function: { name: string; parameters: unknown } }> };
    expect(corpo.model).toBe('qwen2.5-coder');
    expect(corpo.stream).toBe(true);
    expect(corpo.messages.map((m) => m.role)).toEqual(['system', 'user', 'assistant', 'tool']);
    expect(corpo.messages[2]!.tool_calls).toEqual([{ function: { name: 'ler_unit', arguments: { arquivo: 'a.pas' } } }]);
    expect(corpo.messages[3]).toMatchObject({ role: 'tool', content: '1 | unit a;', tool_name: 'ler_unit' });
    expect(corpo.tools[0]!.function).toMatchObject({ name: 'ler_unit', parameters: FERRAMENTA.esquema });

    expect(trechos).toEqual(['Abrindo ', 'a unit.']);
    expect(r.fim).toBe('ferramentas');
    expect(r.mensagem.blocos).toEqual([
      { tipo: 'texto', texto: 'Abrindo a unit.' },
      { tipo: 'uso', id: 'ollama-1', nome: 'ler_unit', entrada: { arquivo: 'b.pas' } },
    ]);
    expect(r.uso).toEqual({ entrada: 120, saida: 30 });
  });

  it('explica modelo ausente e servidor fora do ar', async () => {
    const { url } = await subir((res) => {
      res.writeHead(404, { 'content-type': 'application/json' });
      res.end(JSON.stringify({ error: 'model "deepseek-coder" not found' }));
    });
    const pedido = { sistema: '', mensagens: CONVERSA.slice(0, 1), ferramentas: [] };
    await expect(criarOllama({ url, modelo: 'deepseek-coder' }).conversar(pedido)).rejects.toThrow('ollama pull deepseek-coder');
    const fora = criarOllama({ url: 'http://127.0.0.1:9' }).conversar(pedido);
    await expect(fora).rejects.toBeInstanceOf(ErroProvedor);
    await expect(fora).rejects.toMatchObject({ especie: 'rede' });
  });
});

/** Resposta em fluxo no formato de eventos da API de mensagens. */
function sse(res: http.ServerResponse, eventos: Array<Record<string, unknown>>): void {
  res.writeHead(200, { 'content-type': 'text/event-stream' });
  for (const e of eventos) res.write(`event: ${String(e.type)}\ndata: ${JSON.stringify(e)}\n\n`);
  res.end();
}

describe('Claude', () => {
  it('envia o pedido com ferramentas e devolve texto e chamadas', async () => {
    const { url, recebidos } = await subir((res) =>
      sse(res, [
        { type: 'message_start', message: { id: 'msg_1', type: 'message', role: 'assistant', model: 'claude-sonnet-5-5', content: [], stop_reason: null, stop_sequence: null, usage: { input_tokens: 50, output_tokens: 1, cache_read_input_tokens: 900, cache_creation_input_tokens: 0 } } },
        { type: 'content_block_start', index: 0, content_block: { type: 'text', text: '' } },
        { type: 'content_block_delta', index: 0, delta: { type: 'text_delta', text: 'Vou ler ' } },
        { type: 'content_block_delta', index: 0, delta: { type: 'text_delta', text: 'a unit.' } },
        { type: 'content_block_stop', index: 0 },
        { type: 'content_block_start', index: 1, content_block: { type: 'tool_use', id: 'toolu_1', name: 'ler_unit', input: {} } },
        { type: 'content_block_delta', index: 1, delta: { type: 'input_json_delta', partial_json: '{"arquivo": "uCli' } },
        { type: 'content_block_delta', index: 1, delta: { type: 'input_json_delta', partial_json: 'ente.pas"}' } },
        { type: 'content_block_stop', index: 1 },
        { type: 'message_delta', delta: { stop_reason: 'tool_use', stop_sequence: null }, usage: { output_tokens: 40 } },
        { type: 'message_stop' },
      ]),
    );
    const trechos: string[] = [];
    const provedor = criarClaude({ chave: 'chave-de-teste', urlBase: url });
    const r = await provedor.conversar({ sistema: 'Você é o agente.', mensagens: CONVERSA, ferramentas: [FERRAMENTA], aoTexto: (t) => trechos.push(t) });

    const pedido = recebidos[0]!;
    expect(pedido.url).toContain('/v1/messages');
    expect(pedido.cabecalhos.authorization).toBe('Bearer chave-de-teste');
    expect(pedido.cabecalhos['anthropic-beta']).toContain('server-side-fallback-2026-07-01');
    const corpo = pedido.corpo as { model: string; stream: boolean; system: string; thinking: unknown; fallbacks: unknown; output_config: unknown; tools: Array<Record<string, unknown>>; messages: Array<{ role: string; content: Array<Record<string, unknown>> }> };
    expect(corpo.model).toBe('claude-sonnet-5-5');
    expect(corpo.stream).toBe(true);
    expect(corpo.system).toBe('Você é o agente.');
    expect(corpo.thinking).toEqual({ type: 'adaptive' });
    expect(corpo.fallbacks).toBe('default');
    expect(corpo.output_config).toEqual({ effort: 'medium' });
    expect(corpo.tools).toEqual([{ name: 'ler_unit', description: 'Lê um arquivo', input_schema: FERRAMENTA.esquema, eager_input_streaming: true }]);
    expect(corpo.messages.map((m) => m.role)).toEqual(['user', 'assistant', 'user']);
    expect(corpo.messages[1]!.content[1]).toEqual({ type: 'tool_use', id: 'u1', name: 'ler_unit', input: { arquivo: 'a.pas' } });
    expect(corpo.messages[2]!.content[0]).toEqual({ type: 'tool_result', tool_use_id: 'u1', content: '1 | unit a;', is_error: false });

    expect(trechos.join('')).toBe('Vou ler a unit.');
    expect(r.fim).toBe('ferramentas');
    expect(r.mensagem.blocos).toEqual([
      { tipo: 'texto', texto: 'Vou ler a unit.' },
      { tipo: 'uso', id: 'toolu_1', nome: 'ler_unit', entrada: { arquivo: 'uCliente.pas' } },
    ]);
    expect(r.uso).toEqual({ entrada: 950, saida: 40 });

    // a resposta volta para a API exatamente como veio, no pedido seguinte
    await provedor.conversar({ sistema: 's', mensagens: [...CONVERSA, r.mensagem], ferramentas: [] }).catch(() => undefined);
    const segundo = recebidos[1]!.corpo as { messages: Array<{ content: unknown }> };
    expect(segundo.messages[3]!.content).toEqual(r.mensagem.bruto);
  });

  it('modelos sem recuo não mandam o parâmetro beta', async () => {
    const { url, recebidos } = await subir((res) =>
      sse(res, [
        { type: 'message_start', message: { id: 'msg_2', type: 'message', role: 'assistant', model: 'claude-haiku-5-5', content: [], stop_reason: null, stop_sequence: null, usage: { input_tokens: 5, output_tokens: 1 } } },
        { type: 'content_block_start', index: 0, content_block: { type: 'text', text: '' } },
        { type: 'content_block_delta', index: 0, delta: { type: 'text_delta', text: 'Oi.' } },
        { type: 'content_block_stop', index: 0 },
        { type: 'message_delta', delta: { stop_reason: 'end_turn', stop_sequence: null }, usage: { output_tokens: 2 } },
        { type: 'message_stop' },
      ]),
    );
    const r = await criarClaude({ chave: 'k', urlBase: url, modelo: 'claude-haiku-5-5' }).conversar({ sistema: 's', mensagens: CONVERSA.slice(0, 1), ferramentas: [] });
    expect(r.fim).toBe('fim');
    expect(recebidos[0]!.corpo.fallbacks).toBeUndefined();
    expect(recebidos[0]!.cabecalhos['anthropic-beta']).toBeUndefined();
  });

  it('chave recusada vira mensagem clara, sem repetir o pedido', async () => {
    const { url, recebidos } = await subir((res) => {
      res.writeHead(401, { 'content-type': 'application/json' });
      res.end(JSON.stringify({ type: 'error', error: { type: 'authentication_error', message: 'invalid x-api-key' } }));
    });
    const falha = criarClaude({ chave: 'errada', urlBase: url }).conversar({ sistema: 's', mensagens: CONVERSA.slice(0, 1), ferramentas: [] });
    await expect(falha).rejects.toMatchObject({ especie: 'chave' });
    await expect(falha).rejects.toThrow('A chave da API da Anthropic foi recusada');
    expect(recebidos).toHaveLength(1);
  });
});
