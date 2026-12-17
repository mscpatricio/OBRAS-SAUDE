import { useMemo } from 'react'
import L from 'leaflet'
import { CircleMarker, GeoJSON, MapContainer, Tooltip as Dica } from 'react-leaflet'
import { useDados } from './ui'
import { fmt } from '../servicos/api'

// Mapa-resumo da rede para o Painel: setores do Censo, rios, unidades e salas de vacina.
// Posições conferidas com o IBGE onde o CNES diverge (a tela "Rede no mapa" mostra as duas versões).
const DENS = [[1, '#eef5ef'], [100, '#c4e0ca'], [1000, '#7dbb8c'], [Infinity, '#2f7d47']] as const

export default function MapaMini() {
  const { dados } = useDados<any>('/rede')
  const limites = useMemo(() => (dados ? L.geoJSON(dados.limite).getBounds() : null), [dados])
  if (!dados || !limites) return <div className="card h-[380px] grid place-items-center text-ink-3">Carregando o mapa…</div>
  const r = dados.resumo
  const f = dados.acesso_vacina.conferida.faixas
  const longe = f.de_5_a_20 + f.acima_20
  const pos = (u: any): [number, number] | null => {
    const c = u.coordenada
    if (c.situacao === 'suspeita' && c.lat_ref != null) return [c.lat_ref, c.lon_ref]
    return u.lat != null ? [u.lat, u.lon] : null
  }
  return (
    <figure className="card overflow-hidden flex flex-col">
      <div className="h-[300px] sm:h-[340px]">
        <MapContainer zoomSnap={0.25} zoomDelta={0.5} bounds={limites} boundsOptions={{ padding: [8, 8] }} zoomControl={false} scrollWheelZoom={false} dragging={false} doubleClickZoom={false} touchZoom={false} keyboard={false} attributionControl={false} className="h-full w-full !rounded-none">
          <GeoJSON data={dados.setores} interactive={false} style={(x: any) => ({ color: '#fff', weight: 1, fillOpacity: 1, fillColor: DENS.find(([ate]) => x.properties.densidade_hab_km2 < ate)![1] })} />
          {dados.hidrografia && <GeoJSON data={dados.hidrografia} interactive={false} style={{ color: '#5a9cc6', weight: 0.5, fillColor: '#b9d9ee', fillOpacity: 1 }} />}
          {dados.rios && <GeoJSON data={dados.rios} interactive={false} style={{ color: '#5a9cc6', weight: 1.2 }} />}
          <GeoJSON data={dados.limite} interactive={false} style={{ color: '#1d6630', weight: 2, fill: false }} />
          {dados.unidades.filter((u: any) => u.ativo).map((u: any) => {
            const p = pos(u)
            if (!p) return null
            return (
              <CircleMarker key={u.cnes} center={p} radius={u.sala_vacina ? 7 : 4.5}
                pathOptions={{ color: u.sala_vacina ? '#e5c24a' : '#0b5f94', weight: u.sala_vacina ? 3 : 1.2, fillColor: '#017cbf', fillOpacity: 1 }}>
                <Dica>{u.nome}{u.sala_vacina ? ', com sala de vacina' : ''}</Dica>
              </CircleMarker>
            )
          })}
        </MapContainer>
      </div>
      <figcaption className="p-4 border-t border-line space-y-2">
        <p className="text-ink-2">
          <strong className="font-semibold text-ink">{fmt(r.unidades_ativas)} unidades</strong>, {fmt(r.salas_vacina)} salas de vacina e {fmt(r.equipes_esf)} equipes de Saúde da Família para {fmt(r.populacao)} moradores.{' '}
          <strong className="font-semibold text-ink">{fmt(longe)} pessoas ({fmt((longe / r.populacao) * 100, 0)}%)</strong> moram a mais de 5 km, em linha reta, de uma sala de vacina.
        </p>
        <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-caption text-ink-3">
          <span className="inline-flex items-center gap-1.5"><svg width="14" height="14" aria-hidden="true"><circle cx="7" cy="7" r="5.5" fill="#017cbf" stroke="#e5c24a" strokeWidth="2.5" /></svg>Sala de vacina</span>
          <span className="inline-flex items-center gap-1.5"><svg width="10" height="10" aria-hidden="true"><circle cx="5" cy="5" r="4" fill="#017cbf" /></svg>Outra unidade</span>
          <span>Verde mais escuro: mais moradores por km²</span>
          <a className="link ms-auto" href="#/territorio">Abrir o mapa da rede</a>
        </p>
      </figcaption>
    </figure>
  )
}
