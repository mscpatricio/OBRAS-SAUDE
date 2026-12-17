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
  combustivel: <><path d="M4 17V4.5A1.5 1.5 0 0 1 5.5 3h5A1.5 1.5 0 0 1 12 4.5V17M3 17h10M5.5 7.5h5" /><path d="M12 9h1.5a1.5 1.5 0 0 1 1.5 1.5V14a1.2 1.2 0 0 0 2.4 0V7.5L15 5" /></>,
  pessoas: <><circle cx="7.5" cy="7" r="2.6" /><path d="M2.5 16.5c.6-2.6 2.6-4 5-4s4.4 1.4 5 4" /><path d="M12.8 4.6a2.6 2.6 0 0 1 0 4.8M14.5 12.7c1.5.5 2.6 1.8 3 3.8" /></>,
  importar: <><path d="M10 12.5V3.5M10 3.5 6.5 7M10 3.5 13.5 7" /><path d="M3.5 12v3a1.5 1.5 0 0 0 1.5 1.5h10a1.5 1.5 0 0 0 1.5-1.5v-3" /></>,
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
    { to: '/cuidado', nome: 'Listas de cuidado', icone: 'lista', descricao: 'Gestantes, crianças com vacina atrasada, crônicos' },
    { to: '/pessoas', nome: 'Equipes e produtividade', icone: 'pessoas', tela: 'pessoas', descricao: 'Profissionais no CNES × atendimentos no SISAB' }] },
  { grupo: 'Situação de saúde', itens: [
    { to: '/vigilancia', nome: 'Vigilância', icone: 'vigilancia', tela: 'vigilancia', descricao: 'Vacinação, nascimentos, óbitos e agravos' },
    { to: '/regulacao', nome: 'Rede e regulação', icone: 'rede', tela: 'regulacao', descricao: 'Internações e produção ambulatorial' }] },
  { grupo: 'Dinheiro e insumos', itens: [
    { to: '/financiamento', nome: 'Financiamento da APS', icone: 'dinheiro', tela: 'financiamento', descricao: 'Repasses, indicadores de qualidade e simulador' },
    { to: '/farmacia', nome: 'Farmácia', icone: 'farmacia', tela: 'farmacia', descricao: 'Estoque, previsão de consumo e compra sugerida' },
    { to: '/compras', nome: 'Compras e fornecedores', icone: 'compras', tela: 'compras', descricao: 'Preço pago × referência, contratos no PNCP' },
    { to: '/custos', nome: 'Custos, frota e TFD', icone: 'combustivel', tela: 'custos', descricao: 'Gasto por habitante, combustível e viagens de tratamento' },
    { to: '/planejamento', nome: 'Planejamento e contas', icone: 'contas', tela: 'planejamento', descricao: 'Mínimo de 15%, RDQA, RAG e repasses do FNS' }] },
  { grupo: 'Gestão do sistema', itens: [
    { to: '/relatorios', nome: 'Relatórios', icone: 'relatorio', descricao: 'Minutas em Word para revisar e assinar' },
    { to: '/importar', nome: 'Importar dados', icone: 'importar', perfis: ['admin_ti', 'gestor', 'coord_aps', 'vigilancia', 'farmacia', 'planejamento'], descricao: 'Arquivos exportados do SINAN, SISREG, Hórus e outros' },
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

// ---------------------------------------------------------------- moldura: faixa institucional + barra de menus
// Desenho de sistema de gestão pública: faixa verde com a identificação, barra de menus suspensos
// agrupados por tarefa e trilha "onde estou". No celular: barra inferior com as 4 telas do dia a dia.
const CURTO: Record<string, string> = {
  'Esta semana': 'Esta semana', 'Território e cuidado': 'Território', 'Situação de saúde': 'Saúde',
  'Dinheiro e insumos': 'Recursos', 'Gestão do sistema': 'Sistema',
}

function BarraMenus({ meta, urgentes }: { meta: Meta; urgentes: number }) {
  const [aberto, setAberto] = useState<string | null>(null)
  const loc = useLocation()
  const ref = useRef<HTMLUListElement>(null)
  useEffect(() => setAberto(null), [loc.pathname])
  useEffect(() => {
    if (!aberto) return
    const fora = (e: PointerEvent) => { if (!ref.current?.contains(e.target as Node)) setAberto(null) }
    const esc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        const g = aberto
        setAberto(null)
        ;(document.getElementById(`menu-btn-${g}`) as HTMLButtonElement | null)?.focus()
      }
    }
    addEventListener('pointerdown', fora); addEventListener('keydown', esc)
    return () => { removeEventListener('pointerdown', fora); removeEventListener('keydown', esc) }
  }, [aberto])
  const grupos = itensVisiveis(meta)
  return (
    <nav aria-label="Principal" className="hidden lg:block bg-surface border-b border-line">
      <ul ref={ref} className="mx-auto max-w-[1180px] px-8 flex items-stretch gap-1">
        <li>
          <NavLink to="/" end className={({ isActive }) => `menu-topo ${isActive ? 'ativo' : ''}`}>Início</NavLink>
        </li>
        {grupos.map((g, gi) => {
          const id = String(gi)
          const ativo = g.itens.some((i) => i.to === loc.pathname && i.to !== '/')
          const itens = g.itens.filter((i) => i.to !== '/')
          if (!itens.length) return null
          return (
            <li key={g.grupo} className="relative"
              onKeyDown={(e) => {
                if (!['ArrowDown', 'ArrowUp'].includes(e.key)) return
                e.preventDefault()
                if (aberto !== id) setAberto(id)
                requestAnimationFrame(() => {
                  const links = Array.from(document.querySelectorAll<HTMLAnchorElement>(`#menu-${id} a`))
                  const k = links.indexOf(document.activeElement as HTMLAnchorElement)
                  const prox = e.key === 'ArrowDown' ? (k + 1) % links.length : (k <= 0 ? links.length - 1 : k - 1)
                  links[prox]?.focus()
                })
              }}>
              <button id={`menu-btn-${id}`} className={`menu-topo ${ativo ? 'ativo' : ''}`} aria-expanded={aberto === id} aria-controls={`menu-${id}`}
                onClick={() => setAberto(aberto === id ? null : id)}>
                {CURTO[g.grupo] ?? g.grupo}
                {g.grupo === 'Esta semana' && urgentes > 0 && <span className="num text-[0.75rem] font-semibold rounded-full px-1.5 leading-5 bg-bad text-on-accent" aria-label={`${urgentes} alertas de prioridade alta`}>{urgentes}</span>}
                <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true" className={`text-ink-3 transition-[rotate] duration-150 ${aberto === id ? 'rotate-180' : ''}`}><path d="M2 3.5 5 6.5 8 3.5" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" /></svg>
              </button>
              <div id={`menu-${id}`} hidden={aberto !== id}
                className="menu-painel absolute start-0 top-full z-[960] mt-px w-[22rem] bg-surface border border-line-strong rounded-b-lg shadow-[var(--shadow-pop)] p-1.5">
                <p className="px-3 pt-2 pb-1 text-caption text-ink-3">{g.grupo}</p>
                <ul>
                  {itens.map((i) => (
                    <li key={i.to}>
                      <NavLink to={i.to} end className={({ isActive }) => `flex gap-3 rounded-md px-3 py-2.5 ${isActive ? 'bg-accent-soft' : 'hover:bg-hover focus-visible:bg-hover'}`}>
                        <Icone n={i.icone} className="mt-0.5 text-accent-ink" />
                        <span className="min-w-0">
                          <span className="flex items-center gap-2 font-medium text-ink">{i.nome}{i.to === '/alertas' && <Contador n={urgentes} />}</span>
                          <span className="block text-caption text-ink-3">{i.descricao}</span>
                        </span>
                      </NavLink>
                    </li>
                  ))}
                </ul>
              </div>
            </li>
          )
        })}
      </ul>
    </nav>
  )
}

function Trilha() {
  const loc = useLocation()
  const g = GRUPOS.find((x) => x.itens.some((i) => i.to === loc.pathname))
  const i = g?.itens.find((x) => x.to === loc.pathname)
  if (!g || !i || i.to === '/') return null
  return (
    <nav aria-label="Você está em" className="hidden lg:block w-full mx-auto max-w-[1180px] px-8 pt-5 -mb-2 text-caption text-ink-3">
      <ol className="flex items-center gap-2">
        <li><a className="hover:text-ink hover:underline" href="#/">Início</a></li>
        <li aria-hidden="true">/</li>
        <li>{g.grupo}</li>
        <li aria-hidden="true">/</li>
        <li aria-current="page" className="text-ink-2">{i.nome}</li>
      </ol>
    </nav>
  )
}

export function Moldura({ meta, children, aviso }: { meta: Meta; children: ReactNode; aviso: ReactNode }) {
  const [menu, setMenu] = useState(false)
  const [busca, setBusca] = useState(false)
  const [perfil, setPerfil] = useState(false)
  const [urgentes, setUrgentes] = useState(0)
  const loc = useLocation()
  const nav = useNavigate()
  useEffect(() => { setMenu(false); setPerfil(false) }, [loc.pathname])
  useEffect(() => { get<any[]>('/alertas').then((a) => setUrgentes(a.filter((x) => x.prioridade === 1).length)).catch(() => {}) }, [meta])
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setBusca(true) } }
    addEventListener('keydown', k)
    return () => removeEventListener('keydown', k)
  }, [])
  const RODAPE = [
    { to: '/', nome: 'Início', icone: 'painel' as const },
    { to: '/alertas', nome: 'Alertas', icone: 'alerta' as const },
    { to: '/territorio', nome: 'Mapa', icone: 'mapa' as const },
    { to: '/cuidado', nome: 'Cuidado', icone: 'lista' as const },
  ]
  const deslogar = () => { sair(); nav('/entrar') }
  return (
    <div className="min-h-dvh flex flex-col">
      {aviso}
      <header className="sticky top-0 z-[950]">
        <div className="faixa-institucional text-on-accent">
          <div className="mx-auto max-w-[1180px] px-4 lg:px-8 h-14 flex items-center gap-3">
            <Marca meta={meta} />
            <button onClick={() => setBusca(true)} aria-label="Buscar tela, indicador ou alerta" aria-keyshortcuts="Control+K"
              className="ms-auto inline-flex items-center gap-2 min-h-9 px-3 rounded-md bg-white/10 hover:bg-white/15 text-white/85 hover:text-white lg:w-64">
              <Icone n="busca" /><span className="hidden lg:inline">Buscar</span><kbd className="hidden lg:inline ms-auto text-caption font-sans text-white/90">Ctrl K</kbd>
            </button>
            <div className="relative hidden lg:block">
              <button className="inline-flex items-center gap-2 min-h-9 px-2.5 rounded-md hover:bg-white/10" aria-expanded={perfil} aria-controls="menu-perfil" onClick={() => setPerfil(!perfil)}>
                <span className="grid place-items-center size-7 rounded-full bg-white/15 text-caption font-semibold" aria-hidden="true">{meta.usuario.nome.split(' ').map((p) => p[0]).slice(0, 2).join('')}</span>
                <span className="text-caption text-start leading-tight"><span className="block font-semibold">{meta.usuario.nome}</span><span className="block text-white/75">{PERFIL_NOME[meta.usuario.perfil] ?? meta.usuario.perfil}</span></span>
              </button>
              <div id="menu-perfil" hidden={!perfil} className="absolute end-0 top-full mt-1 w-64 bg-surface text-ink border border-line-strong rounded-lg shadow-[var(--shadow-pop)] p-1.5 z-[960]">
                <Perfil meta={meta} sair={deslogar} />
              </div>
            </div>
          </div>
        </div>
        <BarraMenus meta={meta} urgentes={urgentes} />
      </header>
      <Trilha />
      <main id="conteudo" className="flex-1 pb-20 lg:pb-0">{children}</main>
      <footer className="hidden lg:block border-t border-line bg-surface">
        <div className="mx-auto max-w-[1180px] px-8 py-4 flex flex-wrap gap-x-6 gap-y-1 text-caption text-ink-3">
          <span>SIIS Cutias 360. O sistema só lê as bases oficiais; não altera nada nelas.</span>
          <span>Dados públicos lidos em {meta.data_extracao.split('-').reverse().join('/')}</span>
          <a className="hover:underline ms-auto" href="#/indicadores">Como cada número é calculado</a>
        </div>
      </footer>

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
            <span className="font-semibold">Menu</span>
            <button className="btn" onClick={() => setMenu(false)} autoFocus><Icone n="fechar" />Fechar</button>
          </div>
          <Menu meta={meta} urgentes={urgentes} aoNavegar={() => setMenu(false)} />
          <div className="mt-6 border-t border-line pt-2"><Perfil meta={meta} sair={deslogar} /></div>
        </div>
      )}
      <Busca meta={meta} aberta={busca} fechar={() => setBusca(false)} />
    </div>
  )
}

function Marca({ meta }: { meta: Meta }) {
  return (
    <a href="#/" className="flex items-center gap-3 min-w-0">
      <img src="icone.svg" alt="" width={32} height={32} className="shrink-0 rounded-[7px] ring-1 ring-white/25" />
      <span className="min-w-0 leading-tight">
        <span className="block font-semibold">SIIS Cutias 360</span>
        <span className="hidden sm:block text-caption text-white/75 truncate">Secretaria Municipal de Saúde de {meta.municipio.nome} ({meta.municipio.uf})</span>
      </span>
    </a>
  )
}

const PERFIL_NOME: Record<string, string> = { gestor: 'Gestão', coord_aps: 'Coordenação da APS', vigilancia: 'Vigilância', farmacia: 'Farmácia', planejamento: 'Planejamento', equipe: 'Equipe de saúde da família', conselho: 'Conselho de Saúde', admin_ti: 'Tecnologia', publico: 'Público' }

function Perfil({ meta, sair }: { meta: Meta; sair: () => void }) {
  return (
    <div className="px-3 py-2 text-caption space-y-1">
      <p className="font-semibold text-ink text-body">{meta.usuario.nome}</p>
      <p className="text-ink-3">Perfil: {PERFIL_NOME[meta.usuario.perfil] ?? meta.usuario.perfil}</p>
      <p className="text-ink-3">Dados públicos lidos em {meta.data_extracao.split('-').reverse().join('/')}</p>
      <button className="link pt-1" onClick={sair}>Sair</button>
    </div>
  )
}
