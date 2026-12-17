import { FormEvent, useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { useMeta } from '../App'
import { CartaoAlerta } from '../componentes/alerta'
import { Estado, Pagina, Secao, Semaforo, useDados } from '../componentes/ui'
import { Alerta, baixar, data, enviar, Indicador, valorIndicador } from '../servicos/api'

type Plano = { id: number; titulo: string; responsavel: string; prazo: string; situacao: string; verificacao?: string; vencido: boolean }
type Dados = { pauta: string[]; alertas: Alerta[]; planos: Plano[]; decisoes: { data: string; texto: string; responsavel: string }[]; indicadores: Indicador[] }
const PODE_DECIDIR = ['gestor', 'coord_aps', 'vigilancia', 'planejamento']

export default function Sala() {
  const telao = useLocation().search.includes('telao')
  const { dados, erro, recarregar } = useDados<Dados>('/m/m8/sala')
  if (!dados) return <Pagina titulo="Sala de inteligência"><Estado erro={erro} carregando /></Pagina>
  return telao ? <Telao d={dados} /> : <Reuniao d={dados} recarregar={recarregar} />
}

function Reuniao({ d, recarregar }: { d: Dados; recarregar: () => void }) {
  const { meta } = useMeta()
  const [aviso, setAviso] = useState('')
  const [texto, setTexto] = useState('')
  const [resp, setResp] = useState('')
  const [erro, setErro] = useState('')
  async function decidir(e: FormEvent) {
    e.preventDefault()
    try { await enviar('/m/m8/decisoes', { texto, responsavel: resp }); setTexto(''); setResp(''); recarregar() } catch (err: any) { setErro(err.message) }
  }
  return (
    <Pagina titulo="Sala de inteligência" intro="Roteiro da reunião semanal da gestão: pauta gerada a partir dos alertas, decisões registradas e ata pronta para assinar."
      acoes={<><a className="btn btn-primario" href="#/sala?telao=1">Abrir no telão</a><button className="btn" onClick={() => baixar('/m/m8/ata.docx', 'ata-sala-de-inteligencia.docx').catch((e) => setAviso(e.message))}>Baixar minuta da ata</button></>}>
      {aviso && <p role="status" className="card p-4 text-ink-2">{aviso}</p>}
      <Secao titulo="Pauta sugerida">
        <ol className="card divide-y divide-line">{d.pauta.map((p, k) => <li key={k} className="flex gap-3 px-4 py-3"><span className="num text-ink-3 w-5 shrink-0">{k + 1}.</span><span>{p}</span></li>)}</ol>
      </Secao>
      <Secao titulo="Planos de ação em andamento">
        <ul className="grid gap-3 sm:grid-cols-2">{d.planos.map((p) => (
          <li key={p.id} className="card p-4"><p className="font-medium">{p.titulo}</p><p className="text-caption text-ink-2 mt-1">{p.responsavel} · prazo {data(p.prazo)} · {p.situacao}{p.verificacao ? ` · ${p.verificacao}` : ''}</p>{p.vencido && <p className="text-caption text-bad mt-1">Prazo vencido</p>}</li>
        ))}</ul>
      </Secao>
      <Secao titulo="Decisões desta reunião" descricao="Entram na ata. Registre o que foi decidido e quem responde.">
        {d.decisoes.length > 0 && <ul className="card divide-y divide-line mb-3">{d.decisoes.map((x, k) => <li key={k} className="px-4 py-3"><p>{x.texto}</p><p className="text-caption text-ink-3">{x.responsavel} · {data(x.data)}</p></li>)}</ul>}
        {PODE_DECIDIR.includes(meta!.usuario.perfil) ? (
          <form onSubmit={decidir} className="card p-4 grid sm:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_auto] gap-3 items-end">
            <div><label htmlFor="dec" className="rotulo block mb-1">Decisão</label><input id="dec" className="campo w-full" value={texto} onChange={(e) => setTexto(e.target.value)} required placeholder="Ex.: Fazer mutirão de vacinação no sábado" /></div>
            <div><label htmlFor="resp" className="rotulo block mb-1">Responsável</label><input id="resp" className="campo w-full" value={resp} onChange={(e) => setResp(e.target.value)} required /></div>
            <button className="btn">Registrar decisão</button>
            {erro && <p role="alert" className="text-bad sm:col-span-3">{erro}</p>}
          </form>
        ) : <p className="text-ink-3">Seu perfil acompanha a reunião, mas não registra decisões.</p>}
      </Secao>
      <Secao titulo="Alertas para discutir">
        <div className="grid gap-4">{d.alertas.slice(0, 4).map((a) => <CartaoAlerta key={a.codigo} a={a} />)}</div>
      </Secao>
    </Pagina>
  )
}

function Telao({ d }: { d: Dados }) {
  const telas = [{ tipo: 'indicadores' as const }, ...d.alertas.slice(0, 6).map((a) => ({ tipo: 'alerta' as const, a }))]
  const [i, setI] = useState(0)
  const [pausado, setPausado] = useState(() => matchMedia('(prefers-reduced-motion: reduce)').matches)
  useEffect(() => {
    document.title = 'Telão · SIIS Cutias 360'
    if (pausado) return
    const t = setInterval(() => setI((x) => (x + 1) % telas.length), 15000)
    return () => clearInterval(t)
  }, [pausado, telas.length])
  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if (e.key === 'ArrowRight') setI((x) => (x + 1) % telas.length)
      if (e.key === 'ArrowLeft') setI((x) => (x - 1 + telas.length) % telas.length)
      if (e.key === ' ') { e.preventDefault(); setPausado((p) => !p) }
    }
    addEventListener('keydown', k)
    return () => removeEventListener('keydown', k)
  }, [telas.length])
  const t = telas[i]
  return (
    <div className="sala-telao bg-sunken min-h-[calc(100dvh-30px)] flex flex-col px-[4vw] py-[3vh]">
      <header className="flex flex-wrap items-center justify-between gap-4 mb-[3vh]">
        <h1 className="text-[1.25rem] font-semibold">SIIS Cutias 360 · Sala de inteligência</h1>
        <div className="flex flex-wrap items-center gap-2">
          <span className="num opacity-70 me-2" aria-live="polite">{i + 1} de {telas.length}</span>
          <button className="btn" onClick={() => setI((i - 1 + telas.length) % telas.length)} aria-label="Tela anterior">Anterior</button>
          <button className="btn" onClick={() => setPausado(!pausado)}>{pausado ? 'Retomar' : 'Pausar'}</button>
          <button className="btn" onClick={() => setI((i + 1) % telas.length)} aria-label="Próxima tela">Próxima</button>
          <a className="btn" href="#/sala">Sair do telão</a>
        </div>
      </header>
      {t.tipo === 'indicadores' ? (
        <div className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,300px),1fr))] gap-[2vw] flex-1 content-start">
          {d.indicadores.slice(0, 8).map((x) => (
            <div key={x.codigo} className="rounded-xl bg-surface p-[1.5vw]">
              <p className="text-ink-2 text-[1.125rem] leading-snug">{x.nome}</p>
              <p className="num text-wall font-semibold leading-tight mt-2">{valorIndicador(x)}</p>
              <p className="text-ink-3 num mt-1">{String(x.atual.periodo)}</p>
              <div className="mt-2"><Semaforo s={x.semaforo} /></div>
            </div>
          ))}
        </div>
      ) : (
        <div className="flex-1 max-w-[70rem] [&_h3]:text-[2rem] [&_p]:text-[1.25rem]">
          <CartaoAlerta a={t.a} aberto />
        </div>
      )}
      <p className="text-caption opacity-70 mt-[2vh]">Use as setas do teclado para navegar e a barra de espaço para pausar. Muda sozinho a cada 15 segundos.</p>
    </div>
  )
}

