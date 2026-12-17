// Acesso aos dados. Dois modos:
//  • API ao vivo (FastAPI) – padrão;
//  • ESTÁTICO (VITE_ESTATICO=1): lê o "retrato" exportado em snapshot/*.json, para apresentar
//    por link, sem servidor. Ações (ligar módulo, criar plano) ficam guardadas no navegador.

export const ESTATICO = import.meta.env.VITE_ESTATICO === '1'

export type Fonte = { tipo: string; orgao: string; arquivo: string; data_extracao: string; hash?: string | null; observacao?: string }
export type Ponto = { periodo: string; valor: number | string | null; parcial?: boolean; numerador?: number; denominador?: number; observacao?: string }
export type Indicador = {
  codigo: string; nome: string; dimensao: string; modulo: string; unidade: string
  atual: Ponto; serie: Ponto[]; variacao_pct: number | null
  meta: { valor: number | number[] | null; origem?: string; situacao?: string }
  polaridade: string; semaforo: 'verde' | 'amarelo' | 'vermelho' | 'cinza'
  explicacao: string; formula: string; fonte: Fonte; ficha: string; detalhe?: any
}
export type Opcao = { titulo: string; custo: string; prazo: string; efeito: string }
export type Alerta = {
  codigo: string; titulo: string; descricao: string; prioridade: 1 | 2 | 3; modulos: string[]; cruzamento: string
  territorio: string; real: boolean; tem_demo?: boolean; fontes_cruzadas: string[]
  recomendacao: { situacao: string; se_nada_for_feito: string; opcoes: Opcao[]; recomendada: number; fontes: Fonte[] }
}
export type Usuario = { login: string; nome: string; perfil: string; equipe_ine?: string | null }

// Armazenamento local tolerante: em navegadores/quadros que bloqueiam localStorage, guarda em memória.
const memoria = new Map<string, string>()
const armazem = {
  getItem: (k: string) => { try { return localStorage.getItem(k) } catch { return memoria.get(k) ?? null } },
  setItem: (k: string, v: string) => { try { localStorage.setItem(k, v) } catch { memoria.set(k, v) } },
  removeItem: (k: string) => { try { localStorage.removeItem(k) } catch { memoria.delete(k) } },
}

const CHAVE_TOKEN = 'siis.token'
const CHAVE_USUARIO = 'siis.usuario'
const CHAVE_LOCAL = 'siis.estatico'

export function sessao(): Usuario | null {
  const u = armazem.getItem(CHAVE_USUARIO)
  return u ? JSON.parse(u) : null
}

export function sair() {
  armazem.removeItem(CHAVE_TOKEN)
  armazem.removeItem(CHAVE_USUARIO)
}

// ---------------------------------------------------------------- modo estático
type Local = { desligados: string[]; planos: any[]; decisoes: any[]; situacoes?: Record<string, string> }
function local(): Local {
  return JSON.parse(armazem.getItem(CHAVE_LOCAL) || '{"desligados":[],"planos":[],"decisoes":[]}')
}
function salvarLocal(l: Local) {
  armazem.setItem(CHAVE_LOCAL, JSON.stringify(l))
}

function chaveSnapshot(caminho: string, perfil: string) {
  const [base] = caminho.split('?')
  const nominal = base.startsWith('/cuidado/') || base === '/qualidade' || base === '/territorio'
  const sufixo = nominal ? (perfil === 'conselho' ? '__conselho' : perfil === 'equipe' ? '__equipe' : '') : ''
  return 'snapshot/' + base.replace(/^\//, '').replace(/\//g, '__').replace('.docx', '') + sufixo + '.json'
}

function filtrarEstatico(caminho: string, dados: any): any {
  const off = new Set(local().desligados)
  if (!off.size) return dados
  const ativo = (mods: string[]) => mods.every((m) => !off.has(m))
  if (caminho === '/meta') {
    const ativos = dados.ativos.filter((m: string) => !off.has(m))
    const telasPorModulo: Record<string, string[]> = { M1: ['vigilancia'], M4: ['pessoas'], M5: ['custos'], M2: ['financiamento'], M3: ['farmacia'], M6: ['planejamento'], M7: ['regulacao'], M8: ['sala'], M9: ['compras'] }
    const telas = dados.telas.filter((t: string) => !Object.entries(telasPorModulo).some(([m, ts]) => off.has(m) && ts.includes(t)))
    return { ...dados, ativos, telas }
  }
  if (caminho === '/modulos') return dados.map((m: any) => ({ ...m, ativo: m.ativo && !off.has(m.codigo) }))
  if (caminho === '/alertas') return dados.filter((a: Alerta) => ativo(a.modulos))
  if (caminho === '/indicadores') return dados.filter((i: Indicador) => !off.has(i.modulo))
  if (caminho === '/relatorios') return dados.filter((r: any) => ativo(r.modulos))
  if (caminho === '/painel') {
    const al = dados.alertas.filter((a: Alerta) => ativo(a.modulos))
    return { ...dados, cartoes: dados.cartoes.filter((c: any) => !off.has(c.modulo)), alertas: al }
  }
  return dados
}

async function getEstatico(caminho: string): Promise<any> {
  const base = caminho.split('?')[0]
  const mod = base.match(/^\/m\/(m\d)\//)
  if (mod && local().desligados.includes(mod[1].toUpperCase())) throw new ErroApi(403, 'Módulo não contratado')
  const u = sessao()
  const r = await fetch(chaveSnapshot(caminho, u?.perfil || 'gestor'))
  if (!r.ok) throw new ErroApi(r.status, 'Dado não disponível nesta versão de apresentação.')
  let dados = await r.json()
  if (base === '/meta' && u) dados = { ...dados, usuario: { sub: u.login, perfil: u.perfil, nome: u.nome, equipe: u.equipe_ine }, nominal: !['conselho', 'farmacia', 'planejamento', 'admin_ti'].includes(u.perfil) }
  const sit = local().situacoes || {}
  const aplicar = (ps: any[]) => ps.map((p) => (sit[p.id] ? { ...p, situacao: sit[p.id] } : p))
  if (base === '/planos') dados = aplicar([...local().planos, ...dados])
  if (base === '/m/m8/sala') dados = { ...dados, decisoes: [...local().decisoes, ...dados.decisoes], planos: aplicar([...local().planos, ...dados.planos]) }
  return filtrarEstatico(base, dados)
}

async function enviarEstatico(caminho: string, corpo: any): Promise<any> {
  const l = local()
  if (caminho === '/auth/entrar') {
    const usuarios: any[] = await (await fetch('snapshot/usuarios-demo.json')).json()
    const u = usuarios.find((x) => x.login === corpo.login)
    if (!u || corpo.senha !== 'demo') throw new ErroApi(401, 'Usuário ou senha incorretos. Na demonstração, a senha é demo.')
    return { token: 'estatico', usuario: { ...u, equipe_ine: u.login === 'equipe1' ? '0000033774' : u.login === 'equipe2' ? '0000033782' : null } }
  }
  const m = caminho.match(/^\/modulos\/(\w+)$/)
  if (m) {
    const cod = m[1].toUpperCase()
    const s = new Set(l.desligados)
    if (corpo.ativo) {
      s.delete(cod)
    } else s.add(cod)
    l.desligados = [...s]
    salvarLocal(l)
    return { ok: true }
  }
  if (caminho === '/planos') {
    l.planos.unshift({ ...corpo, id: Date.now(), situacao: 'a iniciar', criado_em: new Date().toISOString().slice(0, 10), vencido: false, local: true })
    salvarLocal(l)
    return { ok: true }
  }
  const pl = caminho.match(/^\/planos\/(\d+)$/)
  if (pl) {
    l.situacoes = { ...(l.situacoes || {}), [pl[1]]: corpo.situacao }
    salvarLocal(l)
    return { ok: true }
  }
  if (caminho === '/m/m8/decisoes') {
    l.decisoes.unshift({ ...corpo, id: Date.now(), data: new Date().toISOString().slice(0, 10) })
    salvarLocal(l)
    return { ok: true }
  }
  return { ok: true }
}

// ---------------------------------------------------------------- API
export class ErroApi extends Error {
  status: number
  constructor(status: number, msg: string) {
    super(msg)
    this.status = status
  }
}

export async function get<T = any>(caminho: string): Promise<T> {
  if (ESTATICO) return getEstatico(caminho)
  const r = await fetch('/api' + caminho, { headers: { Authorization: 'Bearer ' + (armazem.getItem(CHAVE_TOKEN) || '') } })
  if (r.status === 401) {
    sair()
    location.hash = '#/entrar'
  }
  if (!r.ok) throw new ErroApi(r.status, (await r.json().catch(() => ({}))).detail || 'Não foi possível carregar. Verifique a conexão e tente de novo.')
  return r.json()
}

export async function enviar<T = any>(caminho: string, corpo: any, metodo = 'POST'): Promise<T> {
  if (ESTATICO) return enviarEstatico(caminho, corpo)
  const r = await fetch('/api' + caminho, {
    method: metodo,
    headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + (armazem.getItem(CHAVE_TOKEN) || '') },
    body: JSON.stringify(corpo),
  })
  if (!r.ok) throw new ErroApi(r.status, (await r.json().catch(() => ({}))).detail || 'Não foi possível salvar. Tente de novo.')
  return r.json()
}

// Envia um arquivo cru (sem multipart) para a importação assistida.
export async function enviarArquivo<T = any>(caminho: string, dados?: Uint8Array): Promise<T> {
  const r = await fetch('/api' + caminho, {
    method: 'POST',
    headers: { 'Content-Type': 'application/octet-stream', Authorization: 'Bearer ' + (armazem.getItem(CHAVE_TOKEN) || '') },
    body: dados as BodyInit | undefined,
  })
  if (!r.ok) throw new ErroApi(r.status, (await r.json().catch(() => ({}))).detail || 'Não foi possível enviar o arquivo. Tente de novo.')
  return r.json()
}

export async function baixarBytes(caminho: string): Promise<Uint8Array> {
  const r = await fetch('/api' + caminho, { headers: { Authorization: 'Bearer ' + (armazem.getItem(CHAVE_TOKEN) || '') } })
  if (!r.ok) throw new ErroApi(r.status, 'Exemplo não encontrado.')
  return new Uint8Array(await r.arrayBuffer())
}

export async function entrar(login: string, senha: string): Promise<Usuario> {
  const r = await enviar<{ token: string; usuario: Usuario }>('/auth/entrar', { login, senha })
  armazem.setItem(CHAVE_TOKEN, r.token)
  armazem.setItem(CHAVE_USUARIO, JSON.stringify(r.usuario))
  return r.usuario
}

export async function baixar(caminho: string, nome: string) {
  if (ESTATICO) throw new ErroApi(0, 'Nesta versão de apresentação por link o navegador não permite baixar arquivos. No sistema instalado, este documento sai em Word, pronto para revisar.')
  const url = ESTATICO ? 'snapshot/' + caminho.replace(/^\//, '').replace(/\//g, '__') : '/api' + caminho
  const r = await fetch(url, ESTATICO ? {} : { headers: { Authorization: 'Bearer ' + (armazem.getItem(CHAVE_TOKEN) || '') } })
  if (!r.ok) throw new ErroApi(r.status, (await r.json().catch(() => ({}))).detail || 'Não foi possível gerar o arquivo.')
  const blob = await r.blob()
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = nome
  a.click()
  URL.revokeObjectURL(a.href)
}

// ---------------------------------------------------------------- formatação (Intl, pt-BR)
const nf = (c = 0) => new Intl.NumberFormat('pt-BR', { minimumFractionDigits: c, maximumFractionDigits: c })
export const fmt = (v: any, casas = 0) => (v === null || v === undefined || v === '' ? '–' : typeof v === 'number' ? nf(casas).format(v) : String(v))
export const moeda = (v: number | null | undefined, compacto = false) =>
  v === null || v === undefined ? '–' : new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL', notation: compacto ? 'compact' : 'standard', maximumFractionDigits: compacto ? 1 : 2 }).format(v)
export const data = (iso?: string | null) => (iso ? new Intl.DateTimeFormat('pt-BR', { timeZone: 'UTC' }).format(new Date(iso.length === 7 ? iso + '-01' : iso)) : '–')
export const competencia = (p: string) => {
  if (/^\d{4}-\d{2}$/.test(p)) return new Intl.DateTimeFormat('pt-BR', { month: 'short', year: '2-digit', timeZone: 'UTC' }).format(new Date(p + '-01')).replace('. de ', '/').replace(' de ', '/')
  return p.replace('-Q', ' Q')
}

export function valorIndicador(i: Indicador) {
  const v = i.atual.valor
  if (typeof v === 'string') return v.charAt(0) + v.slice(1).toLowerCase()
  if (v === null) return '–'
  if (i.unidade === 'R$') return moeda(v, true)
  if (i.unidade === '%') return fmt(v, v < 100 && !Number.isInteger(v) ? 1 : 0) + '%'
  return fmt(v, Number.isInteger(v) ? 0 : 1)
}
