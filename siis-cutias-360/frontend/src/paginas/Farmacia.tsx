import { useState } from 'react'
import { Estado, NotaFonte, Pagina, Rolavel, Secao, SeloDemo, useDados } from '../componentes/ui'
import { data, fmt, Fonte, moeda } from '../servicos/api'

type Item = {
  item: string; unidade: string; saldo: number; consumo_mensal_previsto: number; faixa_consumo: [number, number]; cobertura_dias: number
  ponto_pedido: number; validade_lote: string; dias_para_vencer: number; perda_estimada: number; sugestao_compra: Record<string, number>
  preco_ref: number | null; origem: string; valor_sugestao_6m: number | null; situacao: string; prazo_modalidade_dias: number
}
type Dados = { itens: Item[]; parametros: { prazo_por_modalidade_dias: Record<string, number>; estoque_seguranca_dias: number; horizonte_compra_meses: number[] }; referencia: any[]; fonte_referencia: Fonte }

const ORDEM: Record<string, number> = { 'ruptura iminente': 0, 'pedir agora': 1, 'risco de vencimento': 2, ok: 3 }
const ESTILO: Record<string, string> = { 'ruptura iminente': 'text-bad bg-bad-soft', 'pedir agora': 'text-warn bg-warn-soft', 'risco de vencimento': 'text-warn bg-warn-soft', ok: 'text-ink-3 bg-sunken' }

export default function Farmacia() {
  const { dados, erro } = useDados<Dados>('/m/m3/farmacia')
  const [horizonte, setHorizonte] = useState('6')
  if (!dados) return <Pagina titulo="Farmácia"><Estado erro={erro} carregando /></Pagina>
  const itens = [...dados.itens].sort((a, b) => (ORDEM[a.situacao] ?? 9) - (ORDEM[b.situacao] ?? 9) || a.cobertura_dias - b.cobertura_dias)
  const criticos = itens.filter((i) => i.situacao !== 'ok')
  const totalCompra = itens.reduce((s, i) => s + (i.situacao !== 'ok' && i.preco_ref ? i.sugestao_compra[horizonte] * i.preco_ref : 0), 0)
  return (
    <Pagina titulo="Farmácia" intro="Estoque, previsão de consumo e o que precisa ser comprado antes que falte, considerando o prazo de cada modalidade de compra.">
      <div className="grid sm:grid-cols-3 gap-4">
        <div className="card p-4"><p className="text-caption text-ink-3">Itens que precisam de ação</p><p className="num text-figure font-semibold">{criticos.length} <span className="text-caption font-normal text-ink-3">de {itens.length}</span></p></div>
        <div className="card p-4"><p className="text-caption text-ink-3">Acabam em menos de {dados.parametros.estoque_seguranca_dias} dias</p><p className="num text-figure font-semibold text-bad">{itens.filter((i) => i.situacao === 'ruptura iminente').length}</p></div>
        <div className="card p-4"><p className="text-caption text-ink-3">Compra sugerida ({horizonte} meses, preço de referência)</p><p className="num text-figure font-semibold">{moeda(totalCompra, true)}</p></div>
      </div>

      <Secao titulo="Estoque e compra sugerida" descricao="O estoque é fictício. Os preços de referência são reais: mediana paga em pregões da região Norte." acoes={
        <div className="flex items-center gap-2"><SeloDemo texto="Estoque fictício" />
          <label htmlFor="hz" className="text-caption text-ink-3">Comprar para</label>
          <select id="hz" className="campo" value={horizonte} onChange={(e) => setHorizonte(e.target.value)}>{dados.parametros.horizonte_compra_meses.map((h) => <option key={h} value={String(h)}>{h} meses</option>)}</select>
        </div>}>
        <Rolavel rotulo="Tabela de estoque">
          <table className="tabela demo-borda">
            <thead><tr><th>Item</th><th>Situação</th><th className="text-end">Saldo</th><th className="text-end">Consumo por mês</th><th className="text-end">Dura</th><th>Validade do lote</th><th className="text-end">Comprar</th><th className="text-end">Valor estimado</th></tr></thead>
            <tbody>{itens.map((i) => (
              <tr key={i.item}>
                <td><span className="font-medium">{i.item}</span><br /><span className="text-caption text-ink-3">{i.unidade}, {i.origem.toLowerCase()}</span></td>
                <td><span className={`inline-flex rounded-full px-2 py-0.5 text-caption font-medium whitespace-nowrap ${ESTILO[i.situacao] ?? ''}`}>{i.situacao === 'ok' ? 'Estoque suficiente' : i.situacao[0].toUpperCase() + i.situacao.slice(1)}</span></td>
                <td className="num text-end">{fmt(i.saldo)}</td>
                <td className="num text-end">{fmt(i.consumo_mensal_previsto)}<br /><span className="text-caption text-ink-3">{fmt(i.faixa_consumo[0])} a {fmt(i.faixa_consumo[1])}</span></td>
                <td className="num text-end">{fmt(i.cobertura_dias)} dias</td>
                <td className="num">{data(i.validade_lote)}{i.perda_estimada > 0 && <><br /><span className="text-caption text-bad">Perda estimada: {fmt(i.perda_estimada)}</span></>}</td>
                <td className="num text-end">{i.situacao === 'ok' ? '–' : fmt(i.sugestao_compra[horizonte])}</td>
                <td className="num text-end">{i.situacao === 'ok' || !i.preco_ref ? '–' : moeda(i.sugestao_compra[horizonte] * i.preco_ref)}</td>
              </tr>
            ))}</tbody>
          </table>
        </Rolavel>
        <p className="text-caption text-ink-3 mt-2">“Pedir agora” significa que o estoque não dura até o fim do prazo da compra ({Object.entries(dados.parametros.prazo_por_modalidade_dias).map(([k, v]) => `${k.replace('_', ' ')}: ${v} dias`).join('; ')}). Os prazos são parâmetros ajustáveis.</p>
        <div className="mt-2"><NotaFonte fonte={dados.fonte_referencia} /></div>
      </Secao>
    </Pagina>
  )
}
