import { mkdtemp, readFile, readdir, rm, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { criarProjetoDeModelo, listarModelos, validarNomeProjeto } from '../src/modelo';

const DIR_MODELOS = path.resolve(__dirname, '../../../templates');
let tmp: string;

beforeEach(async () => {
  tmp = await mkdtemp(path.join(os.tmpdir(), 'pascalina-modelo-'));
});
afterEach(async () => {
  await rm(tmp, { recursive: true, force: true });
});

describe('nome do projeto', () => {
  it('aceita identificador Pascal', () => {
    expect(validarNomeProjeto('CadastroClientes')).toBeNull();
    expect(validarNomeProjeto('Loja_2')).toBeNull();
  });
  it('recusa acento, espaco, numero no inicio e palavra reservada', () => {
    for (const ruim of ['', 'Olá', 'Meu Projeto', '2Vias', 'begin', '../x']) {
      expect(validarNomeProjeto(ruim), ruim).not.toBeNull();
    }
  });
});

describe('projeto a partir de modelo', () => {
  it('lista o modelo Ola', async () => {
    const modelos = await listarModelos(DIR_MODELOS);
    expect(modelos.map((m) => m.id)).toContain('ola');
  });

  it('copia os arquivos e troca o nome do programa', async () => {
    const destino = path.join(tmp, 'Saudacao');
    const projeto = await criarProjetoDeModelo({ dirModelo: path.join(DIR_MODELOS, 'ola'), dirDestino: destino, nome: 'Saudacao' });

    const arquivos = (await readdir(destino)).sort();
    expect(arquivos).toEqual(['.gitignore', 'Saudacao.lpi', 'Saudacao.lpr', 'pascalina.json', 'uFrmPrincipal.lfm', 'uFrmPrincipal.pas']);
    expect(projeto.lpi).toBe(path.join(destino, 'Saudacao.lpi'));

    const lpr = await readFile(path.join(destino, 'Saudacao.lpr'), 'utf8');
    expect(lpr).toContain('program Saudacao;');
    const lpi = await readFile(projeto.lpi, 'utf8');
    expect(lpi).toContain('<Filename Value="Saudacao.lpr"/>');
    expect(lpi).toContain('<Filename Value="bin/Saudacao"/>');
    expect(lpi).not.toMatch(/\bOla\b/);

    // o form e copiado sem alteracao
    const lfm = await readFile(path.join(destino, 'uFrmPrincipal.lfm'), 'utf8');
    expect(lfm).toContain("Caption = 'Olá — PASCALINA Studio'");

    const config = JSON.parse(await readFile(path.join(destino, 'pascalina.json'), 'utf8'));
    expect(config).toMatchObject({ nome: 'Saudacao', modelo: 'ola', tentativasPorBuild: 8 });
  });

  it('nao escreve em pasta que ja tem arquivos', async () => {
    await writeFile(path.join(tmp, 'importante.txt'), 'nao apagar');
    await expect(
      criarProjetoDeModelo({ dirModelo: path.join(DIR_MODELOS, 'ola'), dirDestino: tmp, nome: 'Saudacao' }),
    ).rejects.toThrow(/não está vazia/);
  });

  it('recusa nome igual ao de uma unit do modelo', async () => {
    await expect(
      criarProjetoDeModelo({ dirModelo: path.join(DIR_MODELOS, 'ola'), dirDestino: path.join(tmp, 'x'), nome: 'uFrmPrincipal' }),
    ).rejects.toThrow(/já tem uma unit/);
  });
});
