import { existsSync } from 'node:fs';
import { mkdir, readdir, readFile, writeFile, copyFile } from 'node:fs/promises';
import path from 'node:path';

export interface DescricaoModelo {
  id: string;
  titulo: string;
  descricao: string;
  /** Nome do programa dentro do modelo, trocado pelo nome do projeto novo. */
  base: string;
}

export interface ProjetoCriado {
  dir: string;
  lpi: string;
  nome: string;
}

/** Configuracao que a IDE grava em cada projeto. */
export interface ConfigProjeto {
  nome: string;
  modelo: string;
  criadoEm: string;
  descricao: string;
  /** Plano proposto pelo Arquiteto (formato em @pascalina/agent). */
  plano: unknown | null;
  /** true depois que a pessoa aprova o plano. */
  planoAprovado: boolean;
  provedor: 'claude' | 'ollama' | null;
  tentativasPorBuild: number;
}

const RESERVADAS = new Set(
  (
    'and array as asm begin case class const constructor destructor div do downto else end except ' +
    'exports file finalization finally for function goto if implementation in inherited initialization ' +
    'inline interface is label library mod nil not object of on or packed procedure program property ' +
    'raise record repeat resourcestring set shl shr string then threadvar to try type unit until uses ' +
    'var while with xor'
  ).split(' '),
);

/** Devolve a mensagem de erro, ou null quando o nome serve como identificador Pascal. */
export function validarNomeProjeto(nome: string): string | null {
  if (nome.trim() === '') return 'Dê um nome ao projeto.';
  if (!/^[A-Za-z][A-Za-z0-9_]*$/.test(nome)) {
    return 'Use apenas letras sem acento, números e sublinhado, começando por letra (ex.: CadastroClientes).';
  }
  if (nome.length > 60) return 'O nome pode ter no máximo 60 caracteres.';
  if (RESERVADAS.has(nome.toLowerCase())) return `"${nome}" é palavra reservada do Pascal; escolha outro nome.`;
  return null;
}

export async function lerDescricaoModelo(dirModelo: string): Promise<DescricaoModelo> {
  const texto = await readFile(path.join(dirModelo, 'modelo.json'), 'utf8');
  return JSON.parse(texto) as DescricaoModelo;
}

/** Lista os modelos disponiveis em templates/. */
export async function listarModelos(dirModelos: string): Promise<DescricaoModelo[]> {
  const modelos: DescricaoModelo[] = [];
  for (const item of await readdir(dirModelos, { withFileTypes: true })) {
    if (!item.isDirectory()) continue;
    const dir = path.join(dirModelos, item.name);
    if (existsSync(path.join(dir, 'modelo.json'))) modelos.push(await lerDescricaoModelo(dir));
  }
  return modelos.sort((a, b) => a.titulo.localeCompare(b.titulo, 'pt-BR'));
}

function escaparRegex(texto: string): string {
  return texto.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

/**
 * Cria um projeto Lazarus comum a partir de um modelo: copia os arquivos,
 * troca o nome do programa no .lpi e no .lpr e grava o pascalina.json.
 */
export async function criarProjetoDeModelo(opcoes: {
  dirModelo: string;
  dirDestino: string;
  nome: string;
}): Promise<ProjetoCriado> {
  const { dirModelo, dirDestino, nome } = opcoes;
  const invalido = validarNomeProjeto(nome);
  if (invalido) throw new Error(invalido);

  const modelo = await lerDescricaoModelo(dirModelo);
  const arquivos = (await readdir(dirModelo, { withFileTypes: true }))
    .filter((a) => a.isFile() && a.name !== 'modelo.json')
    .map((a) => a.name);

  // o programa nao pode ter o mesmo nome de uma unit do modelo
  const units = arquivos.map((a) => path.parse(a).name.toLowerCase()).filter((u) => u !== modelo.base.toLowerCase());
  if (units.includes(nome.toLowerCase())) {
    throw new Error(`O modelo já tem uma unit chamada "${nome}"; escolha outro nome.`);
  }

  if (existsSync(dirDestino) && (await readdir(dirDestino)).length > 0) {
    throw new Error(`A pasta ${dirDestino} já existe e não está vazia.`);
  }
  await mkdir(dirDestino, { recursive: true });

  const trocaNome = new RegExp(`\\b${escaparRegex(modelo.base)}\\b`, 'g');
  for (const arquivo of arquivos) {
    const { name, ext } = path.parse(arquivo);
    const ehPrincipal = name === modelo.base && (ext === '.lpi' || ext === '.lpr');
    const destino = path.join(dirDestino, ehPrincipal ? `${nome}${ext}` : arquivo);
    if (ehPrincipal) {
      const texto = await readFile(path.join(dirModelo, arquivo), 'utf8');
      await writeFile(destino, texto.replace(trocaNome, nome), 'utf8');
    } else {
      await copyFile(path.join(dirModelo, arquivo), destino);
    }
  }

  const config: ConfigProjeto = {
    nome,
    modelo: modelo.id,
    criadoEm: new Date().toISOString(),
    descricao: '',
    plano: null,
    planoAprovado: false,
    provedor: null,
    tentativasPorBuild: 8,
  };
  await writeFile(path.join(dirDestino, 'pascalina.json'), JSON.stringify(config, null, 2) + '\n', 'utf8');
  await writeFile(path.join(dirDestino, '.gitignore'), 'lib/\nbin/\ndist/\nbackup/\n*.res\n*.lps\n*.compiled\n*.pascalina-tmp\n.pascalina/log/\n', 'utf8');

  return { dir: dirDestino, lpi: path.join(dirDestino, `${nome}.lpi`), nome };
}
