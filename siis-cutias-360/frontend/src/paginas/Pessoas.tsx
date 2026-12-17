import { useMeta } from '../App'
import { CartaoAlerta, PODE_PLANEJAR } from '../componentes/alerta'
import { Estado, NotaFonte, Pagina, Revelar, Rolavel, Secao, SeloDemo, useDados } from '../componentes/ui'
import { Alerta, fmt, Fonte, Indicador, moeda } from '../servicos/api'

type Categoria = {
  categoria: string; vinculos_cnes: number; atendimentos_ano: number; por_vinculo_mes: number; possivel_sub_registro: boolean
  custo_mensal_demo: number | null; custo_por_atendimento_demo: number | null
}
type Dados = {
  indicadores: Indicador[]
  pessoas: { ano: string; meses: number; categorias: Categoria[]; parametros: { gatilho_sub_registro_mes: number; custo_mensal: Record<string, number> }; nota: string; fontes: Fonte[] }
  alertas: Alerta[]
}

export default function Pessoas() {
  const { meta } = useMeta()
  const { dados, erro } = useDados<Dados>('/m/m4/pessoas')
  if (!dados) return <Pagina titulo="Equipes e produtividade"><Estado erro={erro} carregando /></Pagina>
  const p = dados.pessoas
  const gatilho = p.parametros.gatilho_sub_registro_mes
  const escala = Math.max(gatilho, ...p.categorias.map((c) => c.por_vinculo_mes)) * 1.1
  const suspeitas = p.categorias.filter((c) => c.possivel_sub_registro)
  const pode = PODE_PLANEJAR.includes(meta!.usuario.perfil)
  return (
    <Pagina titulo="Equipes e produtividade" intro="Quantos profissionais o CNES registra no município e quantos atendimentos aparecem no SISAB por profissional. Serve para achar produção que foi feita e não foi registrada, não para avaliar pessoas.">
      <Secao titulo={`Atendimentos por vínculo por mês em ${p.ano}`}
        descricao={<>Atendimentos registrados no ano divididos pelos vínculos no CNES e por {p.meses} meses. A linha tracejada é o gatilho de conferência de {gatilho} por mês: um parâmetro local, ajustável, e <strong>não</strong> uma meta do Ministério da Saúde. Dados reais.</>}>
        {suspeitas.length > 0 && (
          <p className="mb-4 text-ink-2 max-w-[70ch]">
            <span className="font-semibold text-warn">{suspeitas.map((c) => c.categoria).join(' e ')}</span> ficam abaixo do gatilho.
            O mais comum é atendimento feito em papel ou fora do e-SUS APS que não chega ao SISAB, e isso também reduz o repasse do financiamento da APS.
          </p>
        )}
        <div className="hidden sm:grid grid-cols-[11rem_1fr_11rem] gap-x-4 mb-1 text-caption text-ink-3" aria-hidden="true">
          <span />
          <span className="relative h-4"><span className="absolute -translate-x-1/2 whitespace-nowrap" style={{ insetInlineStart: `${(gatilho / escala) * 100}%` }}>gatilho {gatilho}</span></span>
          <span />
        </div>
        <Revelar>
        <ul className="space-y-4" aria-label="Atendimentos por vínculo por mês, por categoria">
          {p.categorias.map((c, k) => (
            <li key={c.categoria} className="grid grid-cols-[1fr_auto] sm:grid-cols-[11rem_1fr_11rem] gap-x-4 gap-y-1 items-center">
              <div className="col-span-2 sm:col-span-1">
                <p className="font-medium">{c.categoria}</p>
                <p className="text-caption text-ink-3">{fmt(c.vinculos_cnes)} vínculos · {fmt(c.atendimentos_ano)} atendimentos</p>
              </div>
              <div className="relative h-7">
                <span className={`barra-cresce-x origin-left absolute inset-y-1 start-0 rounded-e-sm ${c.possivel_sub_registro ? 'bg-ouro-ink' : 'bg-accent-ink'}`}
                  style={{ width: `${(c.por_vinculo_mes / escala) * 100}%`, animationDelay: `${200 + k * 80}ms` }} />
                <span className="absolute inset-y-0 border-s-2 border-dashed border-ink-3" style={{ insetInlineStart: `${(gatilho / escala) * 100}%` }} aria-hidden="true" />
              </div>
              <p className="text-caption">
                <span className="num font-semibold text-body">{fmt(c.por_vinculo_mes, 1)}</span> <span className="text-ink-3">por mês</span>
                {c.possivel_sub_registro && <span className="block font-medium text-warn">possível sub-registro</span>}
              </p>
            </li>
          ))}
        </ul>
        </Revelar>
        <p className="text-caption text-ink-2 mt-4 max-w-[70ch]">{p.nota}</p>
        <div className="mt-2 space-y-1">{p.fontes.map((f) => <NotaFonte key={f.arquivo} fonte={f} />)}</div>
      </Secao>

      <Secao titulo="Custo da folha por atendimento" descricao="Quanto custa cada atendimento registrado, considerando só o salário. Quando o registro falha, o custo aparente sobe; por isso esta conta só vale depois de conferir o registro."
        acoes={<SeloDemo texto="Folha fictícia" />}>
        <Rolavel rotulo="Tabela de custo por atendimento">
          <table className="tabela demo-borda">
            <thead><tr><th>Categoria</th><th className="text-end">Vínculos (CNES)</th><th className="text-end">Atendimentos no ano (SISAB)</th><th className="text-end">Custo mensal por vínculo</th><th className="text-end">Custo por atendimento</th></tr></thead>
            <tbody>{p.categorias.map((c) => (
              <tr key={c.categoria}>
                <td className="font-medium">{c.categoria}</td>
                <td className="num text-end">{fmt(c.vinculos_cnes)}</td>
                <td className="num text-end">{fmt(c.atendimentos_ano)}</td>
                <td className="num text-end">{moeda(c.custo_mensal_demo)}</td>
                <td className="num text-end">{moeda(c.custo_por_atendimento_demo)}{c.possivel_sub_registro && <><br /><span className="text-caption text-warn">inflado pelo sub-registro</span></>}</td>
              </tr>
            ))}</tbody>
          </table>
        </Rolavel>
        <p className="text-caption text-ink-3 mt-2">Vínculos e atendimentos são reais; os salários são fictícios (<code>parametros/custos.yaml</code>). Na implantação, a folha vem do sistema de pessoal da Prefeitura.</p>
      </Secao>

      {dados.alertas.length > 0 && (
        <Secao titulo="O que pede decisão" descricao="A sugestão é do sistema; a decisão é da gestão.">
          <div className="grid gap-4">{dados.alertas.map((a) => <CartaoAlerta key={a.codigo} a={a} podePlanejar={pode} />)}</div>
        </Secao>
      )}
    </Pagina>
  )
}
