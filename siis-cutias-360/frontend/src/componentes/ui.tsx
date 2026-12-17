import { ReactNode, useCallback, useEffect, useId, useRef, useState } from 'react'
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis, Bar, BarChart } from 'recharts'
import { competencia, ErroApi, fmt, Fonte, get, Indicador, Ponto, valorIndicador } from '../servicos/api'

// ---------------------------------------------------------------- dados
export function useDados<T = any>(caminho: string | null) {
  const [dados, setDados] = useState<T | null>(null)
  const [erro, setErro] = useState<ErroApi | null>(null)
  const [n, setN] = useState(0)
  useEffect(() => {
    if (!caminho) return
    let vivo = true
    setErro(null)
    get<T>(caminho)
      .then((d) => vivo && setDados(d))
      .catch((e) => vivo && setErro(e))
    return () => {
      vivo = false
    }
  }, [caminho, n])
  const recarregar = useCallback(() => setN((x) => x + 1), [])
  return { dados, erro, recarregar }
}

export function Estado({ erro, carregando }: { erro: ErroApi | null; carregando: boolean }) {
  if (erro) {
    const naoContratado = erro.status === 403 && erro.message.includes('contratado')
    return (
      <div className="card p-6 max-w-xl" role="alert">
        <p className="font-medium">{naoContratado ? 'Este módulo não está contratado' : 'Não foi possível carregar esta tela'}</p>
        <p className="text-ink-2 mt-1">{naoContratado ? 'Ative o módulo em Módulos para ver estas informações.' : erro.message}</p>
        {naoContratado && <a className="btn mt-4" href="#/modulos">Ver módulos</a>}
      </div>
    )
  }
  if (carregando) return <p className="text-ink-3" aria-live="polite">Carregando…</p>
  return null
}

// ---------------------------------------------------------------- estrutura
export function Pagina({ titulo, intro, acoes, children }: { titulo: string; intro?: ReactNode; acoes?: ReactNode; children: ReactNode }) {
  useEffect(() => {
    document.title = `${titulo} – SIIS Cutias 360`
  }, [titulo])
  return (
    <div className="mx-auto max-w-[1180px] px-4 sm:px-8 py-6 sm:py-8">
      <header className="flex flex-wrap items-end justify-between gap-4 mb-6">
        <div className="min-w-0 max-w-[68ch]">
          <h1 className="chega font-serif text-title font-semibold tracking-[-0.01em]">{titulo}</h1>
          {intro && <p className="chega text-ink-2 mt-2" style={{ ['--i' as any]: 1 }}>{intro}</p>}
        </div>
        {acoes && <div className="chega flex flex-wrap gap-3" style={{ ['--i' as any]: 1 }}>{acoes}</div>}
      </header>
      <div className="chega-filhos space-y-8">{children}</div>
    </div>
  )
}

export function Secao({ titulo, descricao, children, acoes }: { titulo: string; descricao?: ReactNode; children: ReactNode; acoes?: ReactNode }) {
  const id = useId()
  return (
    <section aria-labelledby={id}>
      <div className="flex flex-wrap items-baseline justify-between gap-3 mb-3">
        <div className="min-w-0">
          <h2 id={id} className="text-section font-semibold">{titulo}</h2>
          {descricao && <p className="text-caption text-ink-3 mt-0.5 max-w-[80ch]">{descricao}</p>}
        </div>
        {acoes}
      </div>
      {children}
    </section>
  )
}

// ---------------------------------------------------------------- selos
const SEMAFORO = {
  verde: { txt: 'Dentro da meta', cls: 'text-good bg-good-soft' },
  amarelo: { txt: 'Atenção', cls: 'text-warn bg-warn-soft' },
  vermelho: { txt: 'Fora da meta', cls: 'text-bad bg-bad-soft' },
  cinza: { txt: 'Sem meta definida', cls: 'text-ink-3 bg-sunken' },
}

export function Semaforo({ s }: { s: keyof typeof SEMAFORO }) {
  const c = SEMAFORO[s]
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-caption font-medium whitespace-nowrap ${c.cls}`}>
      <svg width="8" height="8" aria-hidden="true" className="shrink-0">
        {s === 'vermelho' ? <rect width="8" height="8" rx="1" fill="currentColor" /> : s === 'amarelo' ? <path d="M4 0l4 8H0z" fill="currentColor" /> : <circle cx="4" cy="4" r="4" fill="currentColor" />}
      </svg>
      {c.txt}
    </span>
  )
}

export function SeloDemo({ texto = 'Dado fictício' }: { texto?: string }) {
  return (
    <span className="inline-flex items-center rounded-full px-2 py-0.5 text-caption font-medium whitespace-nowrap text-warn bg-warn-soft demo-borda" title="Dado inventado para demonstração; será substituído pelo PEC do município">
      {texto}
    </span>
  )
}

export function Prioridade({ p }: { p: 1 | 2 | 3 }) {
  const m = { 1: ['Alta', 'text-bad bg-bad-soft'], 2: ['Média', 'text-warn bg-warn-soft'], 3: ['Baixa', 'text-ink-2 bg-sunken'] }[p]
  return <span className={`inline-flex rounded-full px-2 py-0.5 text-caption font-medium whitespace-nowrap ${m[1]}`}>Prioridade {m[0].toLowerCase()}</span>
}

export function NotaFonte({ fonte, extra }: { fonte: Fonte; extra?: ReactNode }) {
  return (
    <details className="text-caption text-ink-3 group">
      <summary className="cursor-pointer select-none inline-flex items-center gap-1 rounded hover:text-ink-2 list-none [&::-webkit-details-marker]:hidden">
        <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true" className="shrink-0 transition-transform group-open:rotate-90"><path d="M4 2.5L7.5 6 4 9.5" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" /></svg>
        Fonte: {fonte.orgao}
      </summary>
      <div className="mt-1.5 ms-4 space-y-0.5 text-ink-2 [overflow-wrap:anywhere]">
        <p>Arquivo: <code className="text-[0.75rem]">{fonte.arquivo}</code></p>
        <p>Extraído em {fonte.data_extracao.split('-').reverse().join('/')}</p>
        {fonte.hash && <p title={`SHA-256 ${fonte.hash}`}>Impressão digital do arquivo (SHA-256): <code className="text-[0.75rem]">{fonte.hash.slice(0, 16)}…</code></p>}
        {fonte.observacao && <p>{fonte.observacao}</p>}
        {extra}
      </div>
    </details>
  )
}

// ---------------------------------------------------------------- indicador
export function Variacao({ v, polaridade, neutra }: { v: number | null; polaridade: string; neutra?: boolean }) {
  if (v === null || v === undefined || !isFinite(v)) return null
  const bom = polaridade === 'menor_melhor' ? v < 0 : v > 0
  if (neutra || polaridade === 'faixa') return <span className="num text-caption text-ink-2">{v > 0 ? '↑' : v < 0 ? '↓' : '→'} {fmt(Math.abs(v), Math.abs(v) < 10 ? 1 : 0)}% <span className="text-ink-3">vs. anterior</span></span>
  const seta = v > 0 ? '↑' : v < 0 ? '↓' : '→'
  return (
    <span className={`num text-caption ${v === 0 ? 'text-ink-3' : bom ? 'text-good' : 'text-bad'}`}>
      {seta} {fmt(Math.abs(v), Math.abs(v) < 10 ? 1 : 0)}% <span className="text-ink-3">vs. anterior</span>
    </span>
  )
}

export function Kpi({ i, compacto }: { i: Indicador; compacto?: boolean }) {
  const meta = i.meta?.valor
  const numerico = typeof i.atual.valor === 'number' ? i.atual.valor : null
  const [ref, visto] = useNaTela<HTMLElement>(0.4)
  const contado = useContagem(numerico, 600, visto)
  const mostrado = numerico === null ? valorIndicador(i) : valorIndicador({ ...i, atual: { ...i.atual, valor: contado === numerico ? numerico : Math.round((contado ?? 0) * 10) / 10 } })
  return (
    <article ref={ref} className="card p-4 flex flex-col gap-2 min-w-0">
      <div className="flex items-start justify-between gap-2">
        <h3 className="text-ink-2 font-medium leading-snug min-w-0">{i.nome}</h3>
      </div>
      <p className="num text-figure font-semibold tracking-[-0.01em]">
        <span aria-hidden="true">{mostrado}</span><span className="sr-only">{valorIndicador(i)}</span>
        {i.unidade && !['%', 'R$', 'classificação'].includes(i.unidade) && <span className="text-caption font-normal text-ink-3 ms-1.5">{i.unidade}</span>}
      </p>
      <p className="text-caption text-ink-3 num">
        {String(i.atual.periodo ?? '')}
        {meta !== null && meta !== undefined && !Array.isArray(meta) && <span className="ms-3">Meta {fmt(meta)}{i.unidade === '%' ? '%' : ''}</span>}
        {Array.isArray(meta) && <span className="ms-3">Faixa {meta[0]}–{meta[1]}%</span>}
      </p>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <Semaforo s={i.semaforo} />
        <Variacao v={i.variacao_pct} polaridade={i.polaridade} neutra={i.semaforo === 'cinza'} />
      </div>
      {!compacto && i.serie.length > 2 && typeof i.serie[0].valor === 'number' && (visto ? <Mini serie={i.serie} /> : <div className="h-10" aria-hidden="true" />)}
      <div className="mt-auto pt-1"><NotaFonte fonte={i.fonte} extra={<p>Ficha técnica: <a className="link" href={`#/indicadores?c=${i.codigo}`}>{i.codigo}</a></p>} /></div>
    </article>
  )
}

function Mini({ serie }: { serie: Ponto[] }) {
  const d = serie.slice(-12).map((p) => ({ p: p.periodo, v: p.valor as number }))
  return (
    <div className="h-10 -mx-1" aria-hidden="true">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={d} margin={{ top: 4, right: 4, bottom: 4, left: 4 }}>
          <Line type="monotone" dataKey="v" stroke="var(--color-accent-ink)" strokeWidth={1.5} dot={false} {...ANIM} animationBegin={400} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}

// ---------------------------------------------------------------- gráficos
// Os gráficos animam quando entram na tela, não quando a página abre: assim a linha se desenha
// e a barra cresce à vista de quem rolou até ela. Respeita "reduzir movimento" do sistema.
// Tempos: linha 700 ms, barra 500 ms, troca de dados 300 ms; rótulos chegam depois do dado.
export const SEM_MOVIMENTO = typeof matchMedia !== 'undefined' && matchMedia('(prefers-reduced-motion: reduce)').matches
export const ANIM = { isAnimationActive: !SEM_MOVIMENTO, animationDuration: 700, animationEasing: 'ease-out' as const, animationBegin: 150 }
export const ANIM_BARRA = { ...ANIM, animationDuration: 500 }

const sempreVisivel = () => SEM_MOVIMENTO || typeof IntersectionObserver === 'undefined'

/** Diz se o elemento já entrou na tela (uma vez só). Na impressão, tudo conta como visto. */
export function useNaTela<T extends Element>(limiar = 0.25) {
  const ref = useRef<T>(null)
  const [visto, setVisto] = useState(sempreVisivel)
  useEffect(() => {
    if (visto) return
    const ver = () => setVisto(true)
    addEventListener('beforeprint', ver)
    const el = ref.current
    let io: IntersectionObserver | undefined
    if (el) {
      io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) ver() }, { threshold: limiar })
      io.observe(el)
    }
    return () => { io?.disconnect(); removeEventListener('beforeprint', ver) }
  }, [visto, limiar])
  return [ref, visto] as const
}

/** Monta o gráfico só quando ele aparece, guardando a altura para a página não pular. */
export function AoAparecer({ altura, children }: { altura: number | string; children: ReactNode }) {
  const [ref, visto] = useNaTela<HTMLDivElement>()
  return <div ref={ref} style={{ height: altura }}>{visto ? children : null}</div>
}

/** Segura as barras em CSS (.barra-cresce, .barra-cresce-x) paradas até o bloco aparecer. */
export function Revelar({ children, className = '' }: { children: ReactNode; className?: string }) {
  const [ref, visto] = useNaTela<HTMLDivElement>()
  return <div ref={ref} className={className} data-espera={visto ? undefined : ''}>{children}</div>
}

/** Número que sobe até o valor final quando `ativo` (600 ms, ease-out). */
export function useContagem(alvo: number | null, ms = 600, ativo = true) {
  const [v, setV] = useState(SEM_MOVIMENTO || alvo === null ? alvo : 0)
  useEffect(() => {
    if (alvo === null || SEM_MOVIMENTO) { setV(alvo); return }
    if (!ativo) return
    let raf = 0
    const t0 = performance.now()
    const passo = (t: number) => {
      const k = Math.min(1, (t - t0) / ms)
      setV(alvo * (1 - Math.pow(1 - k, 3)))
      if (k < 1) raf = requestAnimationFrame(passo)
    }
    raf = requestAnimationFrame(passo)
    return () => cancelAnimationFrame(raf)
  }, [alvo, ativo])
  return v
}
// Séries: verde Cutias, azul Araguari, ouro do brasão (escurecido p/ 3:1), neutro
const CORES = ['var(--color-accent-ink)', 'var(--color-apoio)', 'var(--color-ouro-ink)', 'var(--color-ink-3)']

export function GraficoSerie({ series, meta, unidade, altura = 240, rotulo }: {
  series: { nome: string; pontos: Ponto[] }[]; meta?: number | null; unidade?: string; altura?: number; rotulo: string
}) {
  const periodos = Array.from(new Set(series.flatMap((s) => s.pontos.map((p) => p.periodo))))
  const dados = periodos.map((p) => {
    const o: any = { p }
    series.forEach((s) => {
      const pt = s.pontos.find((x) => x.periodo === p)
      o[s.nome] = pt?.valor ?? null
      if (pt?.parcial) o.parcial = true
    })
    return o
  })
  const fmtV = (v: any) => (unidade === 'R$' ? new Intl.NumberFormat('pt-BR', { notation: 'compact', maximumFractionDigits: 1 }).format(v) : fmt(v, 0)) + (unidade === '%' ? '%' : '')
  return (
    <figure>
      <div role="img" aria-label={rotulo}>
        <AoAparecer altura={altura}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={dados} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--color-line)" />
            <XAxis dataKey="p" tickFormatter={competencia} tick={{ fontSize: 12, fill: 'var(--color-ink-3)' }} tickLine={false} axisLine={{ stroke: 'var(--color-line-strong)' }} minTickGap={16} />
            <YAxis tickFormatter={fmtV} tick={{ fontSize: 12, fill: 'var(--color-ink-3)' }} tickLine={false} axisLine={false} width={56} />
            <Tooltip formatter={(v: any) => fmtV(v)} labelFormatter={(l) => competencia(String(l))} contentStyle={{ borderRadius: 8, border: 'none', boxShadow: 'var(--shadow-pop)', fontSize: 13 }} itemStyle={{ color: 'var(--color-ink)' }} />
            {meta !== null && meta !== undefined && <ReferenceLine y={meta} stroke="var(--color-ink-3)" strokeDasharray="4 4" label={{ value: `Meta ${fmtV(meta)}`, position: 'insideTopRight', fontSize: 12, fill: 'var(--color-ink-2)' }} />}
            {series.map((s, k) => (
              <Line key={s.nome} type="monotone" dataKey={s.nome} stroke={CORES[k % CORES.length]} strokeWidth={2} dot={{ r: 2.5 }} connectNulls {...ANIM} animationBegin={ANIM.animationBegin + k * 150} />
            ))}
          </LineChart>
        </ResponsiveContainer>
        </AoAparecer>
      </div>
      {series.length > 1 && (
        <figcaption className="flex flex-wrap gap-x-4 gap-y-1 mt-2 text-caption text-ink-2">
          {series.map((s, k) => (
            <span key={s.nome} className="inline-flex items-center gap-1.5"><span className="inline-block w-3 h-0.5 shrink-0" style={{ background: CORES[k % CORES.length] }} />{s.nome}</span>
          ))}
        </figcaption>
      )}
    </figure>
  )
}

export function GraficoBarras({ dados, chave, valor, rotulo, altura = 260, formato }: { dados: any[]; chave: string; valor: string; rotulo: string; altura?: number; formato?: (v: number) => string }) {
  return (
    <div role="img" aria-label={rotulo}>
      <AoAparecer altura={altura}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={dados} layout="vertical" margin={{ top: 0, right: 24, bottom: 0, left: 0 }}>
          <CartesianGrid horizontal={false} stroke="var(--color-line)" />
          <XAxis type="number" tick={{ fontSize: 12, fill: 'var(--color-ink-3)' }} tickLine={false} axisLine={false} tickFormatter={(v) => (formato ? formato(v) : fmt(v))} />
          <YAxis type="category" dataKey={chave} width={170} tick={{ fontSize: 12, fill: 'var(--color-ink-2)' }} tickLine={false} axisLine={false} />
          <Tooltip formatter={(v: any) => (formato ? formato(v) : fmt(v))} contentStyle={{ borderRadius: 8, border: 'none', boxShadow: 'var(--shadow-pop)', fontSize: 13 }} itemStyle={{ color: 'var(--color-ink)' }} cursor={{ fill: 'var(--color-hover)' }} />
          <Bar dataKey={valor} fill="var(--color-accent-ink)" radius={[0, 4, 4, 0]} {...ANIM_BARRA} />
        </BarChart>
      </ResponsiveContainer>
      </AoAparecer>
    </div>
  )
}

// ---------------------------------------------------------------- abas
export function Abas<T extends string>({ abas, atual, onTroca, rotulo }: { abas: { id: T; nome: string }[]; atual: T; onTroca: (t: T) => void; rotulo: string }) {
  return (
    <div role="tablist" aria-label={rotulo} className="flex gap-1 overflow-x-auto border-b border-line -mx-1 px-1"
      onKeyDown={(e) => {
        const i = abas.findIndex((a) => a.id === atual)
        if (e.key === 'ArrowRight') onTroca(abas[(i + 1) % abas.length].id)
        if (e.key === 'ArrowLeft') onTroca(abas[(i - 1 + abas.length) % abas.length].id)
      }}>
      {abas.map((a) => (
        <button key={a.id} role="tab" aria-selected={a.id === atual} tabIndex={a.id === atual ? 0 : -1} onClick={() => onTroca(a.id)}
          className={`px-3 min-h-11 -mb-px border-b-2 whitespace-nowrap font-medium ${a.id === atual ? 'border-accent text-ink' : 'border-transparent text-ink-3 hover:text-ink-2'}`}>
          {a.nome}
        </button>
      ))}
    </div>
  )
}

export function Rolavel({ children, rotulo }: { children: ReactNode; rotulo: string }) {
  return (
    <div className="overflow-x-auto overscroll-x-contain" role="region" aria-label={`Tabela: ${rotulo}`} tabIndex={0}>
      {children}
    </div>
  )
}
