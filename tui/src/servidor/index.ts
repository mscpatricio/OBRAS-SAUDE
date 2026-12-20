/**
 * Servidor de desenvolvimento: arquivos do aplicativo web + WebSocket da consulta.
 *
 * Neste protótipo, a transcrição (canal A) e a voz (TTS) rodam no navegador
 * (Web Speech API) e chegam aqui como texto. Em produção, entram STT e TTS
 * dedicados e o ouvido clínico (canal B); a interface do WebSocket não muda.
 */
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, normalize, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { WebSocketServer, type WebSocket } from "ws";
import Anthropic from "@anthropic-ai/sdk";
import { z } from "zod";
import { Repositorio } from "../armazenamento/repositorio.js";
import { Consulta, type EventoSaida } from "../consulta/orquestrador.js";
import { Cadastro } from "../consulta/cadastro.js";
import { ErroConsulta } from "../consulta/maquina.js";

const aqui = fileURLToPath(new URL(".", import.meta.url));
const RAIZ_WEB = resolve(aqui, "../../web");
const PORTA = Number(process.env.PORT ?? 8787);
const repo = new Repositorio(process.env.TUI_ARQUIVO_DADOS ?? resolve(aqui, "../../dados/dev.json"));

// Sem credencial, o servidor roda em "modo sem modelo" (roteiro fixo), útil para testar a interface.
const temCredencial = !!(process.env.ANTHROPIC_API_KEY || process.env.ANTHROPIC_AUTH_TOKEN || process.env.TUI_USAR_PERFIL_ANT);
const cliente = temCredencial ? new Anthropic() : null;

const TIPOS: Record<string, string> = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".webmanifest": "application/manifest+json",
  ".svg": "image/svg+xml",
  ".json": "application/json",
};

const servidor = createServer(async (req, res) => {
  const url = new URL(req.url ?? "/", "http://localhost");
  let caminho = url.pathname === "/" ? "/index.html" : url.pathname;
  caminho = normalize(caminho).replace(/^(\.\.[/\\])+/, "");
  const arquivo = join(RAIZ_WEB, caminho);
  if (!arquivo.startsWith(RAIZ_WEB)) {
    res.writeHead(403).end();
    return;
  }
  try {
    const corpo = await readFile(arquivo);
    res.writeHead(200, {
      "content-type": TIPOS[extname(arquivo)] ?? "application/octet-stream",
      "cache-control": "no-cache",
      // câmera e microfone só para a própria origem
      "permissions-policy": "camera=(self), microphone=(self)",
    });
    res.end(corpo);
  } catch {
    res.writeHead(404, { "content-type": "text/plain; charset=utf-8" }).end("Não encontrado");
  }
});

const Mensagem = z.discriminatedUnion("tipo", [
  z.object({ tipo: z.literal("cadastro_comecar") }),
  z.object({ tipo: z.literal("cadastro_resposta"), texto: z.string().max(500) }),
  z.object({ tipo: z.literal("abrir"), criancaId: z.string(), adultoPresente: z.boolean() }),
  z.object({ tipo: z.literal("preparacao_ok") }),
  z.object({ tipo: z.literal("resposta"), campo: z.string(), sim: z.boolean() }),
  z.object({
    tipo: z.literal("fala"),
    falante: z.enum(["adulto", "crianca", "desconhecido"]),
    texto: z.string().max(2000),
    confianca: z.number().min(0).max(1),
  }),
  z.object({ tipo: z.literal("ouvido"), produzido: z.string(), alvo: z.string().optional(), confianca: z.number() }),
  z.object({
    tipo: z.literal("visao"),
    labiosArredondados: z.number().optional(),
    labiosFechados: z.number().optional(),
    aberturaMandibula: z.number().optional(),
    simetria: z.number().optional(),
    linguaVisivel: z.boolean().optional(),
    confianca: z.number(),
    quadroJpegBase64: z.string().max(300_000).optional(),
  }),
]);

const wss = new WebSocketServer({ server: servidor, path: "/ws" });
wss.on("connection", (ws: WebSocket) => {
  const enviar = (e: EventoSaida | Record<string, unknown>) => ws.readyState === ws.OPEN && ws.send(JSON.stringify(e));
  let cadastro: Cadastro | undefined;
  let consulta: Consulta | undefined;
  enviar({ tipo: "ola", modelo: cliente ? "claude" : "sem_modelo" });

  ws.on("message", async (bruto) => {
    let dados: unknown;
    try {
      dados = JSON.parse(String(bruto));
    } catch {
      return;
    }
    const m = Mensagem.safeParse(dados);
    if (!m.success) return enviar({ tipo: "erro", texto: "mensagem inválida" });
    const msg = m.data;
    try {
      switch (msg.tipo) {
        case "cadastro_comecar": {
          cadastro = new Cadastro(repo);
          const r = cadastro.comecar();
          for (const f of r.falas) enviar({ tipo: "fala", texto: f, origem: "roteiro" });
          enviar({ tipo: "cadastro_passo", passo: r.passo });
          break;
        }
        case "cadastro_resposta": {
          if (!cadastro) return;
          const r = cadastro.responder(msg.texto);
          for (const f of r.falas) enviar({ tipo: "fala", texto: f, origem: "roteiro" });
          enviar({ tipo: "cadastro_passo", passo: r.passo, criancaId: r.criancaId, apelido: r.apelido });
          break;
        }
        case "abrir":
          consulta = new Consulta({ repo, criancaId: msg.criancaId, cliente, emitir: enviar });
          consulta.abrir(msg.adultoPresente);
          break;
        case "preparacao_ok":
          consulta?.preparacaoOk();
          break;
        case "resposta":
          await consulta?.responderPergunta(msg.campo, msg.sim);
          break;
        case "fala":
          await consulta?.receberFala(msg);
          break;
        case "ouvido":
          consulta?.receberOuvido(msg);
          break;
        case "visao":
          consulta?.receberVisao(msg);
          break;
      }
    } catch (e) {
      if (e instanceof ErroConsulta) {
        enviar({ tipo: "fala", texto: e.message, origem: "roteiro" });
        enviar({ tipo: "fim", motivo: "interrompida" });
      } else {
        console.error(e);
        enviar({ tipo: "erro", texto: "Não consegui continuar. Verifique a internet e tente de novo." });
      }
    }
  });
});

servidor.listen(PORTA, () => {
  console.log(`TUÍ em http://localhost:${PORTA} (${cliente ? "com Claude" : "modo sem modelo: defina ANTHROPIC_API_KEY ou rode `ant auth login` e TUI_USAR_PERFIL_ANT=1"})`);
});
