import { Fragment, useMemo, useState } from 'react'
import L from 'leaflet'
import { CircleMarker, GeoJSON, MapContainer, Marker, Polyline, TileLayer, Tooltip as Dica, useMap } from 'react-leaflet'
import { Estado, Pagina, Revelar, Rolavel, Secao, SeloDemo, useDados } from '../componentes/ui'
import { ESTATICO, fmt, Fonte } from '../servicos/api'

// ---------------------------------------------------------------- tipos (resposta de /rede)
type EquipeU = { ine: string; tipo: string; tipo_nome: string; nome: string; profissionais: number; acs: number }
type Unidade = {
  cnes: string; nome: string; tipo: string; bairro: string; ativo: boolean; atualizado_em: string
  lat: number | null; lon: number | null; sala_vacina: boolean; salas: number; servico_imunizacao: boolean; atividade_imunizacao: boolean
  equipes: EquipeU[]; profissionais: { ocupacao: string; vinculos: number }[]; vinculos: number
  equipamentos: { equipamento: string; existentes: number; em_uso: number }[]; servicos: string[]
  coordenada: { situacao: string; distancia_km: number | null; referencia: string; fonte_ref: string; lat_ref: number | null; lon_ref: number | null; observacao: string }
}
type Acesso = { setores: { setor: string; populacao: number; distancia_km: number; sala_mais_proxima: string; ponto: [number, number]; ponto_metodo: string }[]; faixas: Record<'ate_5' | 'de_5_a_20' | 'acima_20', number> }
type Rede = {
  limite: any; setores: any; hidrografia: any | null; rios: any | null
  localidades: { nome: string; tipo: string; lat: number; lon: number; fonte: string }[]
  unidades: Unidade[]
  resumo: { unidades_ativas: number; salas_vacina: number; unidades_com_sala: number; equipes_esf: number; equipes_total: number; acs: number; coordenadas_suspeitas: number; populacao: number }
  acesso_vacina: { cnes: Acesso; conferida: Acesso; faixas_km: number[]; nota: string }
  fontes: Fonte[]
}
type Micro = { id: number; codigo: string; equipe_nome: string; acs: string | null; lat: number; lon: number; cadastros: number; criancas_atrasadas: number; gestantes: number }
type Territorio = { microareas: Micro[]; piramide: { faixa: string; homens: number; mulheres: number }[]; censo: Record<string, number> }

// ---------------------------------------------------------------- cores do mapa (hex: o Leaflet escreve atributos SVG)
// Sequencial de um só matiz (verde da bandeira), claro → escuro, para moradores por km².
const DENS = [
  { ate: 1, cor: '#eef5ef', nome: 'menos de 1' },
  { ate: 100, cor: '#c4e0ca', nome: '1 a 100' },
  { ate: 1000, cor: '#7dbb8c', nome: '100 a 1.000' },
  { ate: Infinity, cor: '#2f7d47', nome: 'mais de 1.000' },
]
const corDens = (d: number) => DENS.find((x) => d < x.ate)!.cor
const AZUL = '#017cbf', AZUL_ESC = '#0b5f94', OURO = '#e5c24a', OURO_ESC = '#7a5f12', TINTA = '#2b352e', CINZA = '#9aa39b'

function iconeUnidade(u: Unidade, sel: boolean, suspeita: boolean) {
  const r = u.tipo.startsWith('Centro de Saude') || u.nome.startsWith('UBS') ? 9 : 7
  const tam = (r + 7) * 2
  const anel = u.sala_vacina ? `<circle cx="${tam / 2}" cy="${tam / 2}" r="${r + 4.5}" fill="none" stroke="${OURO_ESC}" stroke-width="1"/><circle cx="${tam / 2}" cy="${tam / 2}" r="${r + 3}" fill="none" stroke="${OURO}" stroke-width="3"/>` : ''
  const cor = u.ativo ? AZUL : '#d5dad4'
  const borda = suspeita ? `stroke="${TINTA}" stroke-width="1.5" stroke-dasharray="2.5 2"` : `stroke="${u.ativo ? AZUL_ESC : CINZA}" stroke-width="1.5"`
  const foco = sel ? `<circle cx="${tam / 2}" cy="${tam / 2}" r="${r + 6.5}" fill="none" stroke="${TINTA}" stroke-width="2"/>` : ''
  const cruz = u.ativo ? `<path d="M${tam / 2 - 3.5} ${tam / 2}h7M${tam / 2} ${tam / 2 - 3.5}v7" stroke="#fff" stroke-width="2" stroke-linecap="round"/>` : ''
  return L.divIcon({
    className: 'marcador-unidade',
    html: `<svg width="${tam}" height="${tam}" viewBox="0 0 ${tam} ${tam}" aria-hidden="true">${foco}${anel}<circle cx="${tam / 2}" cy="${tam / 2}" r="${r}" fill="${cor}" ${borda}/>${cruz}</svg>`,
    iconSize: [tam, tam], iconAnchor: [tam / 2, tam / 2],
  })
}

const SEDE: [[number, number], [number, number]] = [[0.955, -50.815], [0.99, -50.785]]

function Enquadrar({ limites }: { limites: L.LatLngBounds }) {
  const map = useMap()
  return (
    <div className="leaflet-top leaflet-right">
      <div className="leaflet-control flex rounded-md overflow-hidden border border-line-strong bg-surface text-caption font-medium shadow-[var(--shadow-pop)]">
        <button type="button" className="px-2.5 min-h-8 hover:bg-hover" onClick={() => map.flyToBounds(limites, { padding: [16, 16], duration: 0.6 })}>Município</button>
        <button type="button" className="px-2.5 min-h-8 hover:bg-hover border-s border-line" onClick={() => map.flyToBounds(SEDE, { duration: 0.6 })}>Sede</button>
      </div>
    </div>
  )
}

const CAMADAS = [
  { id: 'setores', nome: 'Moradores por setor' },
  { id: 'unidades', nome: 'Unidades e salas de vacina' },
  { id: 'acesso', nome: 'Caminho até a sala de vacina' },
  { id: 'lugares', nome: 'Comunidades' },
  { id: 'rios', nome: 'Rios' },
  { id: 'micro', nome: 'Microáreas (fictícias)' },
] as const
type Cam = (typeof CAMADAS)[number]['id']

export default function Territorio() {
  const { dados, erro } = useDados<Rede>('/rede')
  const { dados: terr } = useDados<Territorio>('/territorio')
  const [on, setOn] = useState<Record<Cam, boolean>>({ setores: true, unidades: true, acesso: true, lugares: true, rios: true, micro: false })
  const [fundo, setFundo] = useState(false)
  const [conferida, setConferida] = useState(false)
  const [sel, setSel] = useState<string | null>(null)
  const limites = useMemo(() => (dados ? L.geoJSON(dados.limite).getBounds() : null), [dados])
  if (!dados || !limites) return <Pagina titulo="Rede de saúde no mapa"><Estado erro={erro} carregando /></Pagina>

  const r = dados.resumo
  const acesso = conferida ? dados.acesso_vacina.conferida : dados.acesso_vacina.cnes
  const unidade = dados.unidades.find((u) => u.cnes === sel) ?? null
  const posicao = (u: Unidade): [number, number] | null => {
    const c = u.coordenada
    if (conferida && c.situacao === 'suspeita' && c.lat_ref != null && c.lon_ref != null) return [c.lat_ref, c.lon_ref]
    return u.lat != null && u.lon != null ? [u.lat, u.lon] : null
  }
  const salas = dados.unidades.filter((u) => u.sala_vacina && u.ativo)
  const ativas = dados.unidades.filter((u) => u.ativo)

  return (
    <Pagina titulo="Rede de saúde no mapa"
      intro={<>Onde estão as unidades, as salas de vacina e as equipes de Saúde da Família, e onde mora a população. Tudo com dados públicos do CNES e do Censo 2022 do IBGE.</>}>

      {/* números da rede em linha, sem cartões */}
      <dl className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 border-y border-line divide-line [&>div]:py-3 [&>div]:pe-4 lg:[&>div+div]:border-s lg:[&>div+div]:border-line lg:[&>div+div]:ps-4">
        {[
          ['Moradores (Censo 2022)', fmt(r.populacao)],
          ['Unidades ativas', fmt(r.unidades_ativas)],
          ['Salas de vacina', fmt(r.salas_vacina)],
          ['Equipes de Saúde da Família', fmt(r.equipes_esf)],
          ['Agentes comunitários', fmt(r.acs)],
          ['Coordenadas a conferir', fmt(r.coordenadas_suspeitas)],
        ].map(([k, v]) => (
          <div key={k} className="min-w-0"><dt className="text-caption text-ink-3">{k}</dt><dd className="num text-[1.5rem] font-semibold leading-tight mt-0.5">{v}</dd></div>
        ))}
      </dl>

      <section aria-label="Mapa da rede" className="grid lg:grid-cols-[minmax(0,1fr)_340px] gap-4 items-start">
        <div className="card overflow-hidden">
          <div className="flex flex-wrap items-center gap-2 p-3 border-b border-line">
            <fieldset className="flex flex-wrap gap-1.5">
              <legend className="sr-only">Camadas do mapa</legend>
              {CAMADAS.map((k) => (
                <label key={k.id} className={`chip ${on[k.id] ? 'chip-on' : ''}`}>
                  <input type="checkbox" className="sr-only" checked={on[k.id]} onChange={(e) => setOn({ ...on, [k.id]: e.target.checked })} />
                  <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true" className="shrink-0"><rect x="1" y="1" width="10" height="10" rx="2.5" fill={on[k.id] ? 'currentColor' : 'none'} stroke="currentColor" strokeWidth="1.4" />{on[k.id] && <path d="m3.5 6 1.7 1.7L8.6 4.3" fill="none" stroke="var(--color-surface)" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />}</svg>
                  {k.nome}
                </label>
              ))}
              {!ESTATICO && (
                <label className={`chip ${fundo ? 'chip-on' : ''}`}>
                  <input type="checkbox" className="sr-only" checked={fundo} onChange={(e) => setFundo(e.target.checked)} />
                  Mapa de ruas (OpenStreetMap)
                </label>
              )}
            </fieldset>
          </div>
          <div className="h-[min(68vh,600px)] min-h-[360px] relative">
            <MapContainer zoomSnap={0.25} zoomDelta={0.5} bounds={limites} boundsOptions={{ padding: [16, 16] }} scrollWheelZoom={false} className="h-full w-full !rounded-none" attributionControl>
              {fundo && !ESTATICO && <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" attribution="&copy; OpenStreetMap" opacity={0.6} />}
              <Enquadrar limites={limites} />
              {on.setores && (
                <GeoJSON key={'s' + fundo} data={dados.setores}
                  style={(f: any) => ({ color: '#ffffff', weight: 1.2, fillColor: corDens(f.properties.densidade_hab_km2), fillOpacity: fundo ? 0.55 : 0.95 })}
                  onEachFeature={(f: any, camada) => {
                    const p = f.properties
                    camada.bindTooltip(`<strong>${p.rotulo}</strong><br>${fmt(p.populacao)} moradores, ${fmt(p.domicilios_particulares_ocupados)} domicílios<br>${fmt(p.area_km2, p.area_km2 < 10 ? 1 : 0)} km² (${p.situacao.toLowerCase()})`, { sticky: true })
                  }} />
              )}
              {on.rios && dados.hidrografia && (
                <GeoJSON data={dados.hidrografia} interactive={false} style={{ color: '#5a9cc6', weight: 0.6, fillColor: '#b9d9ee', fillOpacity: 1 }} />
              )}
              {on.rios && dados.rios && (
                <GeoJSON data={dados.rios} style={{ color: '#5a9cc6', weight: 1.4, opacity: 0.9 }}
                  onEachFeature={(f: any, c) => c.bindTooltip(f.properties.nome, { sticky: true })} />
              )}
              <GeoJSON data={dados.limite} interactive={false} style={{ color: '#1d6630', weight: 2.2, fill: false }} />
              {on.acesso && acesso.setores.map((s) => {
                const sala = salas.find((u) => u.nome === s.sala_mais_proxima)
                const p = sala && posicao(sala)
                if (!p) return null
                return (
                  <Polyline key={s.setor + conferida} positions={[s.ponto, p]} pathOptions={{ color: TINTA, weight: 1.4, dashArray: '4 4', opacity: 0.75 }}>
                    <Dica sticky>{fmt(s.populacao)} moradores a {fmt(s.distancia_km, 1)} km em linha reta de {s.sala_mais_proxima}</Dica>
                  </Polyline>
                )
              })}
              {on.lugares && dados.localidades.map((l) => (
                <CircleMarker key={l.nome + l.lat} center={[l.lat, l.lon]} radius={l.fonte === 'IBGE' ? 3 : 2}
                  pathOptions={{ color: TINTA, weight: 1, fillColor: l.fonte === 'IBGE' ? TINTA : '#ffffff', fillOpacity: 1 }}>
                  <Dica direction="right" offset={[4, 0]} permanent={l.fonte === 'IBGE'} className="rotulo-lugar">{l.nome}</Dica>
                </CircleMarker>
              ))}
              {on.micro && terr?.microareas.map((m) => (
                <CircleMarker key={m.id} center={[m.lat, m.lon]} radius={5 + Math.sqrt(m.cadastros) / 2}
                  pathOptions={{ color: OURO_ESC, weight: 1.5, fillColor: OURO, fillOpacity: 0.35, dashArray: '3 3' }}>
                  <Dica>{m.codigo}, {m.equipe_nome}: {m.cadastros} cadastros, {m.criancas_atrasadas} crianças com vacina atrasada. <em>Dado fictício.</em></Dica>
                </CircleMarker>
              ))}
              {on.unidades && dados.unidades.map((u) => {
                const p = posicao(u)
                if (!p) return null
                const susp = u.coordenada.situacao === 'suspeita'
                return (
                  <Fragment key={u.cnes}>
                    {susp && !conferida && u.coordenada.lat_ref != null && sel === u.cnes && (
                      <Polyline positions={[p, [u.coordenada.lat_ref, u.coordenada.lon_ref!]]} pathOptions={{ color: '#a3302a', weight: 2, dashArray: '2 5' }} />
                    )}
                    <Marker position={p} icon={iconeUnidade(u, sel === u.cnes, susp && !conferida)} zIndexOffset={u.sala_vacina ? 500 : 0}
                      title={`${u.nome}${u.sala_vacina ? ', com sala de vacina' : ''}`} alt={u.nome} keyboard
                      eventHandlers={{ click: () => setSel(u.cnes) }}>
                      <Dica direction="top" offset={[0, -10]}>{u.nome}{!u.ativo && ' (desativada)'}</Dica>
                    </Marker>
                  </Fragment>
                )
              })}
            </MapContainer>
          </div>
          <Legenda />
        </div>

        <aside aria-label={unidade ? `Ficha da unidade ${unidade.nome}` : 'Acesso à vacinação'} className="card p-4 lg:sticky lg:top-[8.5rem] max-h-none lg:max-h-[calc(100dvh-10rem)] overflow-y-auto overscroll-contain">
          {unidade ? <FichaUnidade u={unidade} fechar={() => setSel(null)} /> : (
            <PainelAcesso acesso={acesso} conferida={conferida} setConferida={setConferida} nota={dados.acesso_vacina.nota} faixas={dados.acesso_vacina.faixas_km} total={r.populacao} />
          )}
        </aside>
      </section>

      <Secao titulo="Unidades da rede" descricao="Clique em um nome para abrir a ficha da unidade e destacá-la no mapa.">
        <Rolavel rotulo="Unidades de saúde">
          <table className="tabela">
            <thead><tr><th>Unidade</th><th>Tipo</th><th>Sala de vacina</th><th>Equipes</th><th className="text-end">Vínculos</th><th>Coordenada</th></tr></thead>
            <tbody>{[...ativas, ...dados.unidades.filter((u) => !u.ativo)].map((u) => (
              <tr key={u.cnes} className={u.ativo ? '' : 'text-ink-3'}>
                <td><button className="link text-start font-medium" onClick={() => { setSel(u.cnes); scrollTo({ top: 0, behavior: 'smooth' }) }}>{u.nome}</button><br /><span className="text-caption text-ink-3 num">CNES {u.cnes}{!u.ativo && ', desativada'}</span></td>
                <td>{u.tipo}</td>
                <td>{u.sala_vacina ? `Sim (${u.salas})` : u.atividade_imunizacao ? 'Declara vacinação, sem sala' : 'Não'}</td>
                <td>{u.equipes.length ? u.equipes.map((e) => e.tipo).join(', ') : '–'}</td>
                <td className="num text-end">{u.vinculos || '–'}</td>
                <td><SituacaoCoord s={u.coordenada.situacao} /></td>
              </tr>
            ))}</tbody>
          </table>
        </Rolavel>
        <details className="mt-3 text-caption text-ink-3">
          <summary className="cursor-pointer hover:text-ink-2">Fontes: CNES (DATASUS), IBGE (Censo 2022, Localidades 2022, base 1:250.000) e OpenStreetMap, lidos em {dados.fontes[0].data_extracao.split('-').reverse().join('/')}</summary>
          <ul className="mt-2 ms-4 space-y-1 text-ink-2 [overflow-wrap:anywhere]">
            {dados.fontes.map((f) => <li key={f.arquivo}><code className="text-[0.75rem]">{f.arquivo}</code>{f.observacao && `: ${f.observacao}`}</li>)}
          </ul>
        </details>
      </Secao>

      {terr && <Populacao terr={terr} />}

      {terr && (
        <Secao titulo="Microáreas" descricao="Recorte usado pelos agentes comunitários. Os números desta tabela são fictícios." acoes={<SeloDemo />}>
          <Rolavel rotulo="Microáreas">
            <table className="tabela demo-borda">
              <thead><tr><th>Microárea</th><th>Equipe</th><th>Agente comunitário</th><th className="text-end">Cadastros</th><th className="text-end">Crianças com vacina atrasada</th><th className="text-end">Gestantes</th></tr></thead>
              <tbody>{terr.microareas.map((m) => (
                <tr key={m.id}><td className="font-medium">{m.codigo}</td><td>{m.equipe_nome}</td><td>{m.acs ?? <span className="text-ink-3">Oculto para seu perfil</span>}</td><td className="num text-end">{m.cadastros}</td><td className="num text-end">{m.criancas_atrasadas}</td><td className="num text-end">{m.gestantes}</td></tr>
              ))}</tbody>
            </table>
          </Rolavel>
        </Secao>
      )}
    </Pagina>
  )
}

function SituacaoCoord({ s }: { s: string }) {
  if (s === 'coerente') return <span className="text-ink-2">Confere</span>
  if (s === 'suspeita') return <span className="inline-flex rounded-full px-2 py-0.5 text-caption font-medium text-warn bg-warn-soft">A conferir</span>
  if (s === 'sem_coordenada') return <span className="text-ink-3">Sem coordenada</span>
  return <span className="text-ink-3">–</span>
}

function Legenda() {
  return (
    <div className="px-3 py-2.5 border-t border-line flex flex-wrap gap-x-6 gap-y-2 text-caption text-ink-2">
      <div className="flex items-center gap-2">
        <span className="text-ink-3">Moradores por km²</span>
        <span className="flex">{DENS.map((d) => <span key={d.nome} className="flex flex-col items-center"><span className="block w-9 h-2.5" style={{ background: d.cor, borderInlineEnd: '1px solid #fff' }} /><span className="text-[0.6875rem] text-ink-3 mt-0.5 whitespace-nowrap px-0.5">{d.nome}</span></span>)}</span>
      </div>
      <span className="inline-flex items-center gap-1.5"><svg width="16" height="16" aria-hidden="true"><circle cx="8" cy="8" r="6" fill={AZUL} stroke={AZUL_ESC} strokeWidth="1.5" /></svg>Unidade ativa</span>
      <span className="inline-flex items-center gap-1.5"><svg width="20" height="20" aria-hidden="true"><circle cx="10" cy="10" r="8.5" fill="none" stroke={OURO} strokeWidth="3" /><circle cx="10" cy="10" r="5.5" fill={AZUL} /></svg>Com sala de vacina</span>
      <span className="inline-flex items-center gap-1.5"><svg width="16" height="16" aria-hidden="true"><circle cx="8" cy="8" r="6" fill={AZUL} stroke={TINTA} strokeWidth="1.5" strokeDasharray="2.5 2" /></svg>Coordenada a conferir</span>
      <span className="inline-flex items-center gap-1.5"><svg width="22" height="8" aria-hidden="true"><path d="M1 4h20" stroke={TINTA} strokeWidth="1.4" strokeDasharray="4 4" /></svg>Do setor até a sala mais próxima</span>
    </div>
  )
}

function PainelAcesso({ acesso, conferida, setConferida, nota, faixas, total }: { acesso: Acesso; conferida: boolean; setConferida: (b: boolean) => void; nota: string; faixas: number[]; total: number }) {
  const partes = [
    { k: 'ate_5' as const, nome: `Até ${faixas[0]} km`, cor: '#2f7d47' },
    { k: 'de_5_a_20' as const, nome: `${faixas[0]} a ${faixas[1]} km`, cor: '#7dbb8c' },
    { k: 'acima_20' as const, nome: `Mais de ${faixas[1]} km`, cor: '#c4e0ca' },
  ]
  const longe = [...acesso.setores].sort((a, b) => b.distancia_km - a.distancia_km)
  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-section font-semibold">Distância até uma sala de vacina</h2>
        <p className="text-caption text-ink-3 mt-1">Clique numa unidade no mapa para ver a ficha dela.</p>
      </div>
      <div role="radiogroup" aria-label="Coordenadas usadas" className="grid grid-cols-2 p-0.5 rounded-lg bg-sunken text-caption">
        {[{ v: false, t: 'Como estão no CNES' }, { v: true, t: 'Conferidas com o IBGE' }].map((o) => (
          <button key={String(o.v)} role="radio" aria-checked={conferida === o.v} onClick={() => setConferida(o.v)}
            className={`min-h-9 rounded-md px-2 font-medium transition-[background-color,color] duration-150 ${conferida === o.v ? 'bg-surface text-ink shadow-[0_0_0_1px_var(--color-line-strong)]' : 'text-ink-3 hover:text-ink'}`}>{o.t}</button>
        ))}
      </div>
      <figure>
        <figcaption className="sr-only">Moradores por distância em linha reta até a sala de vacina mais próxima</figcaption>
        <Revelar className="flex h-4 rounded overflow-hidden gap-[2px]">
          {partes.map((p) => <span key={p.k} className="barra-cresce h-full" aria-hidden="true" style={{ width: `${(acesso.faixas[p.k] / total) * 100}%`, background: p.cor }} />)}
        </Revelar>
        <dl className="mt-3 space-y-1.5">
          {partes.map((p) => (
            <div key={p.k} className="flex items-center gap-2">
              <span className="size-2.5 rounded-sm shrink-0" style={{ background: p.cor }} aria-hidden="true" />
              <dt className="text-ink-2">{p.nome}</dt>
              <dd className="ms-auto num"><span className="font-semibold">{fmt(acesso.faixas[p.k])}</span> <span className="text-ink-3 text-caption">({fmt((acesso.faixas[p.k] / total) * 100, 0)}%)</span></dd>
            </div>
          ))}
        </dl>
      </figure>
      <div>
        <h3 className="font-medium mb-1.5">Setores mais distantes</h3>
        <ol className="space-y-1.5 text-caption">
          {longe.slice(0, 4).map((s) => (
            <li key={s.setor} className="flex gap-2"><span className="num font-semibold w-14 shrink-0 text-end">{fmt(s.distancia_km, 1)} km</span><span className="text-ink-2">{fmt(s.populacao)} moradores (setor {s.setor.slice(-3)}), até {s.sala_mais_proxima}</span></li>
          ))}
        </ol>
      </div>
      <p className="text-caption text-ink-3">{nota} {conferida ? 'Nesta visão, as salas com coordenada suspeita foram postas no ponto da comunidade segundo o IBGE.' : 'Nesta visão, as salas estão onde o CNES diz. Três unidades rurais aparecem coladas na sede, o que indica coordenada errada no cadastro.'}</p>
    </div>
  )
}

function FichaUnidade({ u, fechar }: { u: Unidade; fechar: () => void }) {
  const c = u.coordenada
  return (
    <div className="space-y-4">
      <div className="flex items-start gap-3">
        <div className="min-w-0">
          <h2 className="text-section font-semibold leading-snug">{u.nome}</h2>
          <p className="text-caption text-ink-3 mt-0.5">{u.tipo}, CNES {u.cnes}{u.ativo ? '' : ', desativada'}</p>
        </div>
        <button className="btn min-h-9 px-2.5 ms-auto" onClick={fechar} aria-label="Fechar ficha e voltar ao resumo">Fechar</button>
      </div>
      <dl className="grid grid-cols-2 gap-3">
        <div><dt className="text-caption text-ink-3">Sala de vacina</dt><dd className="font-medium">{u.sala_vacina ? `Sim, ${u.salas}` : 'Não cadastrada'}</dd></div>
        <div><dt className="text-caption text-ink-3">Profissionais (vínculos)</dt><dd className="font-medium num">{u.vinculos || '–'}</dd></div>
      </dl>
      {(u.sala_vacina || u.atividade_imunizacao) && (
        <p className="text-caption text-ink-2">
          {u.sala_vacina && !u.servico_imunizacao && 'Tem sala de imunização cadastrada, mas não o serviço de imunização (código 174). Vale conferir o cadastro. '}
          {!u.sala_vacina && u.atividade_imunizacao && 'Declara vacinação como atividade, mas não tem sala de imunização cadastrada. Vale conferir o cadastro. '}
          {u.sala_vacina && u.servico_imunizacao && 'Sala e serviço de imunização cadastrados.'}
        </p>
      )}
      <div>
        <h3 className="font-medium mb-1">Equipes</h3>
        {u.equipes.length ? (
          <ul className="space-y-1">{u.equipes.map((e) => (
            <li key={e.ine} className="text-caption"><span className="font-medium text-ink">{e.tipo}</span> <span className="text-ink-2">{e.nome}</span><span className="text-ink-3"> ({e.profissionais} profissionais{e.acs ? `, ${e.acs} ACS` : ''})</span></li>
          ))}</ul>
        ) : <p className="text-caption text-ink-3">Nenhuma equipe cadastrada nesta unidade.</p>}
      </div>
      {u.profissionais.length > 0 && (
        <div>
          <h3 className="font-medium mb-1">Quem trabalha aqui</h3>
          <ul className="text-caption space-y-0.5">{u.profissionais.slice(0, 8).map((p) => (
            <li key={p.ocupacao} className="flex gap-2"><span className="text-ink-2 min-w-0">{p.ocupacao}</span><span className="ms-auto num">{p.vinculos}</span></li>
          ))}</ul>
          {u.profissionais.length > 8 && <p className="text-caption text-ink-3 mt-1">e mais {u.profissionais.length - 8} ocupações.</p>}
        </div>
      )}
      {u.equipamentos.length > 0 && (
        <div>
          <h3 className="font-medium mb-1">Equipamentos</h3>
          <ul className="text-caption space-y-0.5">{u.equipamentos.map((q) => <li key={q.equipamento} className="flex gap-2"><span className="text-ink-2">{q.equipamento}</span><span className="ms-auto num">{q.em_uso} de {q.existentes} em uso</span></li>)}</ul>
        </div>
      )}
      {u.servicos.length > 0 && (
        <div>
          <h3 className="font-medium mb-1">Serviços cadastrados</h3>
          <p className="text-caption text-ink-2">{u.servicos.join('; ')}.</p>
        </div>
      )}
      <div className={`rounded-lg p-3 text-caption ${c.situacao === 'suspeita' ? 'bg-warn-soft text-warn' : 'bg-sunken text-ink-2'}`}>
        <p className="font-semibold mb-0.5">Localização no mapa</p>
        {c.situacao === 'coerente' && <p>O ponto do CNES confere com {c.referencia} ({fmt(c.distancia_km ?? 0, 1)} km de diferença).</p>}
        {c.situacao === 'suspeita' && <p>O ponto do CNES fica a {fmt(c.distancia_km ?? 0, 0)} km de {c.referencia}, segundo {c.fonte_ref?.split(' (')[0]}. A linha vermelha no mapa liga os dois pontos. Pedir à equipe de cadastro que corrija no CNES.</p>}
        {c.situacao === 'sem_coordenada' && <p>O CNES não informa coordenada desta unidade.</p>}
      </div>
    </div>
  )
}

function Populacao({ terr }: { terr: Territorio }) {
  const c = terr.censo
  const maxPir = Math.max(...terr.piramide.flatMap((p) => [p.homens, p.mulheres]))
  return (
    <Secao titulo="Quem mora em Cutias" descricao="Censo 2022 do IBGE.">
      <div className="grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)] gap-4">
        <dl className="card p-5 grid grid-cols-2 gap-x-4 gap-y-4 content-start">
          {[
            ['Moradores', fmt(c.populacao)], ['Variação desde 2010', fmt(c.variacao_absoluta_2010_2022)],
            ['Zona urbana', fmt(c.urbana)], ['Zona rural', fmt(c.rural)],
            ['Domicílios ocupados', fmt(c.domicilios_particulares_permanentes_ocupados)], ['Moradores por domicílio', fmt(c.media_moradores_por_domicilio, 2)],
            ['Habitantes por km²', fmt(c.densidade_hab_km2, 2)], ['Setores censitários', '10'],
          ].map(([k, v]) => <div key={k}><dt className="text-caption text-ink-3">{k}</dt><dd className="num text-[1.25rem] font-semibold">{v}</dd></div>)}
        </dl>
        <figure className="card p-5">
          <figcaption className="font-medium mb-3">Pirâmide etária</figcaption>
          <table className="sr-only"><caption>Pirâmide etária por sexo</caption><thead><tr><th>Idade</th><th>Homens</th><th>Mulheres</th></tr></thead><tbody>{terr.piramide.map((p) => <tr key={p.faixa}><td>{p.faixa}</td><td>{p.homens}</td><td>{p.mulheres}</td></tr>)}</tbody></table>
          <Revelar>
          <div className="grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] gap-x-2 gap-y-[3px] text-caption" aria-hidden="true">
            <span className="text-end text-ink-3 pb-1">Homens</span><span className="text-ink-3 pb-1 text-center">Idade</span><span className="text-ink-3 pb-1">Mulheres</span>
            {[...terr.piramide].reverse().map((p, k) => (
              <div key={p.faixa} className="contents">
                <span className="flex justify-end items-center gap-1.5"><span className="num text-ink-3">{p.homens}</span><span className="barra-cresce-x origin-right h-3 rounded-s-sm bg-apoio" style={{ width: `${(p.homens / maxPir) * 70}%`, animationDelay: `${k * 30}ms` }} /></span>
                <span className="num text-ink-2 text-center w-[5.5rem] whitespace-nowrap">{p.faixa.replace(' anos', '').replace(' ou mais', '+')}</span>
                <span className="flex items-center gap-1.5"><span className="barra-cresce-x origin-left h-3 rounded-e-sm bg-ouro-ink" style={{ width: `${(p.mulheres / maxPir) * 70}%`, animationDelay: `${k * 30}ms` }} /><span className="num text-ink-3">{p.mulheres}</span></span>
              </div>
            ))}
          </div>
          </Revelar>
        </figure>
      </div>
    </Secao>
  )
}
