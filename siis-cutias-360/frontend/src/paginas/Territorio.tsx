import { useMemo, useState } from 'react'
import L from 'leaflet'
import { CircleMarker, GeoJSON, MapContainer, TileLayer, Tooltip as Dica } from 'react-leaflet'
import { useMeta } from '../App'
import { Estado, NotaFonte, Pagina, Rolavel, Secao, SeloDemo, useDados } from '../componentes/ui'
import { ESTATICO, fmt, Fonte } from '../servicos/api'

type Unidade = { cnes: string; nome: string; tipo: string; bairro: string; lat: number; lon: number; ativo: boolean; atualizado_em: string }
type Equipe = { ine: string; tipo: string; nome: string; unidade: string; profissionais: number; acs: number; composicao: string }
type Micro = { id: number; codigo: string; nome: string; equipe_ine: string; equipe_nome: string; acs: string | null; lat: number; lon: number; cadastros: number; criancas_atrasadas: number; gestantes: number }
type Dados = { limite: any; unidades: Unidade[]; equipes: Equipe[]; microareas: Micro[]; piramide: { faixa: string; homens: number; mulheres: number }[]; censo: Record<string, number>; fontes: Fonte[] }

const CAMADAS = [
  { id: 'unidades', nome: 'Unidades de saúde (CNES)' },
  { id: 'micro', nome: 'Microáreas (fictícias)' },
] as const

export default function Territorio() {
  const { meta } = useMeta()
  const { dados, erro } = useDados<Dados>('/territorio')
  const [on, setOn] = useState<Record<string, boolean>>({ unidades: true, micro: true })
  const limites = useMemo(() => (dados ? L.geoJSON(dados.limite).getBounds() : null), [dados])
  if (!dados || !limites) return <Pagina titulo="Território"><Estado erro={erro} carregando /></Pagina>
  const c = dados.censo
  const maxPir = Math.max(...dados.piramide.flatMap((p) => [p.homens, p.mulheres]))
  return (
    <Pagina titulo="Território" intro="Onde estão as unidades, as equipes e as pessoas. O limite do município e as unidades são oficiais; as microáreas são um desenho fictício para a demonstração.">
      <Secao titulo="Mapa">
        <div className="card p-3 sm:p-4">
          <fieldset className="flex flex-wrap gap-x-5 gap-y-2 mb-3">
            <legend className="sr-only">Camadas do mapa</legend>
            {CAMADAS.map((k) => (
              <label key={k.id} className="inline-flex items-center gap-2 min-h-9 cursor-pointer">
                <input type="checkbox" checked={on[k.id]} onChange={(e) => setOn({ ...on, [k.id]: e.target.checked })} className="accent-[var(--color-accent)] size-4" />
                {k.nome}
              </label>
            ))}
          </fieldset>
          <div className="h-[min(62vh,520px)] min-h-[320px]">
            <MapContainer bounds={limites} boundsOptions={{ padding: [16, 16] }} scrollWheelZoom={false} className="h-full w-full" attributionControl>
              {!ESTATICO && <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" attribution="&copy; OpenStreetMap" />}
              <GeoJSON data={dados.limite} style={{ color: '#1d6630', weight: 2, fillColor: '#00923f', fillOpacity: 0.06 }} />
              {on.micro && dados.microareas.map((m) => (
                <CircleMarker key={m.id} center={[m.lat, m.lon]} radius={6 + Math.sqrt(m.cadastros) / 2}
                  pathOptions={{ color: '#9a7a1c', weight: 1.5, fillOpacity: 0.25 + Math.min(m.criancas_atrasadas, 10) / 20, dashArray: '3 3' }}>
                  <Dica>
                    <strong>{m.codigo}</strong> · {m.equipe_nome}<br />
                    {m.cadastros} cadastros · {m.criancas_atrasadas} crianças com vacina atrasada · {m.gestantes} gestantes<br />
                    <em>Dado fictício</em>
                  </Dica>
                </CircleMarker>
              ))}
              {on.unidades && dados.unidades.filter((u) => u.lat).map((u) => (
                <CircleMarker key={u.cnes} center={[u.lat, u.lon]} radius={6} pathOptions={{ color: '#0b5f94', fillColor: u.ativo ? '#017cbf' : '#cfcfc6', fillOpacity: 1, weight: 2 }}>
                  <Dica><strong>{u.nome}</strong><br />{u.tipo} · CNES {u.cnes}{!u.ativo && ' · desativada'}</Dica>
                </CircleMarker>
              ))}
            </MapContainer>
          </div>
          <p className="text-caption text-ink-3 mt-2">Contorno verde: limite oficial do município. Círculos cheios em azul: unidades ativas no CNES. Círculos tracejados em ouro: microáreas fictícias; quanto mais escuro, mais crianças com vacina atrasada.</p>
          <div className="mt-2 space-y-1">{dados.fontes.map((f, k) => <NotaFonte key={k} fonte={f} />)}</div>
        </div>
      </Secao>

      <Secao titulo="População" descricao="Censo 2022 do IBGE.">
        <div className="grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)] gap-4">
          <dl className="card p-5 grid grid-cols-2 gap-x-4 gap-y-4 content-start">
            {[
              ['Moradores', fmt(c.populacao)], ['Variação desde 2010', fmt(c.variacao_absoluta_2010_2022)],
              ['Zona urbana', fmt(c.urbana)], ['Zona rural', fmt(c.rural)],
              ['Domicílios ocupados', fmt(c.domicilios_particulares_permanentes_ocupados)], ['Moradores por domicílio', fmt(c.media_moradores_por_domicilio, 2)],
              ['Habitantes por km²', fmt(c.densidade_hab_km2, 2)], ['Área do município', fmt(meta!.municipio.area_km2, 0) + ' km²'],
            ].map(([k, v]) => <div key={k}><dt className="text-caption text-ink-3">{k}</dt><dd className="num text-[1.25rem] font-semibold">{v}</dd></div>)}
          </dl>
          <figure className="card p-5">
            <figcaption className="font-medium mb-3">Pirâmide etária</figcaption>
            <table className="sr-only"><caption>Pirâmide etária por sexo</caption><thead><tr><th>Idade</th><th>Homens</th><th>Mulheres</th></tr></thead><tbody>{dados.piramide.map((p) => <tr key={p.faixa}><td>{p.faixa}</td><td>{p.homens}</td><td>{p.mulheres}</td></tr>)}</tbody></table>
            <div className="grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] gap-x-2 gap-y-[3px] text-caption" aria-hidden="true">
              <span className="text-end text-ink-3 pb-1">Homens</span><span className="text-ink-3 pb-1 text-center">Idade</span><span className="text-ink-3 pb-1">Mulheres</span>
              {[...dados.piramide].reverse().map((p) => (
                <div key={p.faixa} className="contents">
                  <span className="flex justify-end items-center gap-1.5"><span className="num text-ink-3">{p.homens}</span><span className="h-3 rounded-s-sm bg-apoio" style={{ width: `${(p.homens / maxPir) * 70}%` }} /></span>
                  <span className="num text-ink-2 text-center w-[5.5rem] whitespace-nowrap">{p.faixa.replace(' anos', '').replace(' ou mais', '+')}</span>
                  <span className="flex items-center gap-1.5"><span className="h-3 rounded-e-sm bg-ouro-ink" style={{ width: `${(p.mulheres / maxPir) * 70}%` }} /><span className="num text-ink-3">{p.mulheres}</span></span>
                </div>
              ))}
            </div>
          </figure>
        </div>
      </Secao>

      <Secao titulo="Equipes" descricao="Equipes cadastradas no CNES para Cutias.">
        <Rolavel rotulo="Tabela de equipes">
          <table className="tabela">
            <thead><tr><th>Equipe</th><th>Tipo</th><th>Unidade</th><th className="text-end">Profissionais</th><th className="text-end">ACS</th></tr></thead>
            <tbody>{dados.equipes.map((e) => (
              <tr key={e.ine}><td><span className="font-medium">{e.nome}</span><br /><span className="text-caption text-ink-3 num">INE {e.ine}</span></td><td>{e.tipo}</td><td>{e.unidade}</td><td className="num text-end">{e.profissionais}</td><td className="num text-end">{e.acs || '–'}</td></tr>
            ))}</tbody>
          </table>
        </Rolavel>
      </Secao>

      <Secao titulo="Microáreas" descricao="Recorte usado pelos agentes comunitários. Os números desta tabela são fictícios." acoes={<SeloDemo />}>
        <Rolavel rotulo="Tabela de microáreas">
          <table className="tabela demo-borda">
            <thead><tr><th>Microárea</th><th>Equipe</th><th>Agente comunitário</th><th className="text-end">Cadastros</th><th className="text-end">Crianças com vacina atrasada</th><th className="text-end">Gestantes</th></tr></thead>
            <tbody>{dados.microareas.map((m) => (
              <tr key={m.id}><td className="font-medium">{m.codigo}</td><td>{m.equipe_nome}</td><td>{m.acs ?? <span className="text-ink-3">Oculto para seu perfil</span>}</td><td className="num text-end">{m.cadastros}</td><td className="num text-end">{m.criancas_atrasadas}</td><td className="num text-end">{m.gestantes}</td></tr>
            ))}</tbody>
          </table>
        </Rolavel>
      </Secao>
    </Pagina>
  )
}
