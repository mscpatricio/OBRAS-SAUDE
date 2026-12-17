import { Estado, Pagina, Rolavel, Secao, useDados } from '../componentes/ui'
import { fmt } from '../servicos/api'

type Dados = { acessos: { id: number; quando: string; usuario: string; perfil: string; recurso: string; motivo: string; nominal: number }[]; ia: any[]; etl: any[] }
const quando = (s: string) => new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short' }).format(new Date(s))

export default function Admin() {
  const { dados, erro } = useDados<Dados>('/admin/logs')
  if (!dados) return <Pagina titulo="Acessos e cargas"><Estado erro={erro} carregando /></Pagina>
  return (
    <Pagina titulo="Acessos e cargas" intro="Quem abriu listas com nomes, quando e por quê; o que foi enviado ao assistente de texto; e quando cada fonte foi lida.">
      <Secao titulo="Acessos a dados pessoais" descricao="Registro exigido pela LGPD. Não pode ser apagado pela interface.">
        <Rolavel rotulo="Registro de acessos">
          <table className="tabela">
            <thead><tr><th>Quando</th><th>Usuário</th><th>Perfil</th><th>Lista</th><th>Motivo</th><th>Com nomes</th></tr></thead>
            <tbody>{dados.acessos.map((a) => <tr key={a.id}><td className="num whitespace-nowrap">{quando(a.quando)}</td><td>{a.usuario}</td><td>{a.perfil}</td><td>{a.recurso}</td><td>{a.motivo}</td><td>{a.nominal ? 'Sim' : 'Não'}</td></tr>)}
              {!dados.acessos.length && <tr><td colSpan={6} className="text-ink-3">Nenhum acesso registrado ainda.</td></tr>}</tbody>
          </table>
        </Rolavel>
      </Secao>
      <Secao titulo="Uso do assistente de texto" descricao="Só números agregados são enviados. Sem chave configurada, o texto sai de modelos prontos e nada é enviado.">
        {dados.ia.length ? <ul className="card divide-y divide-line">{dados.ia.map((x: any) => <li key={x.id} className="px-4 py-3 text-ink-2">{quando(x.quando)} · {x.provedor} · {x.finalidade}</li>)}</ul> : <p className="text-ink-3">Nenhum envio. O resumo da semana está sendo escrito pelo modelo pronto, sem serviço externo.</p>}
      </Secao>
      <Secao titulo="Cargas">
        <Rolavel rotulo="Cargas">
          <table className="tabela"><thead><tr><th>Fonte</th><th>Situação</th><th className="text-end">Registros</th></tr></thead>
            <tbody>{dados.etl.map((e: any) => <tr key={e.id}><td>{e.fonte}</td><td>{e.situacao}</td><td className="num text-end">{fmt(e.registros)}</td></tr>)}</tbody></table>
        </Rolavel>
      </Secao>
    </Pagina>
  )
}
