import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { gerarLfm, lerLfm, type ObjetoLfm, type PropriedadeLfm } from '../src';

const MODELO_OLA = path.resolve(__dirname, '../../../templates/ola/uFrmPrincipal.lfm');
const FIXTURES = path.resolve(__dirname, 'fixtures');

function semBruto(obj: ObjetoLfm): ObjetoLfm {
  const limpar = (props: PropriedadeLfm[]): PropriedadeLfm[] =>
    props.map((p) => ({
      nome: p.nome,
      valor:
        p.valor.t === 'colecao'
          ? { t: 'colecao', itens: p.valor.itens.map((i) => ({ propriedades: limpar(i.propriedades) })) }
          : p.valor,
    }));
  return { ...obj, propriedades: limpar(obj.propriedades), filhos: obj.filhos.map(semBruto) };
}

function arquivosLfm(dir: string): string[] {
  const achados: string[] = [];
  for (const nome of readdirSync(dir)) {
    const caminho = path.join(dir, nome);
    if (statSync(caminho).isDirectory()) achados.push(...arquivosLfm(caminho));
    else if (nome.toLowerCase().endsWith('.lfm')) achados.push(caminho);
  }
  return achados;
}

describe('ida e volta do .lfm', () => {
  it('regrava o modelo Ola identico ao original', () => {
    const texto = readFileSync(MODELO_OLA, 'utf8');
    expect(gerarLfm(lerLfm(texto))).toBe(texto);
  });

  it.each(readdirSync(FIXTURES).filter((f) => f.endsWith('.lfm')))('regrava %s identico e a forma canonica le igual', (nome) => {
    const texto = readFileSync(path.join(FIXTURES, nome), 'utf8');
    const doc = lerLfm(texto);
    expect(gerarLfm(doc)).toBe(texto);
    const canonico = gerarLfm({ ...doc, raiz: semBruto(doc.raiz) });
    expect(semBruto(lerLfm(canonico).raiz)).toEqual(semBruto(doc.raiz));
  });

  // Prova de carga: todos os formularios da propria IDE Lazarus instalada na maquina (centenas de arquivos reais).
  const dirLazarus = ['/usr/lib/lazarus/default', 'C:\\lazarus', '/Applications/Lazarus'].find((d) => existsSync(d));
  it.skipIf(!dirLazarus)('regrava identicos os formularios do Lazarus instalado', () => {
    const arquivos = arquivosLfm(dirLazarus!);
    expect(arquivos.length).toBeGreaterThan(50);
    const diferentes: string[] = [];
    for (const arquivo of arquivos) {
      const texto = readFileSync(arquivo, 'utf8');
      try {
        const doc = lerLfm(texto);
        // o original pode ter espacos no fim das linhas ou linhas em branco no fim; o resto tem de bater
        const normal = (t: string): string => t.replace(/[ \t]+(\r?\n)/g, '$1').trimEnd();
        if (normal(gerarLfm(doc)) !== normal(texto.replace(/^\uFEFF/, ''))) diferentes.push(arquivo);
        const canonico = gerarLfm({ ...doc, raiz: semBruto(doc.raiz) });
        expect(semBruto(lerLfm(canonico).raiz), arquivo).toEqual(semBruto(doc.raiz));
      } catch (e) {
        diferentes.push(`${arquivo}: ${(e as Error).message}`);
      }
    }
    expect(diferentes).toEqual([]);
  });
});
