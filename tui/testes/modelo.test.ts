/**
 * Laço com o Claude, com a API simulada (SSE falso): confere o formato do
 * pedido, a execução das ferramentas e o filtro de saída no streaming.
 */
import { describe, it, expect } from "vitest";
import Anthropic from "@anthropic-ai/sdk";
import { Repositorio } from "../src/armazenamento/repositorio.js";
import { Consulta, type EventoSaida } from "../src/consulta/orquestrador.js";

function sse(eventos: Array<Record<string, unknown>>): string {
  return eventos.map((e) => `event: ${e.type}\ndata: ${JSON.stringify(e)}\n\n`).join("");
}

const inicio = (id: string) => ({
  type: "message_start",
  message: { id, type: "message", role: "assistant", model: "claude-opus-5-5", content: [], stop_reason: null, stop_sequence: null, usage: { input_tokens: 10, output_tokens: 0 } },
});

function respostaTexto(id: string, pedacos: string[]) {
  return sse([
    inicio(id),
    { type: "content_block_start", index: 0, content_block: { type: "text", text: "" } },
    ...pedacos.map((t) => ({ type: "content_block_delta", index: 0, delta: { type: "text_delta", text: t } })),
    { type: "content_block_stop", index: 0 },
    { type: "message_delta", delta: { stop_reason: "end_turn", stop_sequence: null }, usage: { output_tokens: 5 } },
    { type: "message_stop" },
  ]);
}

function respostaFerramenta(id: string, texto: string, nome: string, entrada: object) {
  return sse([
    inicio(id),
    { type: "content_block_start", index: 0, content_block: { type: "text", text: "" } },
    { type: "content_block_delta", index: 0, delta: { type: "text_delta", text: texto } },
    { type: "content_block_stop", index: 0 },
    { type: "content_block_start", index: 1, content_block: { type: "tool_use", id: "toolu_1", name: nome, input: {} } },
    { type: "content_block_delta", index: 1, delta: { type: "input_json_delta", partial_json: JSON.stringify(entrada) } },
    { type: "content_block_stop", index: 1 },
    { type: "message_delta", delta: { stop_reason: "tool_use", stop_sequence: null }, usage: { output_tokens: 5 } },
    { type: "message_stop" },
  ]);
}

describe("Laço do modelo (API simulada)", () => {
  it("chama ferramenta, devolve resultado e filtra a fala", async () => {
    const pedidos: Array<{ corpo: Record<string, unknown>; cabecalhos: Headers }> = [];
    const respostas = [
      respostaFerramenta("msg_1", "Oi, Ana! Vamos brincar.", "buscar_atividade", { foco: "linguagem" }),
      respostaTexto("msg_2", ["Muito bem! Isso está err", "ado, olha como eu faço. ", "Agora você."]),
    ];
    const fetchFalso: typeof fetch = async (_url, init) => {
      pedidos.push({ corpo: JSON.parse(String(init?.body)), cabecalhos: new Headers(init?.headers) });
      return new Response(respostas.shift()!, { status: 200, headers: { "content-type": "text/event-stream" } });
    };
    const cliente = new Anthropic({ apiKey: "teste", fetch: fetchFalso, maxRetries: 0 });

    const repo = new Repositorio();
    const c = repo.criarCrianca({ apelido: "Ana", nascimento: "2014-03", falar: "geral", linguasDaCasa: [] });
    const cu = repo.criarCuidador({ criancaId: c.id, nome: "Maria", relacao: "mãe" });
    repo.registrarConsentimento({ criancaId: c.id, cuidadorId: cu.id, tipo: "uso_do_servico", concedido: true, textoLido: "", respostaTranscrita: "sim" });
    repo.registrarConsentimento({ criancaId: c.id, cuidadorId: cu.id, tipo: "assentimento_do_jovem", concedido: true, textoLido: "x", respostaTranscrita: "topo" });
    const eventos: EventoSaida[] = [];
    const consulta = new Consulta({ repo, criancaId: c.id, cliente, emitir: (e) => eventos.push(e), agora: () => new Date("2026-12-20T13:00:00Z") });

    consulta.abrir(true);
    consulta.preparacaoOk();
    await consulta.responderPergunta("engasgoOuTosseAoComer", false);
    await consulta.responderPergunta("perdeuHabilidade", false);
    await consulta.responderPergunta("sofrimentoIntensoOuViolencia", false);

    expect(pedidos).toHaveLength(2);
    const p1 = pedidos[0]!;
    expect(p1.corpo.model).toBe("claude-opus-5-5");
    expect(p1.corpo.fallbacks).toBe("default");
    expect(p1.cabecalhos.get("anthropic-beta")).toContain("server-side-fallback-2026-07-01");
    expect(p1.corpo.stream).toBe(true);
    const msgs = p1.corpo.messages as Array<{ role: string }>;
    expect(msgs.map((m) => m.role)).toEqual(["user", "system"]);
    const tools = p1.corpo.tools as Array<{ name: string; input_schema: object; eager_input_streaming: boolean }>;
    expect(tools.map((t) => t.name)).toContain("registrar_tentativa");
    expect(tools.every((t) => t.eager_input_streaming)).toBe(true);

    // segundo pedido leva o tool_result
    const msgs2 = pedidos[1]!.corpo.messages as Array<{ role: string; content: unknown }>;
    expect(msgs2.map((m) => m.role)).toEqual(["user", "system", "assistant", "user"]);
    expect(JSON.stringify(msgs2[3]!.content)).toContain("tool_result");

    const falas = eventos.filter((e): e is Extract<EventoSaida, { tipo: "fala" }> => e.tipo === "fala" && e.origem === "tui").map((e) => e.texto);
    expect(falas[0]).toBe("Oi, Ana!");
    expect(falas.join(" ")).not.toMatch(/errad/);
    expect(falas).toContain("Muito bem!");
    expect(falas).toContain("Agora você.");
  });
});
