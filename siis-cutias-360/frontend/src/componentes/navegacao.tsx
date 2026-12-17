import { ReactNode, useEffect, useMemo, useRef, useState } from 'react'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import type { Meta } from '../App'
import { get, sair } from '../servicos/api'

// ---------------------------------------------------------------- ícones (traço 1.6, 20px)
const P: Record<string, ReactNode> = {
  painel: <><path d="M3 10.5 10 4l7 6.5" /><path d="M5 9v7h10V9" /><path d="M8.5 16v-4h3v4" /></>,
  alerta: <><path d="M10 3.5a4.5 4.5 0 0 0-4.5 4.5c0 4-1.5 5.5-1.5 5.5h12s-1.5-1.5-1.5-5.5A4.5 4.5 0 0 0 10 3.5Z" /><path d="M8.5 16a1.6 1.6 0 0 0 3 0" /></>,
  sala: <><rect x="3" y="4" width="14" height="9" rx="1.5" /><path d="M7 16.5h6M10 13v3.5" /></>,
  mapa: <><path d="M3 5.5 7.5 4l5 2L17 4.5v10L12.5 16l-5-2L3 15.5z" /><path d="M7.5 4v10M12.5 6v10" /></>,
  lista: <><path d="M7.5 5.5H16M7.5 10H16M7.5 14.5H16" /><circle cx="4.2" cy="5.5" r=".9" /><circle cx="4.2" cy="10" r=".9" /><circle cx="4.2" cy="14.5" r=".9" /></>,
  vigilancia: <><path d="M2.5 10h3l2-4.5 3 9 2-4.5h5" /></>,
  rede: <><circle cx="5" cy="5" r="2" /><circle cx="15" cy="5" r="2" /><circle cx="10" cy="15" r="2" /><path d="M6.6 6.4 9 13.2M13.4 6.4 11 13.2M7 5h6" /></>,
  dinheiro: <><rect x="2.5" y="5" width="15" height="10" rx="1.5" /><circle cx="10" cy="10" r="2.2" /></>,
  farmacia: <><rect x="4" y="7" width="12" height="9.5" rx="1.5" /><path d="M6.5 7V4.5h7V7M10 9.5v4.5M7.75 11.75h4.5" /></>,
  compras: <><path d="M3 4h2l1.6 8.5h8.9L17 6.5H6" /><circle cx="8" cy="15.5" r="1.1" /><circle cx="14" cy="15.5" r="1.1" /></>,
  contas: <><path d="M5.5 3h6.5l3 3v11h-9.5z" /><path d="M12 3v3h3M8 10h5M8 13h5" /></>,
  relatorio: <><path d="M4 16V9M8.5 16V4.5M13 16v-5M17 16H3" /></>,
  qualidade: <><path d="M10 3 4 5.5v4c0 3.5 2.6 6 6 7.5 3.4-1.5 6-4 6-7.5v-4z" /><path d="m7.5 10 1.8 1.8L12.8 8.3" /></>,
  ficha: <><rect x="4" y="3" width="12" height="14" rx="1.5" /><path d="M7 7h6M7 10h6M7 13h3.5" /></>,
  modulos: <><rect x="3" y="3" width="6" height="6" rx="1" /><rect x="11" y="3" width="6" height="6" rx="1" /><rect x="3" y="11" width="6" height="6" rx="1" /><path d="M14 11v6M11 14h6" /></>,
  acessos: <><circle cx="10" cy="7" r="3" /><path d="M4 17c.8-3 3.2-4.5 6-4.5s5.2 1.5 6 4.5" /></>,
  busca: <><circle cx="9" cy="9" r="5" /><path d="m13 13 4 4" /></>,
  mais: <><circle cx="4.5" cy="10" r="1.2" /><circle cx="10" cy="10" r="1.2" /><circle cx="15.5" cy="10" r="1.2" /></>,
  fechar: <><path d="m5 5 10 10M15 5 5 15" /></>,
}
export function Icone({ n, className = '' }: { n: keyof typeof P; className?: string }) {
  return (
    <svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className={`shrink-0 ${className}`}>
      {P[n]}
    </svg>
  )
}

// ---------------------------------------------------------------- mapa do menu, agrupado pela tarefa de quem usa
export type Item = { to: string; nome: string; icone: keyof typeof P; tela?: string; perfis?: string[]; descricao: string }
export const GRUPOS: { grupo: string; itens: Item[] }[] = [
  { grupo: 'Esta semana', itens: [
    { to: '/', nome: 'Painel 360', icone: 'painel', descricao: 'Resumo, decisões da semana e indicadores principais' },
    { to: '/alertas', nome: 'Alertas e planos', icone: 'alerta', descricao: 'Cruzamentos que pedem decisão e planos de ação' },
    { to: '/sala', nome: 'Sala de inteligência', icone: 'sala', tela: 'sala', descricao: 'Pauta da reunião, decisões, ata e telão' }] },
  { grupo: 'Território e cuidado', itens: [
    { to: '/territorio', nome: 'Rede no mapa', icone: 'mapa', descricao: 'Unidades, salas de vacina, equipes e população por setor' },
    { to: '/cuidado', nome: 'Listas de cuidado', icone: 'lista', descricao: 'Gestantes, crianças com vacina atrasada, crônicos' }] },
  { grupo: 'Situação de saúde', itens: [
    { to: '/vigilancia', nome: 'Vigilância', icone: 'vigilancia', tela: 'vigilancia', descricao: 'Vacinação, nascimentos, óbitos e agravos' },
    { to: '/regulacao', nome: 'Rede e regulação', icone: 'rede', tela: 'regulacao', descricao: 'Internações e produção ambulatorial' }] },
  { grupo: 'Dinheiro e insumos', itens: [
    { to: '/financiamento', nome: 'Financiamento da APS', icone: 'dinheiro', tela: 'financiamento', descricao: 'Repasses, indicadores de qualidade e simulador' },
    { to: '/farmacia', nome: 'Farmácia', icone: 'farmacia', tela: 'farmacia', descricao: 'Estoque, previsão de consumo e compra sugerida' },
    { to: '/compras', nome: 'Compras e fornecedores', icone: 'compras', tela: 'compras', descricao: 'Preço pago × referência, contratos no PNCP' },
    { to: '/planejamento', nome: 'Planejamento e contas', icone: 'contas', tela: 'planejamento', descricao: 'Mínimo de 15%, RDQA, RAG e repasses do FNS' }] },
  { grupo: 'Gestão do sistema', itens: [
    { to: '/relatorios', nome: 'Relatórios', icone: 'relatorio', descricao: 'Minutas em Word para revisar e assinar' },
    { to: '/qualidade', nome: 'Qualidade dos dados', icone: 'qualidade', descricao: 'Problemas nas fontes, cadastro único, cargas' },
    { to: '/indicadores', nome: 'Fichas de indicadores', icone: 'ficha', descricao: 'Fórmula, fonte e meta de cada número' },
    { to: '/modulos', nome: 'Módulos', icone: 'modulos', descricao: 'O que está contratado' },
    { to: '/admin', nome: 'Acessos e cargas', icone: 'acessos', perfis: ['admin_ti', 'gestor'], descricao: 'Quem abriu listas com nomes, e quando' }] },
]

export function itensVisiveis(meta: Meta) {
  return GRUPOS.map((g) => ({ ...g, itens: g.itens.filter((i) => (!i.tela || meta.telas.includes(i.tela)) && (!i.perfis || i.perfis.includes(meta.usuario.perfil))) })).filter((g) => g.itens.length)
}

function Contador({ n }: { n: number }) {
  if (!n) return null
  return <span className="ms-auto num text-caption font-semibold rounded-full min-w-6 h-6 px-1.5 inline-flex items-center justify-center bg-bad-soft text-bad" aria-label={`${n} de prioridade alta`}>{n}</span>
}

export function Menu({ meta, urgentes, aoNavegar }: { meta: Meta; urgentes: number; aoNavegar?: () => void }) {
  return (
    <nav aria-label="Principal" className="space-y-5">
      {itensVisiveis(meta).map((g) => (
        <div key={g.grupo}>
          <p className="px-3 mb-1 text-caption font-semibold text-ink-3">{g.grupo}</p>
          <ul className="space-y-px">
            {g.itens.map((i) => (
              <li key={i.to}>
                <NavLink to={i.to} end onClick={aoNavegar}
                  className={({ isActive }) => `flex items-center gap-2.5 min-h-10 px-3 rounded-md ${isActive ? 'bg-accent text-on-accent font-semibold' : 'text-ink-2 hover:bg-hover hover:text-ink'}`}>
                  <Icone n={i.icone} />
                  <span className="min-w-0 truncate">{i.nome}</span>
                  {i.to === '/alertas' && <Contador n={urgentes} />}
                </NavLink>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </nav>
  )
}

// ---------------------------------------------------------------- busca de telas e indicadores (Ctrl+K)
type Achado = { tipo: string; nome: string; detalhe: string; to: string }
const sem = (s: string) => s.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase()

export function Busca({ meta, aberta, fechar }: { meta: Meta; aberta: boolean; fechar: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  const [q, setQ] = useState('')
  const [sel, setSel] = useState(0)
  const [extra, setExtra] = useState<Achado[]>([])
  const nav = useNavigate()
  useEffect(() => {
    const d = ref.current
    if (!d) return
    if (aberta && !d.open) { d.showModal(); setQ(''); setSel(0) }
    if (!aberta && d.open) d.close()
  }, [aberta])
  useEffect(() => {
    if (!aberta || extra.length) return
    Promise.all([get<any[]>('/indicadores').catch(() => []), get<any[]>('/alertas').catch(() => [])]).then(([ind, al]) => setExtra([
      ...ind.map((i) => ({ tipo: 'Indicador', nome: i.nome, detalhe: i.codigo, to: `/indicadores?c=${i.codigo}` })),
      ...al.map((a) => ({ tipo: 'Alerta', nome: a.titulo, detalhe: a.territorio, to: '/alertas' })),
    ]))
  }, [aberta])
  const todos = useMemo<Achado[]>(() => [
    ...itensVisiveis(meta).flatMap((g) => g.itens.map((i) => ({ tipo: 'Tela', nome: i.nome, detalhe: i.descricao, to: i.to }))),
    ...extra,
  ], [meta, extra])
  const termo = sem(q.trim())
  const lista = (termo ? todos.filter((a) => sem(a.nome + ' ' + a.detalhe).includes(termo)) : todos.filter((a) => a.tipo === 'Tela')).slice(0, 12)
  function ir(a?: Achado) {
    if (!a) return
    fechar()
    nav(a.to)
  }
  return (
    <dialog ref={ref} onClose={fechar} aria-labelledby="busca-titulo"
      className="m-auto mt-[12vh] w-[min(36rem,calc(100vw-2rem))] rounded-xl p-0 bg-surface text-ink shadow-[var(--shadow-pop)] backdrop:bg-ink/30"
      onClick={(e) => e.target === ref.current && fechar()}>
      <div className="p-3 border-b border-line flex items-center gap-2">
        <Icone n="busca" className="text-ink-3 ms-1" />
        <label id="busca-titulo" htmlFor="busca-campo" className="sr-only">Buscar tela, indicador ou alerta</label>
        <input id="busca-campo" autoFocus value={q} placeholder="Buscar tela, indicador ou alerta" autoComplete="off" spellCheck={false}
          className="flex-1 min-w-0 bg-transparent outline-none text-[1rem] py-2"
          role="combobox" aria-expanded="true" aria-controls="busca-lista" aria-activedescendant={lista[sel] ? `busca-${sel}` : undefined}
          onChange={(e) => { setQ(e.target.value); setSel(0) }}
          onKeyDown={(e) => {
            if (e.key === 'ArrowDown') { e.preventDefault(); setSel((s) => Math.min(s + 1, lista.length - 1)) }
            if (e.key === 'ArrowUp') { e.preventDefault(); setSel((s) => Math.max(s - 1, 0)) }
            if (e.key === 'Enter') ir(lista[sel])
          }} />
        <button className="btn min-h-9 px-2.5" onClick={fechar}>Fechar</button>
      </div>
      <ul id="busca-lista" role="listbox" aria-label="Resultados" className="max-h-[50vh] overflow-y-auto overscroll-contain p-1.5">
        {lista.map((a, k) => (
          <li key={a.tipo + a.to + a.nome} id={`busca-${k}`} role="option" aria-selected={k === sel}
            onMouseMove={() => setSel(k)} onClick={() => ir(a)}
            className={`flex items-baseline gap-3 px-3 py-2 rounded-md cursor-pointer ${k === sel ? 'bg-accent-soft' : ''}`}>
            <span className="text-caption text-ink-3 w-16 shrink-0">{a.tipo}</span>
            <span className="min-w-0"><span className="block font-medium truncate">{a.nome}</span><span className="block text-caption text-ink-3 truncate">{a.detalhe}</span></span>
          </li>
        ))}
        {!lista.length && <li className="px-3 py-6 text-ink-3">Nada encontrado para “{q}”. Tente o nome de um programa, como “vacina” ou “pré-natal”.</li>}
      </ul>
    </dialog>
  )
}

// ---------------------------------------------------------------- moldura
export function Moldura({ meta, children, aviso }: { meta: Meta; children: ReactNode; aviso: ReactNode }) {
  const [menu, setMenu] = useState(false)
  const [busca, setBusca] = useState(false)
  const [urgentes, setUrgentes] = useState(0)
  const loc = useLocation()
  const nav = useNavigate()
  useEffect(() => setMenu(false), [loc.pathname])
  useEffect(() => { get<any[]>('/alertas').then((a) => setUrgentes(a.filter((x) => x.prioridade === 1).length)).catch(() => {}) }, [meta])
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setBusca(true) } }
    addEventListener('keydown', k)
    return () => removeEventListener('keydown', k)
  }, [])
  const atual = GRUPOS.flatMap((g) => g.itens).find((i) => i.to === loc.pathname)
  const RODAPE = [
    { to: '/', nome: 'Painel', icone: 'painel' as const },
    { to: '/alertas', nome: 'Alertas', icone: 'alerta' as const },
    { to: '/territorio', nome: 'Mapa', icone: 'mapa' as const },
    { to: '/cuidado', nome: 'Cuidado', icone: 'lista' as const },
  ]
  return (
    <div className="lg:grid lg:grid-cols-[260px_minmax(0,1fr)] min-h-dvh">
      <aside className="hidden lg:block border-e border-line bg-surface">
        <div className="sticky top-0 h-dvh overflow-y-auto overscroll-contain px-3 py-4 flex flex-col gap-5">
          <Marca meta={meta} />
          <Menu meta={meta} urgentes={urgentes} />
          <Perfil meta={meta} sair={() => { sair(); nav('/entrar') }} />
        </div>
      </aside>
      <div className="min-w-0 flex flex-col">
        {aviso}
        <header className="sticky top-0 z-[900] bg-surface/95 backdrop-blur border-b border-line">
          <div className="flex items-center gap-3 px-4 sm:px-8 h-14">
            <div className="lg:hidden min-w-0"><Marca meta={meta} compacta /></div>
            <p className="hidden lg:block text-ink-3 min-w-0 truncate">{atual ? GRUPOS.find((g) => g.itens.includes(atual))!.grupo : ''}</p>
            <button onClick={() => setBusca(true)} className="ms-auto inline-flex items-center gap-2 min-h-10 px-3 rounded-md border border-line-strong bg-surface text-ink-3 hover:text-ink sm:w-72"
              aria-label="Buscar tela, indicador ou alerta" aria-keyshortcuts="Control+K">
              <Icone n="busca" /><span className="hidden sm:inline">Buscar</span><kbd className="hidden sm:inline ms-auto text-caption font-sans">Ctrl K</kbd>
            </button>
          </div>
        </header>
        <main id="conteudo" className="flex-1 pb-20 lg:pb-0">{children}</main>
      </div>

      {/* barra inferior no celular: as quatro telas de uso diário + o menu completo */}
      <nav aria-label="Atalhos" className="lg:hidden fixed inset-x-0 bottom-0 z-[950] bg-surface border-t border-line pb-[env(safe-area-inset-bottom)]">
        <ul className="grid grid-cols-5">
          {RODAPE.map((i) => (
            <li key={i.to}>
              <NavLink to={i.to} end className={({ isActive }) => `relative flex flex-col items-center justify-center gap-0.5 h-14 text-caption ${isActive ? 'text-accent font-semibold' : 'text-ink-3'}`}>
                <Icone n={i.icone} />{i.nome}
                {i.to === '/alertas' && urgentes > 0 && <span className="absolute top-1.5 start-[calc(50%+4px)] num text-[0.6875rem] leading-none font-semibold rounded-full px-1 py-0.5 bg-bad text-on-accent" aria-label={`${urgentes} de prioridade alta`}>{urgentes}</span>}
              </NavLink>
            </li>
          ))}
          <li>
            <button onClick={() => setMenu(true)} aria-expanded={menu} aria-controls="menu-movel" className="w-full flex flex-col items-center justify-center gap-0.5 h-14 text-caption text-ink-3">
              <Icone n="mais" />Mais
            </button>
          </li>
        </ul>
      </nav>
      {menu && (
        <div id="menu-movel" role="dialog" aria-modal="true" aria-label="Menu" className="lg:hidden fixed inset-0 z-[1000] bg-surface overflow-y-auto overscroll-contain px-3 pt-3 pb-8">
          <div className="flex items-center justify-between mb-4 px-1">
            <Marca meta={meta} compacta />
            <button className="btn" onClick={() => setMenu(false)} autoFocus><Icone n="fechar" />Fechar</button>
          </div>
          <Menu meta={meta} urgentes={urgentes} aoNavegar={() => setMenu(false)} />
          <div className="mt-6"><Perfil meta={meta} sair={() => { sair(); nav('/entrar') }} /></div>
        </div>
      )}
      <Busca meta={meta} aberta={busca} fechar={() => setBusca(false)} />
    </div>
  )
}

function Marca({ meta, compacta }: { meta: Meta; compacta?: boolean }) {
  return (
    <a href="#/" className="flex items-center gap-2.5 px-1 min-w-0">
      <img src="icone.svg" alt="" width={compacta ? 28 : 34} height={compacta ? 28 : 34} className="shrink-0 rounded-[8px]" />
      <span className="min-w-0">
        <span className="block font-semibold leading-tight">SIIS Cutias 360</span>
        {!compacta && <span className="block text-caption text-ink-3 leading-tight">Secretaria de Saúde de {meta.municipio.nome} ({meta.municipio.uf})</span>}
      </span>
    </a>
  )
}

const PERFIL_NOME: Record<string, string> = { gestor: 'Gestão', coord_aps: 'Coordenação da APS', vigilancia: 'Vigilância', farmacia: 'Farmácia', planejamento: 'Planejamento', equipe: 'Equipe de saúde da família', conselho: 'Conselho de Saúde', admin_ti: 'Tecnologia', publico: 'Público' }

function Perfil({ meta, sair }: { meta: Meta; sair: () => void }) {
  return (
    <div className="mt-auto px-3 pt-4 border-t border-line text-caption space-y-1">
      <p className="font-semibold text-ink text-body">{meta.usuario.nome}</p>
      <p className="text-ink-3">Perfil: {PERFIL_NOME[meta.usuario.perfil] ?? meta.usuario.perfil}</p>
      <p className="text-ink-3">Dados públicos lidos em {meta.data_extracao.split('-').reverse().join('/')}</p>
      <button className="link pt-1" onClick={sair}>Sair</button>
    </div>
  )
}
