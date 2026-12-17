import { Estado, Kpi, NotaFonte, Pagina, Rolavel, Secao, useDados } from '../componentes/ui'
import { data, fmt, Fonte, Indicador, moeda } from '../servicos/api'

type Dados = {
  precos: { item: string; compra: string; quantidade: number; preco_pago: number; referencia: number; fornecedor: string; n_referencias: number; diferenca_pct: number }[]
  contratacoes: { numero: string; ano: number; modalidade: string; situacao: string; objeto: string; valor_homologado: number | null; data: string }[]
  fornecedores: { cnpj: string; nome: string; porte: string; compras: number; itens: number; valor: number; valor_saude: number }[]
  acima_ref: Indicador; contratos_pncp: Indicador; cnpjs: Record<string, string>; fonte: Fonte
}

export default function Compras() {
  const { dados, erro } = useDados<Dados>('/m/m9/compras')
  if (!dados) return <Pagina titulo="Compras e fornecedores"><Estado erro={erro} carregando /></Pagina>
  return (
    <Pagina titulo="Compras e fornecedores" intro={<>Compras da Prefeitura ({dados.cnpjs.prefeitura}) e do Fundo Municipal de Saúde ({dados.cnpjs.fms}) publicadas no Portal Nacional de Contratações Públicas, comparadas com preços pagos por outros órgãos.</>}>
      <Secao titulo="Resumo"><div className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,250px),1fr))] grade-kpi">
        <Kpi i={dados.acima_ref} compacto /><Kpi i={dados.contratos_pncp} compacto />
      </div></Secao>

      <Secao titulo="Preço pago comparado à referência" descricao="Indício para análise, não prova de irregularidade: especificação, marca, frete e quantidade podem explicar parte da diferença.">
        <Rolavel rotulo="Comparação de preços">
          <table className="tabela">
            <thead><tr><th>Item</th><th>Fornecedor</th><th className="text-end">Qtd.</th><th className="text-end">Preço pago</th><th className="text-end">Mediana nacional</th><th className="text-end">Diferença</th></tr></thead>
            <tbody>{dados.precos.map((p, k) => (
              <tr key={k}>
                <td><span className="font-medium">{p.item}</span><br /><span className="text-caption text-ink-3 num">{p.compra}, comparado com {fmt(p.n_referencias)} compras</span></td>
                <td>{p.fornecedor}</td><td className="num text-end">{fmt(p.quantidade)}</td><td className="num text-end">{moeda(p.preco_pago)}</td><td className="num text-end">{moeda(p.referencia)}</td>
                <td className={`num text-end font-medium ${p.diferenca_pct > 25 ? 'text-bad' : ''}`}>+{fmt(p.diferenca_pct, 0)}%</td>
              </tr>
            ))}</tbody>
          </table>
        </Rolavel>
      </Secao>

      <Secao titulo="Contratações publicadas" descricao={`${dados.contratacoes.length} contratações encontradas no PNCP.`}>
        <Rolavel rotulo="Contratações">
          <table className="tabela">
            <thead><tr><th>Data</th><th>Número</th><th>Modalidade</th><th>Objeto</th><th className="text-end">Valor homologado</th></tr></thead>
            <tbody>{dados.contratacoes.slice(0, 30).map((c) => (
              <tr key={c.numero}><td className="num whitespace-nowrap">{data(c.data)}</td><td className="num text-caption">{c.numero}</td><td>{c.modalidade}</td><td>{c.objeto}</td><td className="num text-end">{c.valor_homologado ? moeda(c.valor_homologado) : '–'}</td></tr>
            ))}</tbody>
          </table>
        </Rolavel>
      </Secao>

      <Secao titulo="Maiores fornecedores" descricao="Soma dos itens homologados por fornecedor, todas as áreas da Prefeitura.">
        <Rolavel rotulo="Fornecedores">
          <table className="tabela">
            <thead><tr><th>Fornecedor</th><th>Porte</th><th className="text-end">Compras</th><th className="text-end">Valor total</th><th className="text-end">Na saúde</th></tr></thead>
            <tbody>{dados.fornecedores.slice(0, 12).map((f) => (
              <tr key={f.cnpj}><td><span className="font-medium">{f.nome}</span><br /><span className="text-caption text-ink-3 num">CNPJ {f.cnpj.replace(/^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/, '$1.$2.$3/$4-$5')}</span></td><td>{f.porte}</td><td className="num text-end">{f.compras}</td><td className="num text-end">{moeda(f.valor, true)}</td><td className="num text-end">{f.valor_saude ? moeda(f.valor_saude, true) : '–'}</td></tr>
            ))}</tbody>
          </table>
        </Rolavel>
        <div className="mt-2"><NotaFonte fonte={dados.fonte} /></div>
      </Secao>
    </Pagina>
  )
}
