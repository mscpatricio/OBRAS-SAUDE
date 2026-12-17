import { Estado, GraficoBarras, GraficoSerie, Kpi, NotaFonte, Pagina, Secao, useDados } from '../componentes/ui'
import { Fonte, Indicador } from '../servicos/api'

type Dados = { internacoes: Indicador; producao: Indicador; ano_capitulos: number; capitulos: { capitulo: string; valor: number }[]; fonte: Fonte }

export default function Regulacao() {
  const { dados, erro } = useDados<Dados>('/m/m7/regulacao')
  if (!dados) return <Pagina titulo="Rede e regulação"><Estado erro={erro} carregando /></Pagina>
  const caps = dados.capitulos.map((c) => ({ ...c, capitulo: c.capitulo.replace(/^[IVXL]+\.\s+/, '') }))
  return (
    <Pagina titulo="Rede e regulação" intro="Internações de moradores de Cutias e produção ambulatorial registrada. Fila de regulação (SISREG) entra quando o município liberar o acesso.">
      <Secao titulo="Resumo"><div className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,250px),1fr))] grade-kpi">
        <Kpi i={dados.internacoes} compacto /><Kpi i={dados.producao} compacto />
      </div></Secao>
      <div className="grid lg:grid-cols-2 gap-6">
        <Secao titulo="Internações por ano"><div className="card p-5"><GraficoSerie rotulo="Internações por ano" series={[{ nome: 'Internações', pontos: dados.internacoes.serie }]} altura={220} /></div></Secao>
        <Secao titulo="Produção ambulatorial por ano" descricao="Sem registros entre 2018 e 2020: falha de envio ao SIA."><div className="card p-5"><GraficoSerie rotulo="Produção ambulatorial por ano" series={[{ nome: 'Procedimentos', pontos: dados.producao.serie }]} altura={220} /></div></Secao>
      </div>
      <Secao titulo={`Motivos de internação em ${dados.ano_capitulos}`} descricao="Capítulos da CID-10.">
        <div className="card p-5"><GraficoBarras dados={caps} chave="capitulo" valor="valor" rotulo="Internações por capítulo da CID" altura={Math.max(220, caps.length * 34)} /><div className="mt-2"><NotaFonte fonte={dados.fonte} /></div></div>
      </Secao>
    </Pagina>
  )
}
