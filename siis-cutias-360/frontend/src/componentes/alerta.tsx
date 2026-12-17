import { FormEvent, useId, useState } from 'react'
import { Alerta, enviar, Fonte } from '../servicos/api'
import { NotaFonte, Prioridade, SeloDemo } from './ui'

export const INDICADOR_DO_ALERTA: Record<string, string> = {
  CRZ_VACINA: 'VAC_PENTA', CRZ_PRENATAL: 'PREV_PRENATAL', CRZ_CRONICOS: 'PREV_HIPERTENSAO', CRZ_CADASTRO: 'APS_CADASTRO_POP',
  CRZ_APLICACAO_SAUDE: 'FIN_ASPS', CRZ_PRESTACAO_CONTAS: 'PLAN_PENDENTES', CRZ_COMPRAS_PRECO: 'COMPRAS_ACIMA_REF',
  CRZ_PNCP_TRANSPARENCIA: 'COMPRAS_CONTRATOS_PNCP', CRZ_PECONHENTOS_SORO: 'PECONHENTOS_TAXA', CRZ_MALARIA_REGIONAL: 'MALARIA_AUTOCTONE',
  CRZ_QUALIDADE_REGISTRO: 'APS_CADASTRO_POP',
}
export const PODE_PLANEJAR = ['gestor', 'coord_aps', 'vigilancia', 'farmacia', 'planejamento']

export function CartaoAlerta({ a, aberto = false, podePlanejar, aoCriarPlano }: { a: Alerta; aberto?: boolean; podePlanejar?: boolean; aoCriarPlano?: () => void }) {
  const [form, setForm] = useState(false)
  const r = a.recomendacao
  return (
    <article className="card p-5 space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <Prioridade p={a.prioridade} />
        {a.real && <span className="text-caption text-ink-3">Dados oficiais</span>}
        {(!a.real || a.tem_demo) && <SeloDemo texto={a.real ? 'Parte fictícia' : 'Dado fictício'} />}
        <span className="text-caption text-ink-3 ms-auto">{a.territorio}</span>
      </div>
      <h3 className="text-section font-semibold leading-snug [text-wrap:balance]">{a.titulo}</h3>
      <p className="text-ink-2 max-w-[75ch]">{a.descricao}</p>
      <details className="group" open={aberto}>
        <summary className="link cursor-pointer list-none [&::-webkit-details-marker]:hidden inline-flex items-center gap-1">
          <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true" className="transition-transform group-open:rotate-90"><path d="M4 2.5L7.5 6 4 9.5" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" /></svg>
          Ver recomendação
        </summary>
        <div className="mt-3 space-y-4">
          <dl className="grid sm:grid-cols-2 gap-4">
            <div><dt className="rotulo">Situação</dt><dd className="mt-1">{r.situacao}</dd></div>
            <div><dt className="rotulo">Se nada for feito</dt><dd className="mt-1">{r.se_nada_for_feito}</dd></div>
          </dl>
          <div>
            <p className="rotulo mb-2">Opções</p>
            <ol className="space-y-2">
              {r.opcoes.map((o, k) => (
                <li key={k} className={`rounded-lg p-3 ${k === r.recomendada ? 'bg-accent-soft' : 'bg-sunken'}`}>
                  <p className="font-medium">{k === r.recomendada && <span className="text-accent-ink">Recomendada: </span>}{o.titulo}</p>
                  <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-0.5 text-caption text-ink-2 mt-1.5"><dt className="text-ink-3">Custo</dt><dd>{o.custo}</dd><dt className="text-ink-3">Prazo</dt><dd>{o.prazo}</dd><dt className="text-ink-3">Efeito</dt><dd>{o.efeito}</dd></dl>
                </li>
              ))}
            </ol>
          </div>
          <p className="text-caption text-ink-3">Fontes cruzadas: {a.fontes_cruzadas.join(', ')}. A recomendação é uma sugestão: quem decide é a gestão.</p>
          <div className="space-y-1">{r.fontes.map((f: Fonte, k: number) => <NotaFonte key={k} fonte={f} />)}</div>
          {podePlanejar && !form && <button className="btn" onClick={() => setForm(true)}>Criar plano de ação</button>}
          {form && <FormPlano a={a} aoFechar={() => setForm(false)} aoSalvar={() => { setForm(false); aoCriarPlano?.() }} />}
        </div>
      </details>
    </article>
  )
}

function FormPlano({ a, aoFechar, aoSalvar }: { a: Alerta; aoFechar: () => void; aoSalvar: () => void }) {
  const id = useId()
  const rec = a.recomendacao.opcoes[a.recomendacao.recomendada]
  const [titulo, setTitulo] = useState(rec?.titulo ?? a.titulo)
  const [acao, setAcao] = useState('')
  const [responsavel, setResponsavel] = useState('')
  const [prazo, setPrazo] = useState('')
  const [erro, setErro] = useState('')
  async function salvar(e: FormEvent) {
    e.preventDefault()
    try {
      await enviar('/planos', { alerta_codigo: a.codigo, titulo, acao, responsavel, prazo, indicador_codigo: INDICADOR_DO_ALERTA[a.codigo] ?? null })
      aoSalvar()
    } catch (err: any) {
      setErro(err.message)
    }
  }
  return (
    <form onSubmit={salvar} className="rounded-lg border border-line p-4 space-y-3" aria-labelledby={id}>
      <p id={id} className="font-medium">Novo plano de ação</p>
      <div>
        <label className="rotulo block mb-1" htmlFor={id + 't'}>O que será feito</label>
        <input id={id + 't'} className="campo w-full" value={titulo} onChange={(e) => setTitulo(e.target.value)} required />
      </div>
      <div>
        <label className="rotulo block mb-1" htmlFor={id + 'a'}>Como, onde e com quem</label>
        <textarea id={id + 'a'} className="campo w-full min-h-20" value={acao} onChange={(e) => setAcao(e.target.value)} required placeholder="Ex.: ACS das microáreas 11 a 15 visitam as famílias da lista até sexta" />
      </div>
      <div className="grid sm:grid-cols-2 gap-3">
        <div>
          <label className="rotulo block mb-1" htmlFor={id + 'r'}>Responsável</label>
          <input id={id + 'r'} className="campo w-full" value={responsavel} onChange={(e) => setResponsavel(e.target.value)} required placeholder="Ex.: Coordenação da APS" />
        </div>
        <div>
          <label className="rotulo block mb-1" htmlFor={id + 'p'}>Prazo</label>
          <input id={id + 'p'} type="date" className="campo w-full" value={prazo} onChange={(e) => setPrazo(e.target.value)} required />
        </div>
      </div>
      {INDICADOR_DO_ALERTA[a.codigo] && <p className="text-caption text-ink-3">O SIIS vai acompanhar o indicador {INDICADOR_DO_ALERTA[a.codigo]} para mostrar se a ação teve efeito.</p>}
      {erro && <p role="alert" className="text-bad">{erro}</p>}
      <div className="flex flex-wrap gap-2">
        <button className="btn btn-primario">Salvar plano</button>
        <button type="button" className="btn" onClick={aoFechar}>Cancelar</button>
      </div>
    </form>
  )
}
