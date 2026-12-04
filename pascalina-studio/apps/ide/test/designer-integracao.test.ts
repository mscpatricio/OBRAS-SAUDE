import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { readFileSync as lerSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { apenasErros, compilar, criarProjetoDeModelo, executar, localizarToolchain, procurarNoPath } from '@pascalina/build';
import { PALETA, encontrar, gravarDoEditor, descricaoDe, lerLfm, nomesDe } from '@pascalina/lfm';
import { adicionarComponente, editarLfm, ligarEvento, removerComponente, renomearComponente, type ParDeFontes } from '../src/comum/designer';

// Criterio da Fase 2 na pratica: um formulario montado so pelas acoes do designer tem de compilar
// e ser carregado pela LCL — o mesmo leitor de .lfm que o Lazarus usa. Se uma propriedade, classe
// ou campo estivesse errado, o programa cairia ao iniciar em vez de contar os componentes.

const RAIZ = path.resolve(__dirname, '../../..');
const tc = await localizarToolchain({ dirEmbarcado: path.join(RAIZ, 'resources/toolchain') });

describe.skipIf(!tc)('formulario desenhado compila e a LCL o carrega', () => {
  let tmp: string;
  beforeAll(async () => {
    tmp = await mkdtemp(path.join(os.tmpdir(), 'pascalina-designer-'));
  });
  afterAll(async () => {
    await rm(tmp, { recursive: true, force: true });
  });

  it('com os dez componentes da paleta, eventos, renomeacao e remocao', async () => {
    const projeto = await criarProjetoDeModelo({ dirModelo: path.join(RAIZ, 'templates/ola'), dirDestino: path.join(tmp, 'Desenho'), nome: 'Desenho' });
    const arqLfm = path.join(projeto.dir, 'uFrmPrincipal.lfm');
    const arqPas = path.join(projeto.dir, 'uFrmPrincipal.pas');
    let par: ParDeFontes = { lfm: lerSync(arqLfm, 'utf8'), pas: lerSync(arqPas, 'utf8') };
    const criar = (pai: string, classe: string, left: number, top: number): string => {
      const r = adicionarComponente(par, pai, classe, { left, top });
      par = r.par;
      return r.nome;
    };

    par.lfm = editarLfm(par.lfm, (raiz) => {
      for (const p of ['Height', 'ClientHeight']) raiz.propriedades.find((x) => x.nome === p)!.valor = { t: 'inteiro', v: 520 };
      for (const p of ['Width', 'ClientWidth']) raiz.propriedades.find((x) => x.nome === p)!.valor = { t: 'inteiro', v: 720 };
    });

    // um de cada da paleta, direto no formulario
    const nomes: Record<string, string> = {};
    PALETA.forEach((c, i) => {
      nomes[c.classe] = criar('FrmPrincipal', c.classe, 24 + (i % 2) * 340, 180 + Math.floor(i / 2) * 60);
    });
    // componentes dentro de painel e de pagina; segunda pagina; menu com submenu
    const botaoNoPainel = criar(nomes.TPanel!, 'TButton', 8, 8);
    const paginas = lerLfm(par.lfm).raiz;
    const pagina1 = encontrar(paginas, nomes.TPageControl!)!.obj.filhos[0]!.nome;
    criar(pagina1, 'TEdit', 8, 8);
    criar(nomes.TPageControl!, 'TTabSheet', 0, 0);
    const itemArquivo = criar(nomes.TMainMenu!, 'TMenuItem', 0, 0);
    const itemSair = criar(itemArquivo, 'TMenuItem', 0, 0);

    // propriedades pelo mesmo caminho do inspetor
    par.lfm = editarLfm(par.lfm, (raiz) => {
      const p = (classe: string, nome: string) => descricaoDe(classe)!.propriedades.find((d) => d.nome === nome)!;
      gravarDoEditor(encontrar(raiz, nomes.TComboBox!)!.obj, p('TComboBox', 'Items.Strings'), ['Pessoa física', "Pessoa 'jurídica'"]);
      gravarDoEditor(encontrar(raiz, nomes.TComboBox!)!.obj, p('TComboBox', 'Style'), 'csDropDownList');
      gravarDoEditor(encontrar(raiz, nomes.TMemo!)!.obj, p('TMemo', 'Lines.Strings'), ['linha 1', 'linha 2']);
      gravarDoEditor(encontrar(raiz, nomes.TCheckBox!)!.obj, p('TCheckBox', 'Checked'), true);
      gravarDoEditor(encontrar(raiz, nomes.TPanel!)!.obj, p('TPanel', 'Align'), 'alBottom');
      gravarDoEditor(encontrar(raiz, itemSair)!.obj, p('TMenuItem', 'Caption'), 'Sai&r');
    });

    // renomear, remover e ligar eventos
    par = renomearComponente(par, botaoNoPainel, 'btnGravar');
    const descartavel = criar('FrmPrincipal', 'TLabel', 600, 8);
    par = removerComponente(par, descartavel);
    par = ligarEvento(par, 'btnGravar', 'OnClick').par;
    par = ligarEvento(par, itemSair, 'OnClick').par;
    par = ligarEvento(par, nomes.TDBGrid!, 'OnCellClick').par;
    const criacao = ligarEvento(par, 'FrmPrincipal', 'OnCreate');
    par = criacao.par;
    expect(criacao.metodo).toBe('FormCreate');

    // o programa conta os componentes que a LCL criou a partir do .lfm e confere um deles
    const linhas = par.pas.split('\n');
    linhas[criacao.linha - 1] = "  WriteLn('componentes=', ComponentCount, ' gravar=', btnGravar.Parent.Name); Flush(Output);";
    par.pas = linhas.join('\n');

    await writeFile(arqLfm, par.lfm, 'utf8');
    await writeFile(arqPas, par.pas, 'utf8');

    const build = await compilar(tc!, projeto.lpi);
    expect(apenasErros(build.mensagens), build.saida).toEqual([]);
    expect(build.ok).toBe(true);

    const semTela = process.platform === 'linux' && !process.env.DISPLAY;
    const xvfb = semTela ? procurarNoPath('xvfb-run') : null;
    if (semTela && !xvfb) return;
    const execucao = xvfb ? executar(xvfb, { args: ['-a', build.executavel!], limiteMs: 4000 }) : executar(build.executavel!, { limiteMs: 4000 });
    const r = await execucao.resultado;
    expect(r.expirou, `o programa caiu ao carregar o formulário: ${r.stderr}\n${r.stdout}`).toBe(true);
    const esperados = nomesDe(lerLfm(par.lfm).raiz).length - 1; // todos menos o proprio formulario
    expect(r.stdout).toContain(`componentes=${esperados} gravar=${nomes.TPanel}`);
    expect(esperados).toBe(4 + 10 + 1 + 1 + 1 + 1 + 2); // modelo + paleta + pagina inicial + botao + edit + pagina + 2 itens
  });
});
