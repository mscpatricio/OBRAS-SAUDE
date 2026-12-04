import { existsSync } from 'node:fs';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { apenasErros, compilar, criarProjetoDeModelo, executar, localizarToolchain, procurarNoPath, type Toolchain } from '../src';

// Teste de integracao da Fase 0: gera o projeto-modelo, compila de verdade e abre o executavel.
// Sem toolchain na maquina o teste e pulado; na CI, PASCALINA_EXIGE_TOOLCHAIN=1 transforma a falta em falha.

const RAIZ = path.resolve(__dirname, '../../..');
const tc: Toolchain | null = await localizarToolchain({ dirEmbarcado: path.join(RAIZ, 'resources/toolchain') });
const exige = process.env.PASCALINA_EXIGE_TOOLCHAIN === '1';

describe('toolchain', () => {
  it.runIf(exige)('esta instalada (exigida na CI)', () => {
    expect(tc, 'lazbuild não encontrado').not.toBeNull();
  });
});

describe.skipIf(!tc)('ciclo criar, compilar e executar', () => {
  let tmp: string;
  let lpi: string;

  beforeAll(async () => {
    tmp = await mkdtemp(path.join(os.tmpdir(), 'pascalina-int-'));
    const projeto = await criarProjetoDeModelo({
      dirModelo: path.join(RAIZ, 'templates/ola'),
      dirDestino: path.join(tmp, 'Saudacao'),
      nome: 'Saudacao',
    });
    lpi = projeto.lpi;
  });
  afterAll(async () => {
    await rm(tmp, { recursive: true, force: true });
  });

  it('compila o modelo Ola e o executavel abre', async () => {
    const linhas: string[] = [];
    const build = await compilar(tc!, lpi, { aoReceberLinha: (l) => linhas.push(l) });
    expect(apenasErros(build.mensagens), build.saida).toEqual([]);
    expect(build.ok, build.saida).toBe(true);
    expect(build.executavel && existsSync(build.executavel)).toBe(true);
    expect(linhas.length).toBeGreaterThan(0);

    // "abre": a janela continua viva ate o limite de tempo, em vez de cair na inicializacao
    const semTela = process.platform === 'linux' && !process.env.DISPLAY;
    const xvfb = semTela ? procurarNoPath('xvfb-run') : null;
    if (semTela && !xvfb) return; // sem servidor grafico nao ha como abrir uma janela
    const execucao = xvfb
      ? executar(xvfb, { args: ['-a', build.executavel!], limiteMs: 4000 })
      : executar(build.executavel!, { limiteMs: 4000 });
    const r = await execucao.resultado;
    expect(r.expirou, `o programa caiu sozinho: ${r.stderr}`).toBe(true);
  });

  it('devolve o erro com arquivo, linha e coluna', async () => {
    const unit = path.join(path.dirname(lpi), 'uFrmPrincipal.pas');
    const original = await readFile(unit, 'utf8');
    await writeFile(unit, original.replace('lblSaudacao.Caption :=', 'lblSaudaca.Caption :='), 'utf8');
    try {
      const build = await compilar(tc!, lpi);
      expect(build.ok).toBe(false);
      expect(build.executavel).toBeNull();
      const erro = apenasErros(build.mensagens)[0];
      expect(erro).toMatchObject({ arquivo: 'uFrmPrincipal.pas', nivel: 'erro' });
      expect(erro?.mensagem).toContain('lblSaudaca');
      const linhaEsperada = original.split('\n').findIndex((l) => l.includes('lblSaudacao.Caption :=')) + 1;
      expect(erro?.linha).toBe(linhaEsperada);
    } finally {
      await writeFile(unit, original, 'utf8');
    }
  });
});
