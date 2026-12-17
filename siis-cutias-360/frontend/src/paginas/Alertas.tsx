import { useState } from 'react'
import { useMeta } from '../App'
import { CartaoAlerta, PODE_PLANEJAR } from '../componentes/alerta'
import { Abas, Estado, Pagina, Rolavel, Secao, SeloDemo, useDados } from '../componentes/ui'
import { Alerta, data, enviar, fmt } from '../servicos/api'

type Plano = { id: number; alerta_codigo: string; titulo: string; acao: string; responsavel: string; prazo: string; situacao: string; indicador_codigo: string | null; valor_inicial: number | null; valor_atual?: number | null; verificacao?: string; vencido: boolean }
type Filtro = 'todos' | '1' | '2' | '3'
const SITUACOES = ['a iniciar', 'em andamento', 'concluído', 'cancelado']

export default function Alertas() {
  const { meta } = useMeta()
  const al = useDados<Alerta[]>('/alertas')
  const pl = useDados<Plano[]>('/planos')
  const [f, setF] = useState<Filtro>('todos')
  const pode = PODE_PLANEJAR.includes(meta!.usuario.perfil)
  if (!al.dados) return <Pagina titulo="Alertas e planos de ação"><Estado erro={al.erro} carregando /></Pagina>
  const lista = al.dados.filter((a) => f === 'todos' || String(a.prioridade) === f)
  const conta = (p: number) => al.dados!.filter((a) => a.prioridade === p).length
  async function mudar(id: number, situacao: string) {
    await enviar(`/planos/${id}`, { situacao }, 'PATCH')
    pl.recarregar()
  }
  return (
    <Pagina titulo="Alertas e planos de ação" intro="Cada alerta cruza duas ou mais fontes, explica o que acontece se nada for feito e sugere opções. A decisão é sempre da gestão; o plano criado passa a ser acompanhado pelo indicador.">
      <Secao titulo="Planos de ação" descricao="Planos criados a partir dos alertas. O SIIS compara o indicador de hoje com o do dia da criação." acoes={<SeloDemo texto="Planos fictícios" />}>
        {!pl.dados ? <Estado erro={pl.erro} carregando /> : pl.dados.length === 0 ? <p className="text-ink-3">Nenhum plano ainda. Abra a recomendação de um alerta abaixo e crie o primeiro.</p> : (
          <Rolavel rotulo="Planos de ação">
            <table className="tabela demo-borda">
              <thead><tr><th>Plano</th><th>Responsável</th><th>Prazo</th><th>Situação</th><th>Efeito no indicador</th></tr></thead>
              <tbody>{pl.dados.map((p) => (
                <tr key={p.id}>
                  <td><span className="font-medium">{p.titulo}</span><br /><span className="text-caption text-ink-3">{p.acao}</span></td>
                  <td>{p.responsavel}</td>
                  <td className="num whitespace-nowrap">{data(p.prazo)}{p.vencido && <><br /><span className="text-caption text-bad">Vencido</span></>}</td>
                  <td>{pode ? (
                    <select aria-label={`Situação do plano ${p.titulo}`} className="campo" value={p.situacao} onChange={(e) => mudar(p.id, e.target.value)}>{SITUACOES.map((s) => <option key={s}>{s}</option>)}</select>
                  ) : p.situacao}</td>
                  <td className="text-caption">{p.indicador_codigo ? <>{p.indicador_codigo}: <span className="num">{fmt(p.valor_inicial, 1)} → {fmt(p.valor_atual ?? p.valor_inicial, 1)}</span><br /><span className="text-ink-3">{p.verificacao ?? 'aguardando nova carga de dados'}</span></> : '–'}</td>
                </tr>
              ))}</tbody>
            </table>
          </Rolavel>
        )}
      </Secao>

      <Secao titulo="Alertas">
        <Abas rotulo="Filtrar por prioridade" atual={f} onTroca={setF} abas={[
          { id: 'todos', nome: `Todos (${al.dados.length})` }, { id: '1', nome: `Alta (${conta(1)})` }, { id: '2', nome: `Média (${conta(2)})` }, { id: '3', nome: `Baixa (${conta(3)})` },
        ]} />
        <div role="tabpanel" className="grid gap-4 mt-4">
          {lista.map((a) => <CartaoAlerta key={a.codigo} a={a} podePlanejar={pode} aoCriarPlano={pl.recarregar} />)}
          {!lista.length && <p className="text-ink-3">Nenhum alerta com essa prioridade.</p>}
        </div>
      </Secao>
    </Pagina>
  )
}
