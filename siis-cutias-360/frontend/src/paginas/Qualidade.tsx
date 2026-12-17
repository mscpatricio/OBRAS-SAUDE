import { Estado, NotaFonte, Pagina, Rolavel, Secao, SeloDemo, useDados } from '../componentes/ui'
import { fmt, Fonte } from '../servicos/api'

type Dados = {
  demonstracao: { total_registros: number; cns_invalidos: number; sem_microarea: number; desatualizados: number; duplicidades_automaticas: number; pares_para_revisao: number; nota_por_equipe: { equipe: string; cadastros: number; nota: number }[]; limiar: number; prazo_meses: number }
  pares: { a: number; b: number; nome_a: string; nome_b: string; nascimento: string; similaridade: number; motivo: string; acao: string }[]
  reais: { codigo: string; titulo: string; texto: string; fonte: Fonte }[]
  etl: { id: number; fonte: string; inicio: string; fim: string | null; situacao: string; registros: number; mensagem: string }[]
}

export default function Qualidade() {
  const { dados, erro } = useDados<Dados>('/qualidade')
  if (!dados) return <Pagina titulo="Qualidade dos dados"><Estado erro={erro} carregando /></Pagina>
  const d = dados.demonstracao
  const revisar = dados.pares.filter((p) => p.acao !== 'ligar')
  return (
    <Pagina titulo="Qualidade dos dados" intro="Dado ruim gera decisão ruim e perde recurso. Aqui ficam os problemas encontrados nas fontes oficiais e no cadastro dos cidadãos.">
      <Secao titulo="Problemas encontrados nos dados oficiais">
        <div className="grid gap-4 md:grid-cols-3">{dados.reais.map((r) => (
          <article key={r.codigo} className="card p-5 flex flex-col gap-2"><h3 className="font-semibold leading-snug">{r.titulo}</h3><p className="text-ink-2">{r.texto}</p><div className="mt-auto"><NotaFonte fonte={r.fonte} /></div></article>
        ))}</div>
      </Secao>

      <Secao titulo="Cadastro único do cidadão" descricao={`Junta registros da mesma pessoa vindos de sistemas diferentes: CNS, CPF (guardado só como código irreversível), nome, nascimento e nome da mãe. Acima de ${fmt(d.limiar * 100)}% de semelhança junta sozinho; abaixo disso, uma pessoa revisa.`} acoes={<SeloDemo texto="Cadastro fictício" />}>
        <dl className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          {[['Registros', d.total_registros], ['CNS inválido', d.cns_invalidos], ['Sem microárea', d.sem_microarea], [`Sem atualizar há ${d.prazo_meses} meses`, d.desatualizados], ['Duplicados juntados', d.duplicidades_automaticas], ['Para revisão humana', d.pares_para_revisao]].map(([k, v]) => (
            <div key={k as string} className="card p-4 demo-borda"><dt className="text-caption text-ink-3">{k}</dt><dd className="num text-[1.375rem] font-semibold">{fmt(v)}</dd></div>
          ))}
        </dl>
        <div className="grid lg:grid-cols-2 gap-4 mt-4">
          <div className="card p-5 demo-borda">
            <p className="font-medium mb-3">Nota de qualidade do cadastro por equipe</p>
            <ul className="space-y-3">{d.nota_por_equipe.map((e) => (
              <li key={e.equipe}>
                <div className="flex justify-between"><span>{e.equipe} <span className="text-caption text-ink-3">· {fmt(e.cadastros)} cadastros</span></span><span className="num font-semibold">{e.nota}</span></div>
                <div className="h-2 rounded-full bg-sunken mt-1"><div className="h-2 rounded-full bg-accent-ink" style={{ width: `${e.nota}%` }} /></div>
              </li>
            ))}</ul>
          </div>
          <div className="card p-5 demo-borda">
            <p className="font-medium mb-2">Fila de revisão: podem ser a mesma pessoa?</p>
            <Rolavel rotulo="Pares para revisão">
              <table className="tabela">
                <thead><tr><th>Registro A</th><th>Registro B</th><th className="text-end">Semelhança</th></tr></thead>
                <tbody>{revisar.slice(0, 8).map((p) => <tr key={`${p.a}-${p.b}`}><td>{p.nome_a}</td><td>{p.nome_b}</td><td className="num text-end">{fmt(p.similaridade * 100)}%</td></tr>)}</tbody>
              </table>
            </Rolavel>
          </div>
        </div>
      </Secao>

      <Secao titulo="Cargas de dados" descricao="Última leitura de cada sistema de origem. O SIIS só lê: nunca grava nos sistemas do Ministério.">
        <Rolavel rotulo="Cargas de dados">
          <table className="tabela">
            <thead><tr><th>Fonte</th><th>Situação</th><th className="text-end">Registros</th><th>Mensagem</th></tr></thead>
            <tbody>{dados.etl.map((e) => <tr key={e.id}><td className="font-medium">{e.fonte}</td><td className={e.situacao === 'ok' ? '' : 'text-warn'}>{e.situacao === 'ok' ? 'Concluída' : e.situacao}</td><td className="num text-end">{fmt(e.registros)}</td><td className="text-ink-2">{e.mensagem}</td></tr>)}</tbody>
          </table>
        </Rolavel>
      </Secao>
    </Pagina>
  )
}
