import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useMeta } from '../App'
import { CartaoAlerta, PODE_PLANEJAR } from '../componentes/alerta'
import { ANIM, AoAparecer, Estado, GraficoBarras, GraficoSerie, NotaFonte, Pagina, Secao, SeloDemo, useContagem, useDados, useNaTela } from '../componentes/ui'
import { Alerta, competencia, fmt, Fonte, Indicador, moeda } from '../servicos/api'

type Mes = { competencia: string; litros: number; uso: number; taxa: number; fora: boolean }
type Veiculo = {
  id: number; identificacao: string; tipo: string; uso: string; combustivel: string; medida: 'km' | 'hora'
  media: number; desvio: number; limite: number; ultimo: Mes; fora_do_padrao: boolean; variacao_pct: number
  excesso_litros: number; excesso_reais: number; gasto_12m: number; meses: Mes[]
}
type Especialidade = { especialidade: string; viagens: number; custo: number; fracao: number }
type Dados = {
  indicadores: Indicador[]
  gasto: {
    ano: number; despesa_liquidada: number; despesa_atencao_basica: number | null; populacao_siconfi: number; por_habitante: number; atendimentos_aps: number
    por_atendimento_aps: number; producao: Record<string, number>; nota: string; fontes: Fonte[]
  } | null
  frota: { veiculos: Veiculo[]; parametros: { meses_base: number; desvios: number; preco_litro: Record<string, any> }; metodo: string }
  tfd: {
    especialidades: Especialidade[]; total_viagens_12m: number; total_custo_12m: number; serie: { periodo: string; viagens: number; custo: number }[]
    concentrada: Especialidade[]; parametros: { custo_viagem: Record<string, number>; limite_concentracao: number }
  }
  alertas: Alerta[]
}

// Consumo por km fica legível como litros a cada 100 km; barco e voadeira, por hora de motor.
const escala = (v: Veiculo) => (v.medida === 'km' ? 100 : 1)
const unidadeTaxa = (v: Veiculo) => (v.medida === 'km' ? 'L/100 km' : 'L/hora')

function Cifra({ rotulo, valor, formato, detalhe }: { rotulo: string; valor: number; formato: (v: number) => string; detalhe?: string }) {
  const [ref, visto] = useNaTela<HTMLDivElement>(0.4)
  const v = useContagem(valor, 600, visto)
  return (
    <div ref={ref} className="p-4">
      <p className="text-caption text-ink-3">{rotulo}</p>
      <p className="num text-figure font-semibold">{formato(v ?? valor)}</p>
      {detalhe && <p className="text-caption text-ink-3 mt-0.5">{detalhe}</p>}
    </div>
  )
}

function Ponto(props: any) {
  const { cx, cy, payload } = props
  if (cx === undefined || cy === undefined) return null
  return payload.fora
    ? <g><circle className="pulso-fora" cx={cx} cy={cy} r={5} fill="none" stroke="var(--color-bad)" strokeWidth={2} /><circle cx={cx} cy={cy} r={5} fill="var(--color-bad)" stroke="var(--color-surface)" strokeWidth={2} /></g>
    : <circle cx={cx} cy={cy} r={2.5} fill="var(--color-accent-ink)" />
}

function Diagrama({ v }: { v: Veiculo }) {
  const k = escala(v)
  // Só a base (12 meses anteriores) e o último mês: é exatamente o que as linhas de média e limite descrevem.
  const janela = v.meses.slice(-13)
  const dados = janela.map((m, i) => ({ ...m, fora: i === janela.length - 1 && v.fora_do_padrao, base: i < janela.length - 1, valor: +(m.taxa * k).toFixed(3) }))
  const media = v.media * k
  const limite = v.limite * k
  const valores = dados.map((d) => d.valor).concat([limite])
  const min = Math.min(...valores), max = Math.max(...valores)
  const folga = (max - min) * 0.15 || 1
  const f = (x: number) => fmt(x, 1)
  return (
    <article className={`card p-4 ${v.fora_do_padrao ? 'ring-1 ring-bad/40' : ''}`}>
      <header className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="font-semibold">{v.identificacao}</h3>
          <p className="text-caption text-ink-3">{v.uso} · {v.combustivel}</p>
        </div>
        {v.fora_do_padrao
          ? <span className="inline-flex rounded-full px-2 py-0.5 text-caption font-medium text-bad bg-bad-soft whitespace-nowrap">Fora do padrão</span>
          : <span className="inline-flex rounded-full px-2 py-0.5 text-caption font-medium text-ink-3 bg-sunken whitespace-nowrap">Dentro do padrão</span>}
      </header>
      <p className="text-caption text-ink-2 mt-2">
        Em {competencia(v.ultimo.competencia)}: <span className="num font-semibold text-ink">{f(v.ultimo.taxa * k)} {unidadeTaxa(v)}</span>
        {' '}({v.variacao_pct > 0 ? '+' : ''}{fmt(v.variacao_pct, 0)}% sobre a média de {f(media)})
        {v.fora_do_padrao && <> · excesso de <span className="num font-semibold text-bad">{fmt(v.excesso_litros, 0)} L ({moeda(v.excesso_reais)})</span></>}
      </p>
      <div className="mt-3" role="img" aria-label={`Consumo de ${v.identificacao} em ${unidadeTaxa(v)} por mês, com média ${f(media)} e limite ${f(limite)}. Último mês: ${f(v.ultimo.taxa * k)}.`}>
        <AoAparecer altura={170}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={dados} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--color-line)" />
            <XAxis dataKey="competencia" tickFormatter={competencia} tick={{ fontSize: 11, fill: 'var(--color-ink-3)' }} tickLine={false} axisLine={{ stroke: 'var(--color-line-strong)' }} minTickGap={20} />
            <YAxis domain={[Math.max(0, min - folga), max + folga]} tickFormatter={(x) => fmt(x, 1)} tick={{ fontSize: 11, fill: 'var(--color-ink-3)' }} tickLine={false} axisLine={false} width={40} />
            <Tooltip
              formatter={(x: any) => [`${fmt(x, 2)} ${unidadeTaxa(v)}`, 'Consumo']}
              labelFormatter={(l, p: any) => `${competencia(String(l))}${p?.[0]?.payload?.base ? ' · mês da base' : p?.[0]?.payload?.fora ? ' · fora do padrão' : ' · mês avaliado'}`}
              contentStyle={{ borderRadius: 8, border: 'none', boxShadow: 'var(--shadow-pop)', fontSize: 13 }} itemStyle={{ color: 'var(--color-ink)' }} />
            <ReferenceLine y={media} stroke="var(--color-ink-3)" strokeDasharray="4 4" label={{ value: 'Média', position: 'insideBottomRight', fontSize: 11, fill: 'var(--color-ink-2)' }} />
            <ReferenceLine y={limite} stroke="var(--color-bad)" strokeDasharray="2 3" label={{ value: 'Limite', position: 'insideTopLeft', fontSize: 11, fill: 'var(--color-bad)' }} />
            <Line type="linear" dataKey="valor" stroke="var(--color-accent-ink)" strokeWidth={2} dot={<Ponto />} activeDot={{ r: 5 }} {...ANIM} />
          </LineChart>
        </ResponsiveContainer>
        </AoAparecer>
      </div>
      <p className="text-caption text-ink-3 mt-2">Gasto nos últimos 12 meses: <span className="num text-ink-2">{moeda(v.gasto_12m)}</span></p>
    </article>
  )
}

export default function Custos() {
  const { meta } = useMeta()
  const { dados, erro } = useDados<Dados>('/m/m5/custos')
  if (!dados) return <Pagina titulo="Custos, frota e TFD"><Estado erro={erro} carregando /></Pagina>
  const { gasto, frota, tfd } = dados
  const pode = PODE_PLANEJAR.includes(meta!.usuario.perfil)
  const foraDoPadrao = frota.veiculos.filter((v) => v.fora_do_padrao)
  const pct = (x: number) => `${fmt(x * 100, 0)}%`
  return (
    <Pagina titulo="Custos, frota e TFD" intro="Quanto a saúde custa por habitante e por atendimento, se algum veículo está gastando combustível demais e para onde vão as viagens de tratamento fora do município.">
      {gasto && (
        <Secao titulo={`Quanto a saúde custou em ${gasto.ano}`} descricao="Despesa liquidada na função Saúde e na subfunção Atenção Básica, declarada pelo próprio município ao Tesouro Nacional. Dado real.">
          <div className="card grid sm:grid-cols-3 grade-kpi">
            <Cifra rotulo="Despesa liquidada com saúde" valor={gasto.despesa_liquidada} formato={(x) => moeda(x, true)} detalhe={`População usada: ${fmt(gasto.populacao_siconfi)} habitantes`} />
            <Cifra rotulo="Por habitante no ano" valor={gasto.por_habitante} formato={(x) => moeda(x)} />
            <Cifra rotulo="Atenção Básica por atendimento" valor={gasto.por_atendimento_aps} formato={(x) => moeda(x)} detalhe={gasto.despesa_atencao_basica ? `${moeda(gasto.despesa_atencao_basica, true)} da Atenção Básica ÷ ${fmt(gasto.atendimentos_aps)} atendimentos individuais e odontológicos no SISAB` : 'Sem a subfunção Atenção Básica no RREO deste ano'} />
          </div>
          <p className="text-caption text-ink-2 mt-3 max-w-[70ch]">{gasto.nota}</p>
          <div className="mt-2 space-y-1">{gasto.fontes.map((f) => <NotaFonte key={f.arquivo} fonte={f} />)}</div>
        </Secao>
      )}

      <Secao titulo="Combustível da frota" descricao={<>{frota.metodo} Cada gráfico mostra os 12 meses da base e o último mês; o ponto vermelho é o último mês acima do limite.</>}
        acoes={<SeloDemo texto="Frota fictícia" />}>
        {foraDoPadrao.length > 0 && (
          <p className="mb-3 text-ink-2">
            <span className="font-semibold text-bad">{foraDoPadrao.length === 1 ? '1 veículo' : `${foraDoPadrao.length} veículos`} fora do padrão no último mês:</span>{' '}
            {foraDoPadrao.map((v) => v.identificacao).join(', ')}. Excesso estimado de {moeda(foraDoPadrao.reduce((s, v) => s + v.excesso_reais, 0))}.
          </p>
        )}
        <div className="grid md:grid-cols-2 gap-4 demo-borda">
          {[...frota.veiculos].sort((a, b) => Number(b.fora_do_padrao) - Number(a.fora_do_padrao)).map((v) => <Diagrama key={v.id} v={v} />)}
        </div>
        <p className="text-caption text-ink-3 mt-3">
          Preço do litro usado no exemplo: diesel {moeda(frota.parametros.preco_litro.diesel)}, gasolina {moeda(frota.parametros.preco_litro.gasolina)} (parâmetro fictício, ajustável em <code>parametros/custos.yaml</code>).
          Na implantação, o consumo vem das notas de abastecimento e do diário de bordo de cada veículo.
        </p>
      </Secao>

      <Secao titulo="Tratamento fora do domicílio (TFD)" descricao="Viagens pagas pelo município para consultas e tratamentos em Macapá e Belém nos últimos 12 meses."
        acoes={<SeloDemo texto="Viagens fictícias" />}>
        <div className="card grid sm:grid-cols-3 grade-kpi demo-borda">
          <Cifra rotulo="Viagens em 12 meses" valor={tfd.total_viagens_12m} formato={(x) => fmt(Math.round(x))} />
          <Cifra rotulo="Custo estimado em 12 meses" valor={tfd.total_custo_12m} formato={(x) => moeda(x, true)} detalhe={`Macapá ${moeda(tfd.parametros.custo_viagem['Macapá'])} e Belém ${moeda(tfd.parametros.custo_viagem['Belém'])} por viagem`} />
          <Cifra rotulo="Maior especialidade" valor={tfd.especialidades[0]?.fracao * 100} formato={(x) => `${fmt(x, 0)}%`} detalhe={`${tfd.especialidades[0]?.especialidade}, das viagens`} />
        </div>
        {tfd.concentrada.length > 0 && (
          <p className="mt-3 text-ink-2 max-w-[70ch]">
            <span className="font-semibold text-warn">{tfd.concentrada.map((e) => e.especialidade).join(', ')}</span> passa{tfd.concentrada.length > 1 ? 'm' : ''} de {pct(tfd.parametros.limite_concentracao)} das viagens.
            Quando uma especialidade concentra tanto, vale avaliar um mutirão ou atendimento itinerante no próprio município.
          </p>
        )}
        <div className="grid lg:grid-cols-2 gap-6 mt-4">
          <div>
            <h3 className="text-ink-2 font-semibold mb-2">Viagens por especialidade</h3>
            <GraficoBarras dados={tfd.especialidades} chave="especialidade" valor="viagens" rotulo={`Viagens por especialidade: ${tfd.especialidades.map((e) => `${e.especialidade} ${e.viagens}`).join(', ')}`} altura={240} />
          </div>
          <div>
            <h3 className="text-ink-2 font-semibold mb-2">Viagens por mês</h3>
            <GraficoSerie series={[{ nome: 'Viagens', pontos: tfd.serie.map((s) => ({ periodo: s.periodo, valor: s.viagens })) }]} rotulo="Viagens de TFD por mês nos últimos 24 meses" altura={240} />
          </div>
        </div>
      </Secao>

      {dados.alertas.length > 0 && (
        <Secao titulo="O que pede decisão" descricao="Alertas gerados pelas regras de cruzamento deste módulo. A sugestão é do sistema; a decisão é da gestão.">
          <div className="grid gap-4">{dados.alertas.map((a) => <CartaoAlerta key={a.codigo} a={a} podePlanejar={pode} />)}</div>
        </Secao>
      )}
    </Pagina>
  )
}
