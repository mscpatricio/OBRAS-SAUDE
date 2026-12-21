/**
 * Servidor de desenvolvimento: arquivos do aplicativo web + WebSocket da consulta.
 *
 * Neste protótipo, a transcrição (canal A) e a voz (TTS) rodam no navegador
 * (Web Speech API) e chegam aqui como texto. Em produção, entram STT e TTS
 * dedicados e o ouvido clínico (canal B); a interface do WebSocket não muda.
 */
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { timingSafeEqual } from "node:crypto";
import { situacao, pacoteDeExportacao, revogarOpcional, apagarTudo } from "../titular/direitos.js";
import { Vinculos, TENTATIVAS_POR_CONEXAO, digitosFalados } from "../titular/vinculo.js";
import { WhisperLocal, ErroDeAudio, MAX_BYTES } from "../voz/transcricao.js";
import { calcularPainel } from "../painel/indicadores.js";
import { filaDaRetaguarda, PedidoDeAcao } from "../retaguarda/fila.js";
import { PortaoDeAcesso, paginaEntrar, FAIXA_TESTE } from "./acesso.js";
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
import { ConsultaDeAvaliacao, precisaDeAvaliacao } from "../avaliacao/sessao.js";
import { SessaoPonto } from "../ponto/sessao.js";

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

/**
 * Painel do gestor: só números agregados, e só com o token do município
 * (TUI_PAINEL_TOKEN). Sem token configurado, o painel fica desligado.
 */
function responderPainel(req: IncomingMessage, url: URL, res: ServerResponse) {
  const token = process.env.TUI_PAINEL_TOKEN;
  const json = (status: number, corpo: unknown) =>
    res.writeHead(status, { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" }).end(JSON.stringify(corpo));
  if (!token) return json(404, { erro: "painel desligado neste servidor" });
  if (!tokenConfere(req, token)) return json(401, { erro: "token inválido" });
  const hoje = new Date().toISOString().slice(0, 10);
  const de = url.searchParams.get("de") ?? new Date(Date.now() - 30 * 86_400_000).toISOString().slice(0, 10);
  const ate = url.searchParams.get("ate") ?? hoje;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(de) || !/^\d{4}-\d{2}-\d{2}$/.test(ate) || de > ate) return json(400, { erro: "período inválido (use AAAA-MM-DD)" });
  return json(200, calcularPainel(repo, { de, ate }));
}

/** Mesmo esquema do painel, com outro token: quem vê nomes e telefones não é quem vê números. */
function tokenConfere(req: IncomingMessage, token: string) {
  const enviado = Buffer.from((req.headers.authorization ?? "").replace(/^Bearer\s+/i, ""));
  const esperado = Buffer.from(token);
  return enviado.length === esperado.length && timingSafeEqual(enviado, esperado);
}

// Retaguarda humana: só existe com TUI_RETAGUARDA_TOKEN. Sem ele, o cadastro nem menciona o aviso à rede.
const TOKEN_RETAGUARDA = process.env.TUI_RETAGUARDA_TOKEN || null;
repo.retaguardaLigada = !!TOKEN_RETAGUARDA;

async function responderRetaguarda(req: IncomingMessage, url: URL, res: ServerResponse) {
  const json = (status: number, corpo: unknown) =>
    res.writeHead(status, { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" }).end(JSON.stringify(corpo));
  if (!TOKEN_RETAGUARDA) return json(404, { erro: "retaguarda desligada neste servidor" });
  if (!tokenConfere(req, TOKEN_RETAGUARDA)) return json(401, { erro: "código inválido" });
  if (url.pathname === "/api/retaguarda" && req.method === "GET") {
    const fila = filaDaRetaguarda(repo);
    repo.auditar({ tipo: "retaguarda_consulta", detalhe: { itens: fila.length } });
    return json(200, { fila });
  }
  if (url.pathname === "/api/retaguarda/acao" && req.method === "POST") {
    let corpo = "";
    for await (const parte of req) {
      corpo += parte;
      if (corpo.length > 4000) return json(413, { erro: "pedido grande demais" });
    }
    let dados: unknown;
    try {
      dados = JSON.parse(corpo);
    } catch {
      return json(400, { erro: "JSON inválido" });
    }
    const p = PedidoDeAcao.safeParse(dados);
    if (!p.success) return json(400, { erro: "pedido inválido" });
    const ok = repo.registrarAcaoDaRetaguarda(p.data.alertaId, p.data.acao, p.data.profissional, p.data.nota || undefined);
    return ok ? json(200, { ok: true }) : json(404, { erro: "alerta não encontrado" });
  }
  return json(405, { erro: "método não permitido" });
}

// Versão de teste na internet: senha no site inteiro e faixa de aviso.
const portao = process.env.TUI_SENHA_ACESSO ? new PortaoDeAcesso(process.env.TUI_SENHA_ACESSO) : null;
const VERSAO_TESTE = !!portao || process.env.TUI_VERSAO_TESTE === "1";
const ipDe = (req: IncomingMessage) => String(req.headers["x-forwarded-for"] ?? "").split(",")[0]!.trim() || req.socket.remoteAddress || "?";
const ehHttps = (req: IncomingMessage) => req.headers["x-forwarded-proto"] === "https";

async function responderEntrar(req: IncomingMessage, res: ServerResponse) {
  const html = (status: number, corpo: string) => res.writeHead(status, { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" }).end(corpo);
  if (req.method !== "POST") return html(200, paginaEntrar());
  let corpo = "";
  for await (const parte of req) {
    corpo += parte;
    if (corpo.length > 1000) return html(413, paginaEntrar("Pedido grande demais."));
  }
  const r = portao!.entrar(new URLSearchParams(corpo).get("senha") ?? "", ipDe(req), ehHttps(req));
  if ("erro" in r) return html(401, paginaEntrar(r.erro));
  res.writeHead(303, { "set-cookie": r.cookie, location: "/" }).end();
}

const servidor = createServer(async (req, res) => {
  const url = new URL(req.url ?? "/", "http://localhost");
  if (url.pathname === "/saude") return res.writeHead(200, { "content-type": "text/plain" }).end("ok");
  if (portao) {
    if (url.pathname === "/entrar") return responderEntrar(req, res);
    // o estilo da página de entrada passa sem senha
    if (url.pathname !== "/estilo.css" && !portao.liberado(req)) {
      if (url.pathname.startsWith("/api/")) return res.writeHead(401, { "content-type": "application/json" }).end('{"erro":"entre com a senha do site"}');
      return res.writeHead(302, { location: "/entrar", "cache-control": "no-store" }).end();
    }
  }
  if (url.pathname === "/api/painel") return responderPainel(req, url, res);
  if (url.pathname.startsWith("/api/retaguarda")) return responderRetaguarda(req, url, res);
  let caminho = url.pathname === "/" ? "/index.html" : url.pathname;
  caminho = normalize(caminho).replace(/^(\.\.[/\\])+/, "");
  const arquivo = join(RAIZ_WEB, caminho);
  if (!arquivo.startsWith(RAIZ_WEB)) {
    res.writeHead(403).end();
    return;
  }
  try {
    let corpo: Buffer | string = await readFile(arquivo);
    if (VERSAO_TESTE && extname(arquivo) === ".html") corpo = corpo.toString("utf8").replace(/<body([^>]*)>/, `<body$1>${FAIXA_TESTE}`);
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
  // avaliação
  z.object({ tipo: z.literal("escolha"), palavra: z.string().max(40) }),
  z.object({ tipo: z.literal("medida"), valor: z.number().finite(), confianca: z.number().min(0).max(1) }),
  z.object({ tipo: z.literal("sem_resposta") }),
  z.object({ tipo: z.literal("fim_amostra") }),
  z.object({ tipo: z.literal("parar_por_hoje") }),
  // fala gravada no celular, transcrita aqui (canal A)
  z.object({ tipo: z.literal("transcrever"), id: z.number().int(), audio: z.string().max(Math.ceil((MAX_BYTES * 4) / 3) + 4) }),
  // segundo aparelho
  z.object({ tipo: z.literal("vinculo_gerar"), criancaId: z.string() }),
  z.object({ tipo: z.literal("vinculo_usar"), codigo: z.string().max(80) }),
  // direitos do titular
  z.object({ tipo: z.literal("dados_situacao"), criancaId: z.string() }),
  z.object({ tipo: z.literal("dados_exportar"), criancaId: z.string() }),
  z.object({ tipo: z.literal("permissao_desligar"), criancaId: z.string(), permissao: z.string().max(40) }),
  z.object({ tipo: z.literal("dados_apagar"), criancaId: z.string(), confirmado: z.literal(true) }),
  // Modo Ponto
  z.object({ tipo: z.literal("ponto_comecar"), criancaId: z.string() }),
  z.object({ tipo: z.literal("ponto_fim") }),
]);

/**
 * Onde a fala vira texto. "servidor" (padrão): Whisper local, nada sai da
 * máquina. "navegador": Web Speech API, que no Chrome manda o áudio ao
 * fornecedor do navegador; só para demonstração, nunca com jovens reais.
 */
const STT = process.env.TUI_STT === "navegador" ? "navegador" : "servidor";
const transcritor = STT === "servidor" ? new WhisperLocal() : undefined;
transcritor?.aquecer().catch((e) => console.error("Whisper não carregou:", e));

/** Prazos de guarda (RIPD §7). Valores provisórios até a decisão do controlador. */
const PRAZOS = {
  auditoriaDias: Number(process.env.TUI_RETENCAO_AUDITORIA_DIAS ?? 90),
  inatividadeDias: process.env.TUI_RETENCAO_INATIVIDADE_DIAS ? Number(process.env.TUI_RETENCAO_INATIVIDADE_DIAS) : undefined,
};
const reter = () => {
  const r = repo.aplicarRetencao(new Date(), PRAZOS);
  if (r.detalhesApagados || r.jovensEliminados) console.log("retenção:", r);
};
reter();
setInterval(reter, 86_400_000).unref();

const vinculos = new Vinculos();

const wss = new WebSocketServer({
  server: servidor,
  path: "/ws",
  // com senha no site, a consulta só abre para quem entrou
  verifyClient: (info: { req: IncomingMessage }) => !portao || portao.liberado(info.req),
});
wss.on("connection", (ws: WebSocket) => {
  const enviar = (e: EventoSaida | Record<string, unknown>) => ws.readyState === ws.OPEN && ws.send(JSON.stringify(e));
  let cadastro: Cadastro | undefined;
  let chaveEmitida = false;
  let consulta: Consulta | undefined;
  let avaliacao: ConsultaDeAvaliacao | undefined;
  let ponto: SessaoPonto | undefined;
  let transcrevendo = false;
  let tentativasDeVinculo = 0;
  enviar({ tipo: "ola", modelo: cliente ? "claude" : "sem_modelo", stt: STT });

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
    // Todo pedido sobre um jovem exige a chave do aparelho emitida no cadastro.
    if ("criancaId" in msg && !repo.aparelhoAutorizado(msg.criancaId, (dados as { chave?: unknown }).chave)) {
      return enviar({ tipo: "nao_autorizado", texto: "Este celular não tem a chave deste cadastro. Para usar aqui, faça o cadastro de novo neste aparelho." });
    }
    try {
      switch (msg.tipo) {
        case "transcrever": {
          if (!transcritor) return enviar({ tipo: "transcricao", id: msg.id, erro: "transcrição no servidor desligada" });
          if (transcrevendo) return enviar({ tipo: "transcricao", id: msg.id, erro: "ainda transcrevendo a fala anterior" });
          transcrevendo = true;
          try {
            const r = await transcritor.transcrever(Buffer.from(msg.audio, "base64"));
            consulta?.registrarTranscricao(r.ms);
            enviar({ tipo: "transcricao", id: msg.id, texto: r.texto, confianca: r.confianca });
          } catch (e) {
            if (!(e instanceof ErroDeAudio)) console.error(e);
            enviar({ tipo: "transcricao", id: msg.id, erro: "não consegui ouvir" });
          } finally {
            transcrevendo = false;
          }
          break;
        }
        case "vinculo_gerar": {
          const codigo = vinculos.emitir(msg.criancaId);
          repo.auditar({ criancaId: msg.criancaId, tipo: "vinculo_codigo_emitido", detalhe: {} });
          enviar({ tipo: "vinculo_codigo", codigo, minutos: 10 });
          break;
        }
        case "vinculo_usar": {
          if (++tentativasDeVinculo > TENTATIVAS_POR_CONEXAO) {
            return enviar({ tipo: "vinculo_erro", texto: "Muitas tentativas. Feche e abra o aplicativo, e peça um código novo." });
          }
          const r = vinculos.resgatar(digitosFalados(msg.codigo));
          const c = "criancaId" in r ? repo.crianca(r.criancaId) : undefined;
          if (!c) {
            const texto = "erro" in r && r.erro === "bloqueado" ? "Muitas tentativas agora. Espere um minuto e tente de novo." : "Esse código não serve. Confira os 6 números ou peça um código novo no outro celular.";
            return enviar({ tipo: "vinculo_erro", texto });
          }
          const chave = repo.emitirChaveDeAparelho(c.id);
          repo.auditar({ criancaId: c.id, tipo: "segundo_aparelho_vinculado", detalhe: {} });
          enviar({ tipo: "vinculo_ok", criancaId: c.id, apelido: c.apelido, chave });
          break;
        }
        case "cadastro_comecar": {
          cadastro = new Cadastro(repo);
          chaveEmitida = false;
          const r = cadastro.comecar();
          for (const f of r.falas) enviar({ tipo: "fala", texto: f, origem: "roteiro" });
          enviar({ tipo: "cadastro_passo", passo: r.passo });
          break;
        }
        case "cadastro_resposta": {
          if (!cadastro) return;
          const r = cadastro.responder(msg.texto);
          for (const f of r.falas) enviar({ tipo: "fala", texto: f, origem: "roteiro" });
          // a chave sai uma vez, junto com o identificador, e só fica no aparelho
          const chave = r.criancaId && !chaveEmitida ? repo.emitirChaveDeAparelho(r.criancaId) : undefined;
          if (chave) chaveEmitida = true;
          enviar({ tipo: "cadastro_passo", passo: r.passo, criancaId: r.criancaId, apelido: r.apelido, chave });
          break;
        }
        case "abrir":
          consulta = avaliacao = undefined;
          ponto?.encerrar();
          ponto = undefined;
          if (precisaDeAvaliacao(repo, msg.criancaId)) {
            // sem plano: os três primeiros dias são de avaliação (roteiro fixo, sem modelo)
            avaliacao = new ConsultaDeAvaliacao({ repo, criancaId: msg.criancaId, emitir: enviar });
            enviar({ tipo: "modo", modo: "avaliacao" });
            avaliacao.abrir(msg.adultoPresente);
          } else {
            consulta = new Consulta({ repo, criancaId: msg.criancaId, cliente, emitir: enviar });
            enviar({ tipo: "modo", modo: "consulta" });
            consulta.abrir(msg.adultoPresente);
          }
          break;
        case "preparacao_ok":
          avaliacao?.preparacaoOk();
          consulta?.preparacaoOk();
          break;
        case "resposta":
          avaliacao?.responderPergunta(msg.campo, msg.sim);
          await consulta?.responderPergunta(msg.campo, msg.sim);
          break;
        case "ponto_comecar":
          consulta = avaliacao = undefined;
          ponto = new SessaoPonto({ repo, criancaId: msg.criancaId, emitir: enviar });
          ponto.abrir();
          break;
        case "ponto_fim":
          ponto?.encerrar();
          ponto = undefined;
          break;
        case "fala":
          if (ponto) return ponto.receberFala(msg);
          avaliacao?.receberFala(msg);
          await consulta?.receberFala(msg);
          break;
        case "ouvido":
          avaliacao?.receberOuvido(msg);
          consulta?.receberOuvido(msg);
          break;
        case "escolha":
          avaliacao?.receberEscolha(msg.palavra);
          break;
        case "medida":
          avaliacao?.receberMedida(msg.valor, msg.confianca);
          break;
        case "sem_resposta":
          avaliacao?.semResposta();
          break;
        case "fim_amostra":
          avaliacao?.fimDaAmostra();
          break;
        case "parar_por_hoje":
          avaliacao?.pararPorHoje();
          break;
        case "visao":
          consulta?.receberVisao(msg);
          break;
        case "dados_situacao": {
          const sit = situacao(repo, msg.criancaId);
          enviar(sit ? { tipo: "dados_situacao", ...sit } : { tipo: "dados_apagados" });
          break;
        }
        case "dados_exportar": {
          const pacote = pacoteDeExportacao(repo, msg.criancaId);
          if (pacote) enviar({ tipo: "dados_exportados", ...pacote });
          break;
        }
        case "permissao_desligar":
          enviar({ tipo: "fala", texto: revogarOpcional(repo, msg.criancaId, msg.permissao), origem: "roteiro" });
          enviar({ tipo: "dados_situacao", ...situacao(repo, msg.criancaId) });
          break;
        case "dados_apagar":
          consulta = avaliacao = undefined;
          ponto?.encerrar();
          ponto = undefined;
          enviar({ tipo: "fala", texto: apagarTudo(repo, msg.criancaId), origem: "roteiro" });
          enviar({ tipo: "dados_apagados" });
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
