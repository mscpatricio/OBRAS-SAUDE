import { useState } from 'react'
import { Estado, Pagina, useDados } from '../componentes/ui'
import { baixar } from '../servicos/api'

type Rel = { codigo: string; nome: string; periodicidade: string; modulos: string[]; descricao: string }

export default function Relatorios() {
  const { dados, erro } = useDados<Rel[]>('/relatorios')
  const [gerando, setGerando] = useState('')
  const [falha, setFalha] = useState('')
  async function gerar(r: Rel) {
    setGerando(r.codigo); setFalha('')
    try { await baixar(`/relatorios/${r.codigo}.docx`, `${r.codigo}.docx`) } catch (e: any) { setFalha(e.message) } finally { setGerando('') }
  }
  return (
    <Pagina titulo="Relatórios" intro="Documentos em Word, prontos para revisar e assinar. Todos saem marcados como minuta: o sistema redige, a gestão confere e aprova.">
      {!dados ? <Estado erro={erro} carregando /> : (
        <ul className="grid gap-4 sm:grid-cols-2">{dados.map((r) => (
          <li key={r.codigo} className="card p-5 flex flex-col gap-2">
            <h2 className="text-section font-semibold">{r.nome}</h2>
            <p className="text-caption text-ink-3">{r.periodicidade} · módulos {r.modulos.join(', ')}</p>
            <p className="text-ink-2">{r.descricao}</p>
            <button className="btn mt-auto self-start" onClick={() => gerar(r)} disabled={!!gerando}>{gerando === r.codigo ? 'Gerando…' : 'Baixar em Word'}</button>
          </li>
        ))}</ul>
      )}
      {falha && <p role="alert" className="text-bad">{falha}</p>}
    </Pagina>
  )
}
