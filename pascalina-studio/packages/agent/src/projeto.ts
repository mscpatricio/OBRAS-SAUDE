// Acesso do agente aos arquivos do projeto: caminhos confinados a pasta, configuracao e registro de units.

import { existsSync } from 'node:fs';
import { readdir, readFile, realpath, rename, writeFile } from 'node:fs/promises';
import path from 'node:path';
import type { ConfigProjeto } from '@pascalina/build';
import { garantirCriacaoDoFormulario, garantirUsesDoPrograma } from '@pascalina/pascal-parser';
import type { Plano } from './plano';
import { ErroFerramenta } from './tipos';

/** Tipos de arquivo que o agente pode ler; os de escrita sao um subconjunto. */
const LEGIVEIS = new Set(['.pas', '.pp', '.lpr', '.inc', '.lfm', '.lpi', '.json', '.txt', '.md', '.sql']);
const EDITAVEIS = new Set(['.pas', '.pp', '.lpr', '.inc', '.lfm', '.txt', '.md', '.sql']);
const PASTAS_IGNORADAS = new Set(['lib', 'bin', 'dist', 'backup', 'node_modules']);

export const ehIdentificador = (nome: string): boolean => /^[A-Za-z_][A-Za-z0-9_]*$/.test(nome);

/**
 * Resolve um caminho vindo do modelo dentro da pasta do projeto. O caminho e saida do modelo,
 * portanto nao confiavel: absoluto, "..", pasta oculta ou tipo desconhecido sao recusados.
 */
export async function resolver(dir: string, relativo: string, modo: 'ler' | 'gravar'): Promise<string> {
  if (typeof relativo !== 'string' || relativo.trim() === '') throw new ErroFerramenta('Informe o nome do arquivo.');
  const absoluto = path.resolve(dir, relativo);
  const rel = path.relative(dir, absoluto);
  if (rel === '' || rel.startsWith('..') || path.isAbsolute(rel)) {
    throw new ErroFerramenta(`"${relativo}" fica fora da pasta do projeto.`);
  }
  const partes = rel.split(path.sep);
  if (partes.some((p) => p.startsWith('.')) || PASTAS_IGNORADAS.has(partes[0]!)) {
    throw new ErroFerramenta(`"${relativo}" fica em uma pasta que o agente não acessa.`);
  }
  const ext = path.extname(absoluto).toLowerCase();
  if (!(modo === 'ler' ? LEGIVEIS : EDITAVEIS).has(ext)) {
    throw new ErroFerramenta(`O agente não ${modo === 'ler' ? 'lê' : 'grava'} arquivos "${ext || 'sem extensão'}".`);
  }
  // um atalho (symlink) dentro do projeto nao pode levar para fora dele
  const pasta = path.dirname(absoluto);
  if (existsSync(pasta)) {
    const real = path.relative(await realpath(dir), await realpath(pasta));
    if (real.startsWith('..') || path.isAbsolute(real)) throw new ErroFerramenta(`"${relativo}" fica fora da pasta do projeto.`);
  }
  return absoluto;
}

/** Grava ao lado e troca, para nunca deixar um fonte pela metade. */
export async function gravar(caminho: string, conteudo: string): Promise<void> {
  const temporario = `${caminho}.pascalina-tmp`;
  await writeFile(temporario, conteudo, 'utf8');
  await rename(temporario, caminho);
}

/** Arquivos do projeto que o agente enxerga, relativos a pasta dele. */
export async function listarArquivos(dir: string, prefixo = '', nivel = 0): Promise<string[]> {
  const arquivos: string[] = [];
  for (const item of await readdir(path.join(dir, prefixo), { withFileTypes: true })) {
    if (item.name.startsWith('.')) continue;
    const rel = prefixo ? `${prefixo}/${item.name}` : item.name;
    if (item.isDirectory()) {
      if (nivel < 3 && !PASTAS_IGNORADAS.has(item.name)) arquivos.push(...(await listarArquivos(dir, rel, nivel + 1)));
    } else if (LEGIVEIS.has(path.extname(item.name).toLowerCase())) {
      arquivos.push(rel);
    }
  }
  return arquivos.sort((a, b) => a.localeCompare(b, 'pt-BR'));
}

// ---------- pascalina.json ----------

/** Configuracao do projeto com o que o agente acrescenta: o plano e a aprovacao dele. */
export interface ConfigAgente extends Omit<ConfigProjeto, 'plano'> {
  /** Plano proposto pelo Arquiteto; null enquanto nao houver. */
  plano: Plano | null;
}

const arquivoConfig = (dir: string): string => path.join(dir, 'pascalina.json');

export async function lerConfig(dir: string): Promise<ConfigAgente> {
  let bruto: Partial<ConfigAgente> = {};
  try {
    bruto = JSON.parse(await readFile(arquivoConfig(dir), 'utf8')) as Partial<ConfigAgente>;
  } catch {
    // projeto aberto de fora da IDE: comeca com a configuracao padrao
  }
  return {
    nome: bruto.nome ?? path.basename(dir),
    modelo: bruto.modelo ?? '',
    criadoEm: bruto.criadoEm ?? new Date().toISOString(),
    descricao: bruto.descricao ?? '',
    provedor: bruto.provedor ?? null,
    tentativasPorBuild: Number.isInteger(bruto.tentativasPorBuild) && bruto.tentativasPorBuild! > 0 ? bruto.tentativasPorBuild! : 8,
    plano: bruto.plano ?? null,
    planoAprovado: bruto.planoAprovado === true,
  };
}

export async function gravarConfig(dir: string, config: ConfigAgente): Promise<void> {
  await gravar(arquivoConfig(dir), JSON.stringify(config, null, 2) + '\n');
}

// ---------- programa e .lpi ----------

export interface FormularioNovo {
  classe: string;
  variavel: string;
  criarAoIniciar: boolean;
}

/**
 * Inclui a unit nova no programa (.lpr) e na lista de units do .lpi; para formulario,
 * tambem a criacao automatica. Sem isso a unit existiria no disco mas ficaria fora do build.
 */
export async function registrarUnit(dir: string, lpi: string, unit: string, form?: FormularioNovo): Promise<string[]> {
  const alterados: string[] = [];
  const lpr = lpi.replace(/\.lpi$/i, '.lpr');
  if (existsSync(lpr)) {
    const antes = await readFile(lpr, 'utf8');
    let depois = garantirUsesDoPrograma(antes, unit);
    if (form?.criarAoIniciar) depois = garantirCriacaoDoFormulario(depois, form.classe, form.variavel);
    if (depois !== antes) {
      await gravar(lpr, depois);
      alterados.push(path.basename(lpr));
    }
  }
  const xml = await readFile(lpi, 'utf8');
  const arquivo = `${unit}.pas`;
  if (!new RegExp(`<Filename Value="${arquivo.replace(/\./g, '\\.')}"`, 'i').test(xml) && xml.includes('</Units>')) {
    const recuo = /^([ \t]*)<\/Units>/m.exec(xml)?.[1] ?? '    ';
    const linhas = [
      `${recuo}  <Unit>`,
      `${recuo}    <Filename Value="${arquivo}"/>`,
      `${recuo}    <IsPartOfProject Value="True"/>`,
      ...(form
        ? [
            `${recuo}    <ComponentName Value="${form.variavel}"/>`,
            `${recuo}    <HasResources Value="True"/>`,
            `${recuo}    <ResourceBaseClass Value="Form"/>`,
          ]
        : []),
      `${recuo}  </Unit>`,
    ];
    const fim = xml.includes('\r\n') ? '\r\n' : '\n';
    await gravar(lpi, xml.replace(/^[ \t]*<\/Units>/m, (m) => linhas.join(fim) + fim + m));
    alterados.push(path.basename(lpi));
  }
  return alterados;
}
