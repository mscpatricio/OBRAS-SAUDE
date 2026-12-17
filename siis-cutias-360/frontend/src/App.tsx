import { createContext, lazy, ReactNode, Suspense, useContext, useEffect, useState } from 'react'
import { HashRouter, Navigate, NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { ESTATICO, get, sair, sessao } from './servicos/api'
import Entrar from './paginas/Entrar'
import Painel from './paginas/Painel'

const Territorio = lazy(() => import('./paginas/Territorio'))
const Cuidado = lazy(() => import('./paginas/Cuidado'))
const Vigilancia = lazy(() => import('./paginas/Vigilancia'))
const Financiamento = lazy(() => import('./paginas/Financiamento'))
const Farmacia = lazy(() => import('./paginas/Farmacia'))
const Planejamento = lazy(() => import('./paginas/Planejamento'))
const Regulacao = lazy(() => import('./paginas/Regulacao'))
const Sala = lazy(() => import('./paginas/Sala'))
const Compras = lazy(() => import('./paginas/Compras'))
const Qualidade = lazy(() => import('./paginas/Qualidade'))
const Alertas = lazy(() => import('./paginas/Alertas'))
const Relatorios = lazy(() => import('./paginas/Relatorios'))
const Indicadores = lazy(() => import('./paginas/Indicadores'))
const Modulos = lazy(() => import('./paginas/Modulos'))
const Admin = lazy(() => import('./paginas/Admin'))

export type Meta = {
  municipio: { nome: string; uf: string; area_km2: number; codigo_ibge: number }
  modo_demo: boolean; data_referencia: string; data_extracao: string
  ativos: string[]; telas: string[]; usuario: { sub: string; perfil: string; nome: string; equipe?: string }; nominal: boolean
}
const MetaCtx = createContext<{ meta: Meta | null; recarregar: () => void }>({ meta: null, recarregar: () => {} })
export const useMeta = () => useContext(MetaCtx)

type Item = { to: string; nome: string; tela?: string; perfis?: string[] }
const NAV: { grupo: string; itens: Item[] }[] = [
  { grupo: 'Visão geral', itens: [
    { to: '/', nome: 'Painel 360' }, { to: '/alertas', nome: 'Alertas e planos' }, { to: '/territorio', nome: 'Território' },
    { to: '/cuidado', nome: 'Listas de cuidado' }] },
  { grupo: 'Módulos', itens: [
    { to: '/vigilancia', nome: 'Vigilância', tela: 'vigilancia' }, { to: '/financiamento', nome: 'Financiamento da APS', tela: 'financiamento' },
    { to: '/farmacia', nome: 'Farmácia', tela: 'farmacia' }, { to: '/planejamento', nome: 'Planejamento e contas', tela: 'planejamento' },
    { to: '/regulacao', nome: 'Rede e regulação', tela: 'regulacao' }, { to: '/compras', nome: 'Compras e fornecedores', tela: 'compras' },
    { to: '/sala', nome: 'Sala de inteligência', tela: 'sala' }] },
  { grupo: 'Gestão', itens: [
    { to: '/relatorios', nome: 'Relatórios' }, { to: '/qualidade', nome: 'Qualidade dos dados' }, { to: '/indicadores', nome: 'Fichas de indicadores' },
    { to: '/modulos', nome: 'Módulos' }, { to: '/admin', nome: 'Acessos e cargas', perfis: ['admin_ti', 'gestor'] }] },
]

function Navegacao({ meta, aoNavegar }: { meta: Meta; aoNavegar?: () => void }) {
  return (
    <nav aria-label="Principal" className="space-y-6">
      {NAV.map((g) => {
        const itens = g.itens.filter((i) => (!i.tela || meta.telas.includes(i.tela)) && (!i.perfis || i.perfis.includes(meta.usuario.perfil)))
        if (!itens.length) return null
        return (
          <div key={g.grupo}>
            <p className="rotulo px-3 mb-1.5">{g.grupo}</p>
            <ul className="space-y-0.5">
              {itens.map((i) => (
                <li key={i.to}>
                  <NavLink to={i.to} end onClick={aoNavegar}
                    className={({ isActive }) => `flex items-center min-h-10 px-3 rounded-lg ${isActive ? 'bg-accent-soft text-accent-ink font-medium' : 'text-ink-2 hover:bg-hover hover:text-ink'}`}>
                    {i.nome}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        )
      })}
    </nav>
  )
}

function Moldura({ children }: { children: ReactNode }) {
  const [meta, setMeta] = useState<Meta | null>(null)
  const [n, setN] = useState(0)
  const [menu, setMenu] = useState(false)
  const [offline, setOffline] = useState(!navigator.onLine)
  const nav = useNavigate()
  const loc = useLocation()
  useEffect(() => {
    get<Meta>('/meta').then(setMeta).catch(() => nav('/entrar'))
  }, [n])
  useEffect(() => {
    const on = () => setOffline(false), off = () => setOffline(true)
    addEventListener('online', on); addEventListener('offline', off)
    return () => { removeEventListener('online', on); removeEventListener('offline', off) }
  }, [])
  useEffect(() => setMenu(false), [loc.pathname])
  if (!meta) return <p className="p-8 text-ink-3">Carregando…</p>
  const telao = loc.pathname === '/sala' && loc.search.includes('telao')
  return (
    <MetaCtx.Provider value={{ meta, recarregar: () => setN((x) => x + 1) }}>
      {meta.modo_demo && (
        <div role="region" aria-label="Aviso de demonstração" className="sticky top-0 z-[1000] bg-warn-soft text-warn border-b border-demo-line text-caption">
          <p className="mx-auto px-4 py-1.5 text-center">
            <strong className="font-semibold tracking-[0.05em]">DEMONSTRAÇÃO</strong> · Painéis com dados públicos reais de Cutias; listas nominais, estoque e planos são fictícios.
            {ESTATICO && ' Versão de apresentação: ações ficam salvas só neste navegador.'}
          </p>
        </div>
      )}
      {telao ? <main id="conteudo">{children}</main> : (
        <div className="lg:grid lg:grid-cols-[248px_minmax(0,1fr)] min-h-[calc(100dvh-30px)]">
          <aside className="hidden lg:block border-e border-line bg-surface">
            <div className="sticky top-[30px] h-[calc(100dvh-30px)] overflow-y-auto overscroll-contain px-3 py-5 flex flex-col gap-6">
              <Marca meta={meta} />
              <Navegacao meta={meta} />
              <Rodape meta={meta} />
            </div>
          </aside>
          <div className="min-w-0">
            <div className="lg:hidden flex items-center justify-between gap-3 px-4 py-3 border-b border-line bg-surface">
              <Marca meta={meta} />
              <button className="btn" aria-expanded={menu} aria-controls="menu-movel" onClick={() => setMenu(!menu)}>{menu ? 'Fechar menu' : 'Menu'}</button>
            </div>
            {menu && (
              <div id="menu-movel" className="lg:hidden border-b border-line bg-surface px-3 py-4 space-y-6">
                <Navegacao meta={meta} aoNavegar={() => setMenu(false)} />
                <Rodape meta={meta} />
              </div>
            )}
            {offline && <p className="bg-sunken text-ink-2 text-caption px-4 py-2" role="status">Sem conexão. Mostrando os dados guardados de {meta.data_referencia.split('-').reverse().join('/')}.</p>}
            <main id="conteudo">{children}</main>
          </div>
        </div>
      )}
    </MetaCtx.Provider>
  )
}

function Marca({ meta }: { meta: Meta }) {
  return (
    <a href="#/" className="flex items-center gap-2.5 px-1 min-w-0">
      <img src="icone.svg" alt="" width={32} height={32} className="shrink-0 rounded-[8px]" />
      <span className="min-w-0">
        <span className="block font-semibold leading-tight">SIIS Cutias 360</span>
        <span className="block text-caption text-ink-3 leading-tight truncate">Saúde de {meta.municipio.nome} · {meta.municipio.uf}</span>
      </span>
    </a>
  )
}

function Rodape({ meta }: { meta: Meta }) {
  const nav = useNavigate()
  return (
    <div className="mt-auto px-3 pt-4 border-t border-line text-caption text-ink-3 space-y-2">
      <p>Dados públicos de {meta.data_extracao.split('-').reverse().join('/')}</p>
      <p className="text-ink-2"><span className="font-medium text-ink">{meta.usuario.nome}</span><br />Perfil: {meta.usuario.perfil.replace('_', ' ')}</p>
      <button className="link" onClick={() => { sair(); nav('/entrar') }}>Sair</button>
    </div>
  )
}

function Protegido({ children }: { children: ReactNode }) {
  if (!sessao()) return <Navigate to="/entrar" replace />
  return <Moldura><Suspense fallback={<p className="p-8 text-ink-3">Carregando…</p>}>{children}</Suspense></Moldura>
}

export default function App() {
  return (
    <HashRouter>
      <a href="#conteudo" className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:start-2 focus:z-[2000] btn">Pular para o conteúdo</a>
      <Routes>
        <Route path="/entrar" element={<Entrar />} />
        <Route path="/" element={<Protegido><Painel /></Protegido>} />
        <Route path="/territorio" element={<Protegido><Territorio /></Protegido>} />
        <Route path="/cuidado" element={<Protegido><Cuidado /></Protegido>} />
        <Route path="/vigilancia" element={<Protegido><Vigilancia /></Protegido>} />
        <Route path="/financiamento" element={<Protegido><Financiamento /></Protegido>} />
        <Route path="/farmacia" element={<Protegido><Farmacia /></Protegido>} />
        <Route path="/planejamento" element={<Protegido><Planejamento /></Protegido>} />
        <Route path="/regulacao" element={<Protegido><Regulacao /></Protegido>} />
        <Route path="/sala" element={<Protegido><Sala /></Protegido>} />
        <Route path="/compras" element={<Protegido><Compras /></Protegido>} />
        <Route path="/qualidade" element={<Protegido><Qualidade /></Protegido>} />
        <Route path="/alertas" element={<Protegido><Alertas /></Protegido>} />
        <Route path="/relatorios" element={<Protegido><Relatorios /></Protegido>} />
        <Route path="/indicadores" element={<Protegido><Indicadores /></Protegido>} />
        <Route path="/modulos" element={<Protegido><Modulos /></Protegido>} />
        <Route path="/admin" element={<Protegido><Admin /></Protegido>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </HashRouter>
  )
}
