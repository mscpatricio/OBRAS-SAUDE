// Entrada da gestão: login, primeiro acesso e navegação entre as telas.
import { html, raw, $, icon, toast, busy, errMsg } from '../lib.js';
import { db, q, state, configured, isOwner, loadBase, loadProducts, onDataChange } from './core.js';
import * as vender from './vender.js';
import * as produtos from './produtos.js';
import * as estoque from './estoque.js';
import * as resumo from './resumo.js';
import * as mais from './mais.js';
import * as gestao from './gestao.js';
import { startRemote, stopCounter } from './leitor.js';

/** Link do QR do balcão (…/admin/#leitor=CÓDIGO): este aparelho vira o leitor. */
function leitorFromHash() {
  const m = location.hash.match(/^#leitor=([A-Za-z0-9-]{8,12})$/);
  if (!m || !state.me) return false;
  history.replaceState(null, '', location.pathname + location.search + '#vender');
  if (!current || current[0] !== 'vender') showTab('vender');
  startRemote(m[1]);
  return true;
}

const app = document.getElementById('app');
const ALL_TABS = [
  ['vender', 'Vender', icon.bag, vender],
  ['produtos', 'Produtos', icon.tag, produtos],
  ['estoque', 'Estoque', icon.box, estoque],
  ['resumo', 'Resumo', icon.chart, resumo],
  ['gestao', 'Gestão', icon.spark, gestao], // só a dona
  ['mais', 'Mais', icon.more, mais],
];
const tabs = () => ALL_TABS.filter(([k]) => k !== 'gestao' || isOwner());
let current = null; let entering = false; let recovering = false;

const logo = html`<img class="auth-logo" src="../img/logo-vertical.svg" alt="Florzinha Cosméticos" width="160" height="160">`;

function screen(body) { current = null; app.className = 'auth'; app.innerHTML = html`<main class="auth-card">${logo}${body}</main>`.s; }

// ---------------------------------------------------------------------
// Entrar / criar conta
// ---------------------------------------------------------------------
function showLogin(mode = 'login', email = '') {
  const signup = mode === 'signup'; const forgot = mode === 'forgot';
  screen(html`
    <h1>${signup ? 'Criar conta' : forgot ? 'Recuperar senha' : 'Entrar na gestão'}</h1>
    <p class="muted">${signup ? 'Use o seu e-mail. No primeiro acesso da loja você vai precisar do código de instalação.' : forgot ? 'Enviaremos um link para você criar uma nova senha.' : 'Vendas, estoque e vitrine da loja.'}</p>
    <form class="stack" novalidate>
      <label class="field"><span>E-mail</span><input name="email" type="email" autocomplete="username" autocapitalize="off" required value="${email}"></label>
      ${forgot ? '' : html`<label class="field"><span>Senha</span><input name="password" type="password" autocomplete="${signup ? 'new-password' : 'current-password'}" required minlength="6"></label>`}
      <button class="btn primary lg block" type="submit">${signup ? 'Criar conta' : forgot ? 'Enviar link' : 'Entrar'}</button>
    </form>
    <div class="auth-links">
      ${signup || forgot ? html`<button class="link-btn" data-go="login">Já tenho conta</button>` : html`<button class="link-btn" data-go="signup">Criar conta</button><button class="link-btn" data-go="forgot">Esqueci a senha</button>`}
    </div>
    <a class="auth-back" href="../">${raw(icon.left)} Ver a vitrine</a>`);
  const form = $('form', app); const f = form.elements;
  app.querySelectorAll('[data-go]').forEach((b) => b.addEventListener('click', () => showLogin(b.dataset.go, f.email.value)));
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    busy($('button[type=submit]', form), async () => {
      const mail = f.email.value.trim();
      if (!/^\S+@\S+\.\S+$/.test(mail)) throw new Error('Informe um e-mail válido.');
      if (forgot) {
        await q(db.auth.resetPasswordForEmail(mail, { redirectTo: location.href.split('#')[0] }));
        toast('Se o e-mail tiver conta, o link chega em instantes.', 'ok', 5000); showLogin('login', mail); return;
      }
      if (f.password.value.length < 6) throw new Error('A senha precisa ter pelo menos 6 caracteres.');
      if (signup) {
        const data = await q(db.auth.signUp({ email: mail, password: f.password.value, options: { emailRedirectTo: location.href.split('#')[0] } }));
        if (!data.session) {
          screen(html`<h1>Confirme seu e-mail</h1><p class="muted">Enviamos um link para <b>${mail}</b>. Toque nele e depois volte aqui para entrar.</p>
            <button class="btn primary lg block" data-go>Já confirmei, entrar</button>`);
          $('[data-go]', app).addEventListener('click', () => showLogin('login', mail));
        }
        return; // com sessão, o onAuthStateChange cuida de entrar
      }
      await q(db.auth.signInWithPassword({ email: mail, password: f.password.value }));
    });
  });
}

function showNewPassword() {
  screen(html`<h1>Nova senha</h1><form class="stack"><label class="field"><span>Senha nova</span><input name="password" type="password" autocomplete="new-password" minlength="6" required></label>
    <button class="btn primary lg block" type="submit">Salvar senha</button></form>`);
  const form = $('form', app);
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    busy($('button', form), async () => { await q(db.auth.updateUser({ password: form.elements.password.value })); recovering = false; toast('Senha alterada'); enter(); });
  });
}

function showSetup(email) {
  screen(html`<h1>Primeiro acesso</h1>
    <p class="muted">A loja ainda não tem responsável. Informe o <b>código de instalação</b> para se tornar a dona da gestão.</p>
    <form class="stack" novalidate>
      <label class="field"><span>Seu nome</span><input name="name" maxlength="60" autocomplete="name" required></label>
      <label class="field"><span>Código de instalação</span><input name="code" autocomplete="off" autocapitalize="characters" spellcheck="false" required placeholder="XXXX-XXXX-XXXX"></label>
      <button class="btn primary lg block" type="submit">Ativar a loja</button>
    </form>
    <div class="auth-links"><span class="muted small">${email}</span><button class="link-btn" data-out>Sair</button></div>`);
  const form = $('form', app);
  $('[data-out]', app).addEventListener('click', logout);
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    busy($('button[type=submit]', form), async () => {
      if (!form.elements.name.value.trim() || !form.elements.code.value.trim()) throw new Error('Preencha seu nome e o código.');
      await q(db.rpc('claim_store', { p_code: form.elements.code.value, p_name: form.elements.name.value }));
      toast('Loja ativada. Boas vendas!'); await enter();
    });
  });
}

function showNoAccess(email) {
  screen(html`<h1>Aguardando liberação</h1>
    <p class="muted">A conta <b>${email}</b> ainda não faz parte da equipe. Peça à dona da loja para convidar este e-mail em <b>Mais › Equipe</b> e toque em tentar de novo.</p>
    <button class="btn primary lg block" data-retry>Tentar de novo</button>
    <div class="auth-links"><button class="link-btn" data-out>Sair</button></div>`);
  $('[data-retry]', app).addEventListener('click', (e) => busy(e.currentTarget, enter));
  $('[data-out]', app).addEventListener('click', logout);
}

async function logout() { try { await db.auth.signOut(); } catch { /* segue */ } state.me = null; showLogin(); }

// ---------------------------------------------------------------------
// Aplicativo
// ---------------------------------------------------------------------
function tabFromHash() { const h = location.hash.slice(1); return tabs().some(([k]) => k === h) ? h : 'vender'; }

function showTab(key) {
  const tab = tabs().find(([k]) => k === key) || tabs()[0];
  current = tab;
  app.querySelectorAll('.tabbar a').forEach((a) => a.setAttribute('aria-current', a.dataset.tab === tab[0] ? 'page' : 'false'));
  $('.app-title', app).textContent = tab[1];
  const main = $('.app-main', app); const el = document.createElement('div'); el.className = `view view-${tab[0]}`;
  main.replaceChildren(el); main.scrollTop = 0; window.scrollTo(0, 0);
  tab[3].mount(el, { logout });
}

function showApp() {
  app.className = 'shell';
  app.innerHTML = html`
    <header class="app-head">
      <img class="app-mark" src="../img/selo.svg" alt="" width="30" height="30">
      <h1 class="app-title"></h1>
      <button class="icon-btn" data-sync aria-label="Atualizar dados">${raw(icon.refresh)}</button>
    </header>
    <main class="app-main"></main>
    <nav class="tabbar" aria-label="Seções">${tabs().map(([k, n, ic]) => html`<a href="#${k}" data-tab="${k}">${raw(ic)}<span>${n}</span>${k === 'gestao' ? html`<b class="tab-badge" hidden></b>` : ''}</a>`)}</nav>`.s;
  $('[data-sync]', app).addEventListener('click', (e) => busy(e.currentTarget, async () => { await loadBase(); current?.[3].refresh?.(); toast('Dados atualizados'); }));
  showTab(tabFromHash());
  if (isOwner() && current?.[0] !== 'gestao') gestao.prefetch().catch(() => {}); // selo de alertas
}

async function enter() {
  if (entering) return; entering = true;
  try {
    const r = await q(db.rpc('enter_app'));
    if (r.status === 'equipe') {
      state.me = { role: r.role, name: r.name, email: r.email };
      if (!current) app.innerHTML = '<div class="spinner" style="margin-top:40vh"></div>';
      await loadBase();
      showApp();
      vender.startRemoteCounter();
      leitorFromHash();
    } else if (r.status === 'instalar') showSetup(r.email);
    else if (r.status === 'sem_acesso') showNoAccess(r.email);
    else showLogin();
  } catch (e) {
    console.error(e);
    screen(html`<h1>Não foi possível conectar</h1><p class="muted">${errMsg(e)}</p><button class="btn primary lg block" data-retry>Tentar de novo</button>`);
    $('[data-retry]', app).addEventListener('click', () => enter());
  } finally { entering = false; }
}

async function boot() {
  if (!configured) {
    screen(html`<h1>Quase lá</h1><p class="muted">Falta ligar o site ao banco de dados: preencha <code>js/config.js</code> com o endereço e a chave pública do projeto Supabase (veja o LEIAME).</p>`);
    return;
  }
  db.auth.onAuthStateChange((event, session) => {
    // fora do callback: chamar o cliente aqui dentro pode travar o Supabase
    setTimeout(() => {
      if (event === 'PASSWORD_RECOVERY') { recovering = true; showNewPassword(); return; }
      if (event === 'SIGNED_OUT') { state.me = null; stopCounter(); showLogin(); return; }
      if (event === 'SIGNED_IN' && session && !state.me && !recovering) enter();
    }, 0);
  });
  const { data } = await db.auth.getSession();
  if (data.session) await enter(); else if (!recovering) showLogin();

  window.addEventListener('hashchange', () => { if (leitorFromHash()) return; if (state.me && current && tabFromHash() !== current[0]) showTab(tabFromHash()); });
  // ao voltar para o app (outro aparelho pode ter vendido), recarrega os produtos
  let last = Date.now();
  document.addEventListener('visibilitychange', async () => {
    if (document.visibilityState !== 'visible' || !state.me || Date.now() - last < 60000 || document.querySelector('dialog[open]')) return;
    last = Date.now();
    try { await loadProducts(); current?.[3].refresh?.(); } catch { /* offline */ }
  });
  onDataChange(() => {});
}
boot();
