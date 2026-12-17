import { ReactNode, useMemo, useState } from 'react'
import { useMeta } from '../App'
import { Abas, Estado, Pagina, Rolavel, SeloDemo, useDados } from '../componentes/ui'
import { data, fmt } from '../servicos/api'

type Aba = 'gestantes' | 'criancas' | 'cronicos'
type Lista = { nominal: boolean; total: number; itens: any[]; aviso?: string }
const ABAS: { id: Aba; nome: string }[] = [
  { id: 'gestantes', nome: 'Gestantes' }, { id: 'criancas', nome: 'Crianças com vacina atrasada' }, { id: 'cronicos', nome: 'Hipertensão e diabetes' },
]
const MOTIVOS = ['Busca ativa', 'Acompanhamento da equipe', 'Auditoria', 'Planejamento de visitas']

export default function Cuidado() {
  const { meta } = useMeta()
  const [aba, setAba] = useState<Aba>('gestantes')
  const [motivo, setMotivo] = useState(MOTIVOS[0])
  const { dados, erro } = useDados<Lista>(`/cuidado/${aba}?motivo=${encodeURIComponent(motivo)}`)
  const equipe = meta!.usuario.equipe
  return (
    <Pagina titulo="Listas de cuidado" intro={<>Quem precisa de atenção, pessoa por pessoa, para a equipe agir. {equipe ? 'Você vê apenas as pessoas da sua equipe.' : ''}</>}>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <Abas abas={ABAS} atual={aba} onTroca={setAba} rotulo="Listas" />
        {meta!.nominal && (
          <div>
            <label htmlFor="motivo" className="rotulo block mb-1">Motivo do acesso</label>
            <select id="motivo" className="campo" value={motivo} onChange={(e) => setMotivo(e.target.value)}>{MOTIVOS.map((m) => <option key={m}>{m}</option>)}</select>
          </div>
        )}
      </div>
      <div role="tabpanel" aria-label={ABAS.find((a) => a.id === aba)!.nome}>
        {!dados ? <Estado erro={erro} carregando /> : !dados.nominal ? (
          <div className="card p-6 max-w-xl">
            <p className="num text-figure font-semibold">{fmt(dados.total)}</p>
            <p className="text-ink-2">{aba === 'gestantes' ? 'gestantes acompanhadas' : aba === 'criancas' ? 'crianças com vacina atrasada' : 'pessoas com hipertensão ou diabetes'} <SeloDemo /></p>
            <p className="text-ink-3 mt-3">{dados.aviso}</p>
          </div>
        ) : <Tabela aba={aba} itens={dados.itens} />}
      </div>
      <p className="text-caption text-ink-3 max-w-[80ch]">Proteção de dados (LGPD): cada abertura de lista com nomes fica registrada com usuário, data e motivo. Perfis sem atuação no cuidado veem só totais. Nenhum nome, CPF, CNS ou endereço é enviado a serviços de inteligência artificial. Todos os nomes desta demonstração são inventados.</p>
    </Pagina>
  )
}

function Tabela({ aba, itens }: { aba: Aba; itens: any[] }) {
  const [busca, setBusca] = useState('')
  const [micro, setMicro] = useState('')
  const micros = useMemo(() => Array.from(new Set(itens.map((i) => i.microarea).filter(Boolean))).sort(), [itens])
  const filtrados = itens.filter((i) => (!busca || i.nome.toLowerCase().includes(busca.toLowerCase())) && (!micro || i.microarea === micro))
  const cols: { t: string; v: (i: any) => ReactNode; n?: boolean }[] =
    aba === 'gestantes' ? [
      { t: 'Gestante', v: (i) => <Nome i={i} extra={`${i.idade} anos`} /> },
      { t: 'Semanas', v: (i) => i.semanas, n: true },
      { t: 'Consultas', v: (i) => i.consultas, n: true },
      { t: 'Sem consulta há', v: (i) => (i.dias_sem_consulta === null ? <span className="text-bad whitespace-nowrap">Nunca consultou</span> : `${i.dias_sem_consulta} dias`), n: true },
      { t: 'Exames sífilis e HIV', v: (i) => (i.exames_sifilis_hiv ? 'Feitos' : <span className="text-bad">Pendentes</span>) },
      { t: 'Dentista', v: (i) => (i.odonto ? 'Sim' : 'Não') },
      { t: 'Atenção', v: (i) => [i.alto_risco ? 'Alto risco' : '', i.idade < 18 ? 'Adolescente' : '', i.us_obstetrica_fila_dias ? `Ultrassom na fila há ${i.us_obstetrica_fila_dias} dias` : ''].filter(Boolean).join(' · ') || '–' },
      { t: 'Microárea', v: (i) => i.microarea?.split(' – ')[0].replace('Microárea ', 'MA-') },
    ] : aba === 'criancas' ? [
      { t: 'Criança', v: (i) => <Nome i={i} extra={`nasceu em ${data(i.data_nasc)}`} /> },
      { t: 'Vacinas pendentes', v: (i) => i.pendentes },
      { t: 'Dias de atraso', v: (i) => <span className={i.dias_atraso > 180 ? 'text-bad font-medium' : ''}>{fmt(i.dias_atraso)}</span>, n: true },
      { t: 'Microárea', v: (i) => i.microarea?.split(' – ')[0].replace('Microárea ', 'MA-') },
    ] : [
      { t: 'Pessoa', v: (i) => <Nome i={i} extra={`${i.idade} anos`} /> },
      { t: 'Condição', v: (i) => i.condicao },
      { t: 'Última consulta', v: (i) => data(i.ultima_consulta) },
      { t: 'Pressão controlada', v: (i) => (i.pa_controlada ? 'Sim' : 'Não') },
      { t: 'Risco', v: (i) => <span className={i.risco === 'alto' ? 'text-bad font-medium' : ''}>{i.risco[0].toUpperCase() + i.risco.slice(1)}</span> },
      { t: 'Microárea', v: (i) => i.microarea?.split(' – ')[0].replace('Microárea ', 'MA-') },
    ]
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end gap-3">
        <div>
          <label htmlFor="busca" className="rotulo block mb-1">Buscar por nome</label>
          <input id="busca" type="search" className="campo" value={busca} onChange={(e) => setBusca(e.target.value)} autoComplete="off" spellCheck={false} />
        </div>
        <div>
          <label htmlFor="micro" className="rotulo block mb-1">Microárea</label>
          <select id="micro" className="campo" value={micro} onChange={(e) => setMicro(e.target.value)}>
            <option value="">Todas</option>{micros.map((m) => <option key={m} value={m}>{m.split(' – ')[0]}</option>)}
          </select>
        </div>
        <p className="text-ink-2 ms-auto" aria-live="polite"><span className="num font-medium text-ink">{fmt(filtrados.length)}</span> de {fmt(itens.length)} pessoas · ordem: maior risco primeiro <SeloDemo /></p>
      </div>
      <Rolavel rotulo="Lista nominal">
        <table className="tabela demo-borda">
          <thead><tr>{cols.map((c) => <th key={c.t} className={c.n ? 'text-end' : ''}>{c.t}</th>)}</tr></thead>
          <tbody>
            {filtrados.slice(0, 200).map((i) => <tr key={i.id}>{cols.map((c) => <td key={c.t} className={c.n ? 'num text-end' : ''}>{c.v(i)}</td>)}</tr>)}
            {!filtrados.length && <tr><td colSpan={cols.length} className="text-ink-3">Ninguém com esse nome nesta lista. Confira a grafia ou limpe o filtro de microárea.</td></tr>}
          </tbody>
        </table>
      </Rolavel>
    </div>
  )
}

function Nome({ i, extra }: { i: any; extra: string }) {
  return <><span className="font-medium">{i.nome}</span><br /><span className="text-caption text-ink-3 num">{extra} · CNS {i.cns}</span></>
}
