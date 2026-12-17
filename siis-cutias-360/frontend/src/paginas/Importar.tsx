import { DragEvent, useRef, useState } from 'react'
import { useMeta } from '../App'
import { Estado, Pagina, Rolavel, Secao, useDados } from '../componentes/ui'
import { baixarBytes, enviarArquivo, ErroApi, ESTATICO, fmt } from '../servicos/api'
import { Analise, analisarNoNavegador, Carga, MetaImportacao } from '../servicos/importacao'

const ROTULO_TIPO: Record<string, string> = { data: 'data', numero: 'número', competencia: 'mês/ano', codigo: 'código', texto: 'texto' }

function Marca({ ok, aviso }: { ok: boolean; aviso?: boolean }) {
  const cor = ok ? 'text-good' : aviso ? 'text-warn' : 'text-bad'
  return (
    <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" className={`shrink-0 mt-0.5 ${cor}`} fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      {ok ? <path d="m3.5 8.5 3 3 6-7" /> : aviso ? <><path d="M8 3.5v5.5" /><circle cx="8" cy="12" r=".6" fill="currentColor" /></> : <path d="m4.5 4.5 7 7m0-7-7 7" />}
    </svg>
  )
}

const dataHora = (iso: string) => (iso ? iso.slice(0, 16).split('T').map((x, i) => (i ? x : x.split('-').reverse().join('/'))).join(' às ') : '–')

export default function Importar() {
  const { meta } = useMeta()
  const { dados, erro, recarregar } = useDados<MetaImportacao>('/importacao')
  const [analise, setAnalise] = useState<Analise | null>(null)
  const [carga, setCarga] = useState<Carga | null>(null)
  const [falha, setFalha] = useState<string | null>(null)
  const [ocupado, setOcupado] = useState(false)
  const [layout, setLayout] = useState('')
  const [exemplo, setExemplo] = useState('')
  const [arrastando, setArrastando] = useState(false)
  const [pasta, setPasta] = useState<{ arquivo: string; situacao: string; mensagem: string }[] | null>(null)
  const [historicoLocal, setHistoricoLocal] = useState<MetaImportacao['historico']>([])
  const entrada = useRef<HTMLInputElement>(null)
  if (!dados) return <Pagina titulo="Importar dados"><Estado erro={erro} carregando /></Pagina>
  const podePasta = ['admin_ti', 'gestor'].includes(meta!.usuario.perfil)

  async function analisar(nome: string, bytes: Uint8Array) {
    setOcupado(true); setFalha(null); setAnalise(null); setCarga(null)
    try {
      const m = layout ? { ...dados!, layouts: dados!.layouts.filter((l) => l.codigo === layout) } : dados!
      const r = ESTATICO ? await analisarNoNavegador(nome, bytes, m)
        : await enviarArquivo<Analise>(`/importacao/previa?nome=${encodeURIComponent(nome)}${layout ? `&layout=${layout}` : ''}`, bytes)
      if (ESTATICO) {
        const ja = historicoLocal.find((h) => h.mensagem.includes(r.hash))
        r.ja_carregado_em = ja ? dataHora(ja.fim) : null
      }
      setAnalise(r)
    } catch (e) {
      setFalha(e instanceof ErroApi ? e.message : 'Não consegui ler o arquivo.')
    } finally {
      setOcupado(false)
    }
  }

  async function escolher(arquivos: FileList | null) {
    const f = arquivos?.[0]
    if (f) analisar(f.name, new Uint8Array(await f.arrayBuffer()))
  }

  async function usarExemplo() {
    if (!exemplo) return
    try {
      let bytes: Uint8Array
      if (ESTATICO) {
        const todos: Record<string, string> = await (await fetch('snapshot/importacao__exemplos.json')).json()
        bytes = Uint8Array.from(atob(todos[exemplo]), (c) => c.charCodeAt(0))
      } else bytes = await baixarBytes(`/importacao/exemplo/${encodeURIComponent(exemplo)}`)
      analisar(exemplo, bytes)
    } catch {
      setFalha('Não consegui abrir o exemplo.')
    }
  }

  async function carregar() {
    if (!analise) return
    setOcupado(true); setFalha(null)
    try {
      if (ESTATICO) {
        const agora = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString()
        setCarga({ ...analise, tabela: `bronze_import_${analise.layout!.codigo}`, carregadas: analise.validas, movido_para: null, simulado: true })
        setHistoricoLocal((h) => [{ id: Date.now(), fonte: `Importação: ${analise.layout!.fonte}`, inicio: agora, fim: agora, situacao: 'simulado', registros: analise.validas, mensagem: `${analise.arquivo} (simulação no navegador); sha256 ${analise.hash}` }, ...h])
      } else {
        setCarga(await enviarArquivo<Carga>(`/importacao/carregar/${analise.hash}${layout ? `?layout=${layout}` : ''}`))
        recarregar()
      }
    } catch (e) {
      setFalha(e instanceof ErroApi ? e.message : 'Não foi possível carregar.')
    } finally {
      setOcupado(false)
    }
  }

  async function processarPasta() {
    setOcupado(true)
    try {
      setPasta((await enviarArquivo<{ resultado: any[] }>('/importacao/pasta')).resultado)
      recarregar()
    } catch (e) {
      setFalha(e instanceof ErroApi ? e.message : 'Não foi possível processar a pasta.')
    } finally {
      setOcupado(false)
    }
  }

  const soltar = (e: DragEvent) => { e.preventDefault(); setArrastando(false); escolher(e.dataTransfer.files) }
  const historico = [...historicoLocal, ...dados.historico]
  const a = analise

  return (
    <Pagina titulo="Importar dados" intro="Para os sistemas que não têm API aberta ao município: exporte o arquivo no próprio sistema e envie aqui. O SIIS só lê o arquivo; não entra no sistema de origem e não usa senha de ninguém.">
      {ESTATICO && (
        <p className="card p-3 text-caption text-ink-2 max-w-[75ch]">
          Nesta versão por link, o arquivo é lido <strong>no seu navegador</strong>, com as mesmas regras do sistema instalado, e nada é enviado ou gravado. Aceita CSV e DBF; XLSX só no sistema instalado.
        </p>
      )}

      <Secao titulo="Enviar arquivo" descricao={`CSV, DBF ou XLSX de até ${dados.limite_mb} MB. Colunas com nome, CPF, CNS, endereço ou telefone são apagadas na leitura.`}>
        <div className="grid grid-cols-[minmax(0,1fr)] lg:grid-cols-[minmax(0,1fr)_20rem] gap-4">
          <label
            onDragOver={(e) => { e.preventDefault(); setArrastando(true) }} onDragLeave={() => setArrastando(false)} onDrop={soltar}
            className={`card flex flex-col items-center justify-center gap-2 p-8 text-center cursor-pointer border-2 border-dashed transition-colors ${arrastando ? 'border-accent-ink bg-accent-soft' : 'border-line-strong hover:bg-hover'}`}>
            <svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className="text-ink-3">
              <path d="M12 15V4m0 0L7.5 8.5M12 4l4.5 4.5M4 15v3.5A1.5 1.5 0 0 0 5.5 20h13a1.5 1.5 0 0 0 1.5-1.5V15" />
            </svg>
            <span className="font-medium">Arraste o arquivo aqui ou clique para escolher</span>
            <span className="text-caption text-ink-3">O tipo de arquivo é reconhecido pelos títulos das colunas</span>
            <input ref={entrada} type="file" accept=".csv,.txt,.dbf,.xlsx" className="sr-only" onChange={(e) => { escolher(e.target.files); e.target.value = '' }} />
          </label>
          <div className="space-y-4">
            <div>
              <label htmlFor="tipo-arq" className="block text-caption text-ink-2 mb-1">Tipo de arquivo</label>
              <select id="tipo-arq" className="campo w-full" value={layout} onChange={(e) => setLayout(e.target.value)}>
                <option value="">Reconhecer sozinho</option>
                {dados.layouts.map((l) => <option key={l.codigo} value={l.codigo}>{l.fonte}: {l.nome}</option>)}
              </select>
            </div>
            <div>
              <label htmlFor="exemplo" className="block text-caption text-ink-2 mb-1">Ou teste com um arquivo de exemplo (fictício)</label>
              <div className="flex gap-2">
                <select id="exemplo" className="campo flex-1 min-w-0" value={exemplo} onChange={(e) => setExemplo(e.target.value)}>
                  <option value="">Escolha um exemplo</option>
                  {dados.exemplos.filter((n) => !ESTATICO || !n.endsWith('.xlsx')).map((n) => <option key={n} value={n}>{n}</option>)}
                </select>
                <button type="button" className="btn" disabled={!exemplo || ocupado} onClick={usarExemplo}>Testar</button>
              </div>
            </div>
          </div>
        </div>

        <div aria-live="polite" className="mt-4 space-y-4">
          {ocupado && <p className="text-ink-2">Lendo o arquivo…</p>}
          {falha && <p className="card p-4 border-bad/40 text-bad" role="alert">{falha}</p>}
          {a && (
            <div className="card p-4 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="text-caption text-ink-3">{a.arquivo} · {a.formato.toUpperCase()}</p>
                  <h3 className="font-semibold">{a.reconhecido ? `${a.layout!.fonte}: ${a.layout!.nome}` : a.layout ? `Parece ${a.layout.fonte}, mas está incompleto` : 'Arquivo não reconhecido'}</h3>
                </div>
                {a.reconhecido && <span className={`inline-flex rounded-full px-2 py-0.5 text-caption font-medium whitespace-nowrap ${a.layout!.conferencia === 'conferido' ? 'text-good bg-good-soft' : 'text-warn bg-warn-soft'}`}>{a.layout!.conferencia === 'conferido' ? 'Layout conferido' : 'Layout a conferir'}</span>}
              </div>
              <ul className="space-y-1.5 text-ink-2">
                <li className="flex gap-2"><Marca ok={a.reconhecido} />{a.mensagem}</li>
                {a.reconhecido && <li className="flex gap-2"><Marca ok />Colunas reconhecidas: {a.colunas?.join(', ')}</li>}
                {(a.avisos || []).map((t) => <li key={t} className="flex gap-2"><Marca ok={/^As? colunas? /.test(t)} aviso />{t}</li>)}
                {!a.reconhecido && a.colunas_descartadas.length > 0 && <li className="flex gap-2"><Marca ok />{a.colunas_descartadas.length === 1 ? `A coluna ${a.colunas_descartadas[0]} identifica pessoas e foi apagada` : `As colunas ${a.colunas_descartadas.join(', ')} identificam pessoas e foram apagadas`} na leitura.</li>}
                {a.colunas_ignoradas.length > 0 && <li className="flex gap-2 text-caption text-ink-3"><span className="w-4 shrink-0" />Colunas ignoradas (não fazem parte do layout): {a.colunas_ignoradas.join(', ')}</li>}
              </ul>

              {a.problemas.length > 0 && (
                <div>
                  <h4 className="text-ink-2 font-semibold mb-1">Valores com problema</h4>
                  <Rolavel rotulo="Valores com problema">
                    <table className="tabela">
                      <thead><tr><th>Coluna</th><th>Esperado</th><th className="text-end">Linhas</th><th>Exemplos</th></tr></thead>
                      <tbody>{a.problemas.map((p) => (
                        <tr key={p.coluna}><td className="font-medium">{p.coluna}</td><td>{ROTULO_TIPO[p.tipo] ?? p.tipo}</td><td className="num text-end">{fmt(p.quantidade)}</td>
                          <td className="text-caption">{p.exemplos.map((x) => `linha ${x.linha}: “${x.valor}”`).join('; ')}</td></tr>
                      ))}</tbody>
                    </table>
                  </Rolavel>
                </div>
              )}

              {a.previa.length > 0 && (
                <div>
                  <h4 className="text-ink-2 font-semibold mb-1">Prévia das primeiras linhas, como serão gravadas</h4>
                  <Rolavel rotulo="Prévia do arquivo">
                    <table className="tabela">
                      <thead><tr><th className="text-end">Linha</th>{a.colunas!.map((c) => <th key={c}>{c}</th>)}</tr></thead>
                      <tbody>{a.previa.map((r) => (
                        <tr key={r._linha}><td className="num text-end text-ink-3">{r._linha}</td>{a.colunas!.map((c) => <td key={c} className="whitespace-nowrap">{r[c] === null ? <span className="text-ink-3">–</span> : typeof r[c] === 'number' ? <span className="num">{fmt(r[c], Number.isInteger(r[c]) ? 0 : 2)}</span> : String(r[c])}</td>)}</tr>
                      ))}</tbody>
                    </table>
                  </Rolavel>
                </div>
              )}

              {a.ja_carregado_em && !carga && (
                <p className="flex gap-2 text-ink-2"><Marca ok={false} aviso />Este mesmo arquivo (mesma impressão digital) já foi carregado em {a.ja_carregado_em}. Não precisa carregar de novo.</p>
              )}
              {a.reconhecido && a.validas > 0 && !carga && !a.ja_carregado_em && (
                <div className="flex flex-wrap items-center gap-3">
                  <button type="button" className="btn btn-primario" disabled={ocupado} onClick={carregar}>Carregar {fmt(a.validas)} linhas</button>
                  <span className="text-caption text-ink-3">Vai para a camada bronze com o nome do arquivo, a data e a impressão digital (SHA-256) em cada linha.</span>
                </div>
              )}
              {carga && (
                <p className="flex gap-2 text-ink-2" role="status"><Marca ok />
                  {carga.simulado
                    ? <span>Simulação: no sistema instalado, {fmt(carga.carregadas)} linhas iriam para <code>{carga.tabela}</code> e o arquivo seria movido para <code>entrada/processados/</code>.</span>
                    : <span>{fmt(carga.carregadas)} linhas gravadas em <code>{carga.tabela}</code>. Arquivo movido para <code>{carga.movido_para}</code>.</span>}
                </p>
              )}
            </div>
          )}
        </div>
      </Secao>

      {!ESTATICO && (
        <Secao titulo="Pasta de entrada" descricao="Quem preferir pode deixar os arquivos na pasta entrada/ do servidor. A rotina lê um por um; um arquivo com problema não impede os outros.">
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-ink-2">{dados.pendentes.length ? `${dados.pendentes.length} arquivo(s) esperando: ${dados.pendentes.join(', ')}` : 'Nenhum arquivo esperando na pasta.'}</p>
            {podePasta && dados.pendentes.length > 0 && <button type="button" className="btn" disabled={ocupado} onClick={processarPasta}>Processar agora</button>}
          </div>
          {pasta && <ul className="mt-3 space-y-1 text-ink-2">{pasta.map((r) => <li key={r.arquivo} className="flex gap-2"><Marca ok={r.situacao === 'ok'} /><span><strong className="font-medium">{r.arquivo}</strong>: {r.mensagem}</span></li>)}</ul>}
        </Secao>
      )}

      <Secao titulo="Arquivos aceitos" descricao={<>Os layouts ficam em <code>parametros/layouts_importacao.yaml</code>. “A conferir” quer dizer que os nomes das colunas precisam ser confirmados com um arquivo real exportado pelo município; o ajuste é no arquivo de parâmetros, sem programar.</>}>
        <Rolavel rotulo="Arquivos aceitos">
          <table className="tabela">
            <thead><tr><th>Fonte</th><th>Arquivo esperado</th><th>Colunas obrigatórias</th><th>Formatos</th><th>Layout</th></tr></thead>
            <tbody>{dados.layouts.map((l) => (
              <tr key={l.codigo}>
                <td><span className="font-medium">{l.fonte}</span><br /><span className="text-caption text-ink-3">{l.nome}</span></td>
                <td className="text-caption">{l.arquivo}</td>
                <td className="text-caption [overflow-wrap:anywhere]">{Object.entries(l.colunas).filter(([, c]) => c.obrigatoria).map(([n]) => n).join(', ')}</td>
                <td className="text-caption uppercase">{l.formatos.join(', ')}</td>
                <td><span className={`inline-flex rounded-full px-2 py-0.5 text-caption font-medium whitespace-nowrap ${l.conferencia === 'conferido' ? 'text-good bg-good-soft' : 'text-warn bg-warn-soft'}`}>{l.conferencia === 'conferido' ? 'Conferido' : 'A conferir'}</span></td>
              </tr>
            ))}</tbody>
          </table>
        </Rolavel>
      </Secao>

      <Secao titulo="Últimas importações" descricao="Cada tentativa fica registrada, com erro ou sem erro.">
        {historico.length === 0 ? <p className="text-ink-3">Nenhuma importação ainda.</p> : (
          <Rolavel rotulo="Últimas importações">
            <table className="tabela">
              <thead><tr><th>Quando</th><th>Fonte</th><th>Resultado</th><th className="text-end">Linhas</th><th>Detalhe</th></tr></thead>
              <tbody>{historico.map((h) => (
                <tr key={h.id}>
                  <td className="num whitespace-nowrap">{dataHora(h.fim)}</td>
                  <td>{h.fonte.replace('Importação: ', '')}</td>
                  <td><span className={`inline-flex rounded-full px-2 py-0.5 text-caption font-medium ${h.situacao === 'ok' ? 'text-good bg-good-soft' : h.situacao === 'simulado' ? 'text-ink-2 bg-sunken' : 'text-bad bg-bad-soft'}`}>{h.situacao === 'ok' ? 'Carregado' : h.situacao === 'simulado' ? 'Simulado' : 'Erro'}</span></td>
                  <td className="num text-end">{fmt(h.registros)}</td>
                  <td className="text-caption [overflow-wrap:anywhere]">{h.mensagem.replace(/; sha256 [0-9a-f]{64}/, '')}</td>
                </tr>
              ))}</tbody>
            </table>
          </Rolavel>
        )}
      </Secao>
    </Pagina>
  )
}
