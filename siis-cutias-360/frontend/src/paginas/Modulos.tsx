import { useState } from 'react'
import { useMeta } from '../App'
import { Estado, Pagina, useDados } from '../componentes/ui'
import { enviar } from '../servicos/api'

type Mod = { codigo: string; nome: string; versao: string; descricao: string; requer: string[]; conectores: string[]; telas: string[]; ativo: boolean }

export default function Modulos() {
  const { meta, recarregar: recarregarMeta } = useMeta()
  const { dados, erro, recarregar } = useDados<Mod[]>('/modulos')
  const [aviso, setAviso] = useState('')
  const pode = ['admin_ti', 'gestor'].includes(meta!.usuario.perfil) && meta!.modo_demo
  async function alternar(m: Mod) {
    setAviso('')
    try {
      await enviar(`/modulos/${m.codigo}`, { ativo: !m.ativo })
      recarregar(); recarregarMeta()
    } catch (e: any) { setAviso(e.message) }
  }
  return (
    <Pagina titulo="Módulos" intro="O SIIS é vendido por partes. A Plataforma Base é obrigatória; os módulos se somam a ela. Na demonstração, ligue e desligue para ver telas, alertas e relatórios mudarem.">
      {aviso && <p role="alert" className="card p-4 text-bad">{aviso}</p>}
      {!dados ? <Estado erro={erro} carregando /> : (
        <ul className="grid gap-4 md:grid-cols-2">{dados.map((m) => (
          <li key={m.codigo} className={`card p-5 flex flex-col gap-2 ${m.ativo ? '' : 'bg-sunken'}`}>
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0"><p className="text-caption text-ink-3 num">{m.codigo} · versão {m.versao}</p><h2 className="text-section font-semibold leading-snug">{m.nome}</h2></div>
              <span className={`shrink-0 rounded-full px-2 py-0.5 text-caption font-medium ${m.ativo ? 'text-good bg-good-soft' : 'text-ink-3 bg-hover'}`}>{m.ativo ? 'Contratado' : 'Não contratado'}</span>
            </div>
            <p className="text-ink-2">{m.descricao}</p>
            {m.conectores?.length > 0 && <p className="text-caption text-ink-3">Lê de: {m.conectores.join(', ')}</p>}
            {m.requer?.length > 0 && <p className="text-caption text-ink-3">Depende de: {m.requer.join(', ')}</p>}
            {pode && m.codigo !== 'BASE' && <button className="btn mt-auto self-start" onClick={() => alternar(m)}>{m.ativo ? 'Desligar na demonstração' : 'Ligar na demonstração'}</button>}
          </li>
        ))}</ul>
      )}
    </Pagina>
  )
}
