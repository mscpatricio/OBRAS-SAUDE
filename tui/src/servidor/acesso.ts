/**
 * Senha do site inteiro, para a versão de teste publicada na internet.
 *
 * Com TUI_SENHA_ACESSO, quem não tem o cookie de acesso cai na página
 * /entrar. O cookie guarda um HMAC (não a senha) e vale também para o
 * WebSocket da consulta, que recebe os cookies da mesma origem.
 * Sem a variável, nada muda (uso local).
 */
import { createHmac, timingSafeEqual, randomBytes } from "node:crypto";
import type { IncomingMessage } from "node:http";

export const COOKIE = "tui_acesso";
const VALIDADE_S = 30 * 24 * 3600;
const ERROS_POR_IP_POR_MIN = 10;

export class PortaoDeAcesso {
  private readonly segredo = randomBytes(32);
  private readonly erros = new Map<string, number[]>();
  constructor(private readonly senha: string) {}

  private ficha(): string {
    // muda se a senha mudar; reiniciar o servidor também pede a senha de novo
    return createHmac("sha256", this.segredo).update(`acesso:${this.senha}`).digest("base64url");
  }

  liberado(req: IncomingMessage): boolean {
    const c = (req.headers.cookie ?? "").split(/;\s*/).find((x) => x.startsWith(`${COOKIE}=`));
    if (!c) return false;
    const a = Buffer.from(c.slice(COOKIE.length + 1));
    const b = Buffer.from(this.ficha());
    return a.length === b.length && timingSafeEqual(a, b);
  }

  /** Confere a senha; devolve o cabeçalho Set-Cookie ou o motivo da recusa. */
  entrar(senha: string, ip: string, https: boolean, agora = Date.now()): { cookie: string } | { erro: string } {
    const recentes = (this.erros.get(ip) ?? []).filter((t) => agora - t < 60_000);
    if (recentes.length >= ERROS_POR_IP_POR_MIN) return { erro: "Muitas tentativas. Espere um minuto." };
    const a = Buffer.from(senha);
    const b = Buffer.from(this.senha);
    if (a.length !== b.length || !timingSafeEqual(a, b)) {
      this.erros.set(ip, [...recentes, agora]);
      return { erro: "Senha errada." };
    }
    this.erros.delete(ip);
    return { cookie: `${COOKIE}=${this.ficha()}; Path=/; HttpOnly; SameSite=Lax; Max-Age=${VALIDADE_S}${https ? "; Secure" : ""}` };
  }
}

export function paginaEntrar(erro = "") {
  const esc = (s: string) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!);
  return `<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex"><title>TUÍ — versão de teste</title><link rel="stylesheet" href="/estilo.css">
<style>
.entrar{max-width:24rem;margin:15vh auto 0;padding:1.5rem;display:grid;gap:1rem}
.entrar h1{margin:0;font-size:1.75rem;line-height:1.2}
.entrar p{margin:0;color:var(--color-text-muted);text-wrap:pretty}
.entrar label{display:grid;gap:.375rem;font-weight:600}
.entrar input{font:inherit;min-height:3rem;padding:.5rem .75rem;border:1px solid var(--color-border);border-radius:12px;background:var(--color-surface);color:var(--color-text)}
.entrar button{font:inherit;font-weight:700;min-height:3rem;border:0;border-radius:12px;background:var(--color-accent-solid);color:var(--color-on-accent);cursor:pointer}
.entrar input:focus-visible,.entrar button:focus-visible{outline:3px solid var(--color-accent-solid);outline-offset:2px}
.entrar .erro{color:var(--color-no);font-weight:600}
</style></head>
<body><main><form class="entrar" method="post" action="/entrar">
<h1>TUÍ, versão de teste</h1>
<p>Acesso só para a equipe da pesquisa e famílias voluntárias. Não use com dados reais de jovens.</p>
<label>Senha <input name="senha" type="password" autocomplete="current-password" required autofocus></label>
${erro ? `<p class="erro" role="alert">${esc(erro)}</p>` : ""}
<button type="submit">Entrar</button>
</form></main></body></html>`;
}

/** Faixa fixa no topo das páginas da versão de teste. */
export const FAIXA_TESTE =
  '<p role="note" style="margin:0;padding:.375rem .75rem;background:#fff4e0;color:#7a3e00;font:600 .875rem/1.3 system-ui,sans-serif;text-align:center;text-wrap:balance">Versão de teste. Não use com dados reais de jovens.</p>';
