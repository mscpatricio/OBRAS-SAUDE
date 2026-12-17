// Importação assistida: tipos e análise no navegador.
// No sistema instalado quem analisa é o servidor (backend/etl/importar.py). Na versão de apresentação
// por link não há servidor, então a mesma regra roda aqui: lê CSV ou DBF, apaga colunas que identificam
// pessoas, reconhece o layout e valida. Nada é gravado nem enviado.
import { ErroApi } from './api'

export type Coluna = { obrigatoria: boolean; tipo: 'texto' | 'data' | 'numero' | 'competencia' | 'codigo'; sinonimos?: string[]; chaves: string[] }
export type Layout = {
  codigo: string; fonte: string; nome: string; arquivo: string; modulo: string; formatos: string[]; conferencia: string; nota?: string | null
  municipio?: string | null; colunas: Record<string, Coluna>; descartar: string[]; chaves_descartar: string[]
}
export type MetaImportacao = {
  layouts: Layout[]; padroes_identificacao: string[]; limite_mb: number; municipio_ibge6: string
  historico: { id: number; fonte: string; inicio: string; fim: string; situacao: string; registros: number; mensagem: string }[]
  pendentes: string[]; exemplos: string[]
}
export type Problema = { coluna: string; tipo: string; quantidade: number; exemplos: { linha: number; valor: string }[] }
export type Analise = {
  arquivo: string; hash: string; formato: string; reconhecido: boolean
  layout: { codigo: string; fonte: string; nome: string; modulo: string; conferencia: string; nota?: string | null } | null
  faltam: string[]; mensagem: string; colunas_descartadas: string[]; colunas_ignoradas: string[]
  linhas: number; validas: number; rejeitadas: number; problemas: Problema[]; avisos?: string[]; colunas?: string[]
  previa: Record<string, any>[]; ja_carregado_em?: string | null
}
export type Carga = Analise & { tabela: string; carregadas: number; movido_para: string | null; simulado?: boolean }

const ACEITOS = ['.csv', '.txt', '.dbf', '.xlsx']

export const chave = (s: string) =>
  String(s ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toUpperCase().replace(/[^A-Z0-9]+/g, '_').replace(/^_+|_+$/g, '')

function decodificar(b: Uint8Array): string {
  try {
    return new TextDecoder('utf-8', { fatal: true }).decode(b).replace(/^\uFEFF/, '')
  } catch {
    return new TextDecoder('windows-1252').decode(b)
  }
}

function lerCsv(b: Uint8Array): string[][] {
  const t = decodificar(b)
  const amostra = t.split(/\r?\n/).slice(0, 20).join('\n')
  const sep = [';', ',', '\t', '|'].reduce((m, s) => (amostra.split(s).length > amostra.split(m).length ? s : m), ';')
  const linhas: string[][] = []
  let campo = '', linha: string[] = [], aspas = false
  for (let i = 0; i < t.length; i++) {
    const c = t[i]
    if (aspas) {
      if (c === '"' && t[i + 1] === '"') { campo += '"'; i++ }
      else if (c === '"') aspas = false
      else campo += c
    } else if (c === '"') aspas = true
    else if (c === sep) { linha.push(campo); campo = '' }
    else if (c === '\n' || c === '\r') {
      if (c === '\r' && t[i + 1] === '\n') i++
      linha.push(campo); campo = ''
      if (linha.some((x) => x.trim())) linhas.push(linha)
      linha = []
    } else campo += c
  }
  linha.push(campo)
  if (linha.some((x) => x.trim())) linhas.push(linha)
  return linhas
}

function lerDbf(b: Uint8Array): string[][] {
  if (b.length < 33) throw new ErroApi(422, 'O arquivo DBF está vazio ou incompleto.')
  const v = new DataView(b.buffer, b.byteOffset, b.byteLength)
  const n = v.getUint32(4, true), cab = v.getUint16(8, true), tam = v.getUint16(10, true)
  const lat = new TextDecoder('latin1')
  const campos: [string, number][] = []
  for (let p = 32; p + 32 <= cab && b[p] !== 0x0d; p += 32) {
    const bruto = b.slice(p, p + 11)
    const fim = bruto.indexOf(0)
    campos.push([lat.decode(fim >= 0 ? bruto.slice(0, fim) : bruto).trim(), b[p + 16]])
  }
  const linhas: string[][] = [campos.map((c) => c[0])]
  for (let i = 0; i < n; i++) {
    const ini = cab + i * tam
    if (ini + tam > b.length || b[ini] === 0x2a) continue
    let p = ini + 1
    linhas.push(campos.map(([, l]) => { const s = lat.decode(b.slice(p, p + l)).trim(); p += l; return s }))
  }
  return linhas
}

function casar(l: Layout, cab: string[]) {
  const ks = cab.map(chave)
  const mapa: Record<string, number> = {}
  const faltam: string[] = []
  for (const [nome, c] of Object.entries(l.colunas)) {
    const i = ks.findIndex((k) => c.chaves.includes(k))
    if (i >= 0) mapa[nome] = i
    else if (c.obrigatoria) faltam.push(nome)
  }
  const obrig = Object.values(l.colunas).filter((c) => c.obrigatoria).length
  return { mapa, faltam, nota: obrig ? (obrig - faltam.length) / obrig : 0, achadas: Object.keys(mapa).length }
}

const DATA: [RegExp, (s: string) => [number, number, number]][] = [
  [/^(\d{4})-(\d{2})-(\d{2})/, (s) => [+s.slice(0, 4), +s.slice(5, 7), +s.slice(8, 10)]],
  [/^(\d{2})\/(\d{2})\/(\d{4})$/, (s) => [+s.slice(6, 10), +s.slice(3, 5), +s.slice(0, 2)]],
  [/^\d{8}$/, (s) => [+s.slice(0, 4), +s.slice(4, 6), +s.slice(6, 8)]],
]

export function normalizar(valor: string, tipo: Coluna['tipo']): [any, boolean] {
  const v = (valor ?? '').trim()
  if (v === '') return [null, true]
  if (tipo === 'data') {
    for (const [rx, partes] of DATA) {
      if (rx.test(v)) {
        const [a, m, d] = partes(v)
        const dt = new Date(Date.UTC(a, m - 1, d))
        const ok = dt.getUTCFullYear() === a && dt.getUTCMonth() === m - 1 && dt.getUTCDate() === d
        return ok ? [dt.toISOString().slice(0, 10), true] : [v, false]
      }
    }
    return [v, false]
  }
  if (tipo === 'competencia') {
    let m = v.match(/^(\d{4})-?(\d{2})(-\d{2})?$/)
    let a: string, mes: string
    if (m) { a = m[1]; mes = m[2] } else {
      m = v.match(/^(\d{2})\/(\d{4})$/)
      if (!m) return [v, false]
      a = m[2]; mes = m[1]
    }
    return +mes >= 1 && +mes <= 12 ? [`${a}-${mes}`, true] : [v, false]
  }
  if (tipo === 'numero') {
    let s = v.replace('R$', '').replace(/\s/g, '')
    if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.')
    const n = Number(s)
    return isFinite(n) && s !== '' ? [n, true] : [v, false]
  }
  return [v, true]
}

async function sha256(b: Uint8Array) {
  if (!crypto?.subtle) return ''
  const h = await crypto.subtle.digest('SHA-256', b as unknown as ArrayBuffer)
  return [...new Uint8Array(h)].map((x) => x.toString(16).padStart(2, '0')).join('')
}

export async function analisarNoNavegador(nome: string, b: Uint8Array, meta: MetaImportacao): Promise<Analise> {
  const ext = (nome.match(/\.[^.]+$/)?.[0] || '').toLowerCase()
  if (!ACEITOS.includes(ext)) throw new ErroApi(422, `Formato ${ext || 'sem extensão'} não aceito. Envie CSV, DBF ou XLSX.`)
  if (!b.length) throw new ErroApi(422, 'O arquivo está vazio.')
  if (b.length > meta.limite_mb * 1024 * 1024) throw new ErroApi(422, `Arquivo maior que ${meta.limite_mb} MB. Exporte por período menor.`)
  if (ext === '.xlsx') throw new ErroApi(422, 'Nesta versão por link o navegador lê CSV e DBF. Arquivos XLSX são lidos no sistema instalado; salve a planilha como CSV para testar aqui.')
  const linhas = ext === '.dbf' ? lerDbf(b) : lerCsv(b)
  if (!linhas.length) throw new ErroApi(422, 'O arquivo não tem linhas.')
  let melhor: { cand: number[]; l: Layout; r: ReturnType<typeof casar>; i: number } | null = null
  linhas.slice(0, 15).forEach((linha, i) => meta.layouts.forEach((l) => {
    const r = casar(l, linha)
    const cand = [r.nota, r.achadas, -i]
    const maior = !melhor || cand[0] > melhor.cand[0] || (cand[0] === melhor.cand[0] && (cand[1] > melhor.cand[1] || (cand[1] === melhor.cand[1] && cand[2] > melhor.cand[2])))
    if (maior) melhor = { cand, l, r, i }
  }))
  const { l, r, i: lt } = melhor!
  const titulos = linhas[lt]
  const reconhecidas = new Set(Object.values(r.mapa).map((i) => titulos[i]))
  const pessoal = (t: string) => {
    const k = chave(t)
    if (l.chaves_descartar.includes(k)) return true
    if (Object.values(l.colunas).some((c) => c.chaves.includes(k))) return false
    return meta.padroes_identificacao.some((p) => new RegExp(p).test(k))
  }
  const descartadas = titulos.filter((t) => t.trim() && pessoal(t))
  const ignoradas = titulos.filter((t) => t.trim() && !reconhecidas.has(t) && !descartadas.includes(t))
  const lay = { codigo: l.codigo, fonte: l.fonte, nome: l.nome, modulo: l.modulo, conferencia: l.conferencia, nota: l.nota }
  const base = { arquivo: nome, hash: await sha256(b), formato: ext.slice(1), colunas_descartadas: descartadas, colunas_ignoradas: ignoradas }
  if (r.faltam.length) {
    const obrig = Object.values(l.colunas).filter((c) => c.obrigatoria).length
    const perto = Object.keys(r.mapa).length > 0 && r.faltam.length < obrig
    return {
      ...base, reconhecido: false, layout: perto ? lay : null, faltam: perto ? r.faltam : [], linhas: 0, validas: 0, rejeitadas: 0, problemas: [], previa: [],
      mensagem: perto
        ? `Parece ${l.nome} (${l.fonte}), mas faltam as colunas: ${r.faltam.join(', ')}. Confira se exportou o relatório completo.`
        : 'Não reconheci este arquivo. Ele não bate com nenhum dos layouts cadastrados. Confira a lista de arquivos aceitos ou peça para incluir um layout novo em parametros/layouts_importacao.yaml.',
    }
  }
  const registros: Record<string, any>[] = []
  const problemas: Record<string, Problema> = {}
  let rejeitadas = 0, outro = 0
  linhas.slice(lt + 1).forEach((linha, j) => {
    const n = lt + 2 + j
    const reg: Record<string, any> = { _linha: n }
    let ruim = false
    for (const [col, idx] of Object.entries(r.mapa)) {
      const esp = l.colunas[col]
      const bruto = linha[idx] ?? ''
      const [valor, ok] = normalizar(bruto, esp.tipo)
      if (!ok || (esp.obrigatoria && valor === null)) {
        const p = (problemas[col] ??= { coluna: col, tipo: esp.tipo, quantidade: 0, exemplos: [] })
        p.quantidade++
        if (p.exemplos.length < 3) p.exemplos.push({ linha: n, valor: bruto.slice(0, 40) || '(vazio)' })
        if (esp.obrigatoria) ruim = true
      }
      reg[col] = valor
    }
    if (l.municipio && reg[l.municipio] && !String(reg[l.municipio]).startsWith(meta.municipio_ibge6)) outro++
    if (ruim) rejeitadas++
    else registros.push(reg)
  })
  const total = registros.length + rejeitadas
  const avisos: string[] = []
  if (outro) avisos.push(`${outro} linha(s) são de outro município (código diferente de ${meta.municipio_ibge6}). Elas serão carregadas, mas não entram nos indicadores de Cutias.`)
  if (descartadas.length) avisos.push((descartadas.length === 1 ? `A coluna ${descartadas[0]} identifica pessoas e foi apagada` : `As colunas ${descartadas.join(', ')} identificam pessoas e foram apagadas`) + ' na leitura. Não vão para o banco nem para a prévia.')
  if (l.conferencia !== 'conferido') avisos.push('Layout ainda não conferido com um arquivo real do município (CONFERIR_LAYOUT).')
  if (!total) return { ...base, reconhecido: true, layout: lay, faltam: [], mensagem: 'O arquivo tem os títulos certos, mas nenhuma linha de dados.', linhas: 0, validas: 0, rejeitadas: 0, problemas: [], previa: [], avisos }
  return {
    ...base, reconhecido: true, layout: lay, faltam: [], linhas: total, validas: registros.length, rejeitadas, problemas: Object.values(problemas), avisos,
    colunas: Object.keys(r.mapa), previa: registros.slice(0, 8),
    mensagem: `Reconhecido como ${l.nome} (${l.fonte}). ${registros.length} de ${total} linhas prontas para carregar` + (rejeitadas ? `; ${rejeitadas} com campo obrigatório vazio ou inválido ${rejeitadas === 1 ? 'fica' : 'ficam'} de fora.` : '.'),
  }
}
