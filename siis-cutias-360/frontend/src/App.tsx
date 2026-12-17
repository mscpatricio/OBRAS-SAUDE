import { createContext, lazy, ReactNode, Suspense, useContext, useEffect, useState } from 'react'
import { HashRouter, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { Moldura } from './componentes/navegacao'
import { ESTATICO, get, sessao } from './servicos/api'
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
const Custos = lazy(() => import('./paginas/Custos'))
const Pessoas = lazy(() => import('./paginas/Pessoas'))
const Importar = lazy(() => import('./paginas/Importar'))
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

function Casca({ children }: { children: ReactNode }) {
  const [meta, setMeta] = useState<Meta | null>(null)
  const [n, setN] = useState(0)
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
  if (!meta) return <p className="p-8 text-ink-3">Carregando…</p>
  const telao = loc.pathname === '/sala' && loc.search.includes('telao')
  const aviso = (
    <>
      {meta.modo_demo && (
        <div role="region" aria-label="Aviso de demonstração" className="bg-warn-soft text-warn border-b border-demo-line text-caption">
          <p className="mx-auto px-4 py-1.5 text-center">
            <strong className="font-semibold">Demonstração.</strong> Mapa, rede e painéis usam dados públicos reais de Cutias; listas nominais, estoque e planos são fictícios.
            {ESTATICO && ' Nesta versão por link, o que você registrar fica salvo só neste navegador.'}
          </p>
        </div>
      )}
      {offline && <p className="bg-sunken text-ink-2 text-caption px-4 py-2" role="status">Sem conexão. Mostrando os dados guardados de {meta.data_referencia.split('-').reverse().join('/')}.</p>}
    </>
  )
  return (
    <MetaCtx.Provider value={{ meta, recarregar: () => setN((x) => x + 1) }}>
      {telao ? <>{aviso}<main id="conteudo">{children}</main></> : <Moldura meta={meta} aviso={aviso}>{children}</Moldura>}
    </MetaCtx.Provider>
  )
}

function Protegido({ children }: { children: ReactNode }) {
  if (!sessao()) return <Navigate to="/entrar" replace />
  return <Casca><Suspense fallback={<p className="p-8 text-ink-3">Carregando…</p>}>{children}</Suspense></Casca>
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
        <Route path="/custos" element={<Protegido><Custos /></Protegido>} />
        <Route path="/pessoas" element={<Protegido><Pessoas /></Protegido>} />
        <Route path="/importar" element={<Protegido><Importar /></Protegido>} />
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
