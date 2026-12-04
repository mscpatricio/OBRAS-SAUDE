import { readFileSync } from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import {
  FORMULARIO,
  PALETA,
  adicionar,
  definir,
  descricaoDe,
  encontrar,
  gerarLfm,
  gravarDoEditor,
  leiauteDosFilhos,
  lerLfm,
  lerNoEditor,
  manipuladoresDe,
  paginaAtiva,
  remover,
  renomear,
  validarNomeComponente,
  valorDe,
} from '../src';

const OLA = readFileSync(path.resolve(__dirname, '../../../templates/ola/uFrmPrincipal.lfm'), 'utf8');
const CADASTRO = readFileSync(path.resolve(__dirname, 'fixtures/cadastro.lfm'), 'utf8');
const prop = (classe: string, nome: string) => descricaoDe(classe)!.propriedades.find((p) => p.nome === nome)!;

describe('leitura', () => {
  it('entende texto com aspas, conjunto, lista, colecao e codigos de caractere', () => {
    const { raiz } = lerLfm(CADASTRO);
    expect(valorDe(raiz, 'Caption')).toEqual({ t: 'texto', v: 'Cadastro de clientes — "aspas" e \'apóstrofo\'' });
    expect(valorDe(encontrar(raiz, 'pnlTopo')!.obj, 'Font.Style')).toEqual({ t: 'conjunto', itens: ['fsBold', 'fsItalic'] });
    const memo = encontrar(raiz, 'memObs')!.obj;
    expect(lerNoEditor(memo, prop('TMemo', 'Lines.Strings'))).toHaveLength(3);
    expect((lerNoEditor(memo, prop('TMemo', 'Lines.Strings')) as string[])[2]).toBe('Tabulação:\tfim');
    const colunas = valorDe(encontrar(raiz, 'grdClientes')!.obj, 'Columns');
    expect(colunas?.t === 'colecao' && colunas.itens.map((i) => i.propriedades[2]!.valor)).toEqual([
      { t: 'texto', v: 'id' },
      { t: 'texto', v: 'nome' },
    ]);
  });

  it('le bytes UTF-8 escritos como codigos', () => {
    const { raiz } = lerLfm("object F: TF\n  Caption = 'Ol'#195#161' mundo'#13#10'fim'\nend\n");
    expect(valorDe(raiz, 'Caption')).toEqual({ t: 'texto', v: 'Olá mundo\r\nfim' });
  });

  it('aponta linha e coluna do erro', () => {
    expect(() => lerLfm('object F: TF\n  Caption = \nend\n')).toThrow(/Esperava um valor \(linha 3, coluna 1\)/);
    expect(() => lerLfm('object F: TF\n  Left = 1\n')).toThrow(/Esperava/);
  });
});

describe('edicao preserva o que nao foi tocado', () => {
  it('mover um componente muda so as linhas dele', () => {
    const doc = lerLfm(CADASTRO);
    const botao = encontrar(doc.raiz, 'btnSalvar')!.obj;
    definir(botao, 'Left', { t: 'inteiro', v: 500 });
    definir(botao, 'Top', { t: 'inteiro', v: 88 });
    const antes = CADASTRO.split('\n');
    const depois = gerarLfm(doc).split('\n');
    const mudadas = depois.filter((l, i) => l !== antes[i]);
    expect(mudadas).toEqual(['        Left = 500', '        Top = 88']);
  });

  it('propriedade nova entra na ordem do Lazarus e valor padrao sai do arquivo', () => {
    const doc = lerLfm(OLA);
    const botao = encontrar(doc.raiz, 'btnSaudar')!.obj;
    gravarDoEditor(botao, prop('TButton', 'Enabled'), false);
    gravarDoEditor(botao, prop('TButton', 'Default'), false);
    expect(botao.propriedades.map((p) => p.nome)).toEqual(['Left', 'Height', 'Top', 'Width', 'Caption', 'Enabled', 'OnClick', 'TabOrder']);
    gravarDoEditor(botao, prop('TButton', 'Enabled'), true);
    expect(valorDe(botao, 'Enabled')).toBeUndefined();
    definir(doc.raiz, 'Menu', { t: 'ident', v: 'mnu1' });
    expect(doc.raiz.propriedades.at(-1)!.nome).toBe('LCLVersion');
  });

  it('gera texto longo, lista e caracteres de controle que o parser le de volta', () => {
    const doc = lerLfm(OLA);
    const longo = 'ç'.repeat(150) + "'\n";
    definir(doc.raiz, 'Hint', { t: 'texto', v: longo });
    const memo = adicionar(doc.raiz, 'FrmPrincipal', 'TMemo', { left: 8, top: 8 }).obj;
    gravarDoEditor(memo, prop('TMemo', 'Lines.Strings'), ['um', '', "três 'x'"]);
    const relido = lerLfm(gerarLfm(doc)).raiz;
    expect(valorDe(relido, 'Hint')).toEqual({ t: 'texto', v: longo });
    expect(lerNoEditor(encontrar(relido, memo.nome)!.obj, prop('TMemo', 'Lines.Strings'))).toEqual(['um', '', "três 'x'"]);
  });
});

describe('estrutura', () => {
  it('a paleta tem os dez componentes do MVP', () => {
    expect(PALETA.map((c) => c.classe)).toEqual([
      'TLabel', 'TEdit', 'TButton', 'TComboBox', 'TCheckBox', 'TMemo', 'TDBGrid', 'TPanel', 'TPageControl', 'TMainMenu',
    ]);
    expect(FORMULARIO.eventos.map((e) => e.nome)).toContain('OnCreate');
  });

  it('cria componente com nome livre, limites e ordem de tabulacao', () => {
    const doc = lerLfm(OLA);
    const { obj } = adicionar(doc.raiz, 'FrmPrincipal', 'TEdit', { left: 24.4, top: -3 });
    expect(obj.nome).toBe('edt1');
    expect(gerarLfm({ ...doc, raiz: obj })).toBe('object edt1: TEdit\n  Left = 24\n  Height = 28\n  Top = 0\n  Width = 160\n  TabOrder = 2\nend\n');
    expect(adicionar(doc.raiz, 'FrmPrincipal', 'TEdit', { left: 0, top: 0 }).obj.nome).toBe('edt2');
  });

  it('respeita quem pode conter quem', () => {
    const doc = lerLfm(CADASTRO);
    expect(() => adicionar(doc.raiz, 'edtNome', 'TButton', { left: 0, top: 0 })).toThrow(/não aceita/);
    expect(() => adicionar(doc.raiz, 'pnlTopo', 'TMainMenu', { left: 0, top: 0 })).toThrow(/direto no formulário/);
    expect(() => adicionar(doc.raiz, 'pnlTopo', 'TTabSheet', { left: 0, top: 0 })).toThrow(/só pode ficar dentro/);
    expect(adicionar(doc.raiz, 'tabLista', 'TButton', { left: 0, top: 0 }).obj.classe).toBe('TButton');
    expect(adicionar(doc.raiz, 'mniArquivo', 'TMenuItem', { left: 0, top: 0 }).obj.propriedades).toEqual([
      { nome: 'Caption', valor: { t: 'texto', v: 'mni1' } },
    ]);
  });

  it('menu novo vira o menu do formulario; pagina nova vira a ativa se for a primeira', () => {
    const doc = lerLfm(OLA);
    const menu = adicionar(doc.raiz, 'FrmPrincipal', 'TMainMenu', { left: 300, top: 8 }).obj;
    expect(valorDe(doc.raiz, 'Menu')).toEqual({ t: 'ident', v: menu.nome });
    expect(menu.propriedades.map((p) => p.nome)).toEqual(['Left', 'Top']);
    const abas = adicionar(doc.raiz, 'FrmPrincipal', 'TPageControl', { left: 0, top: 0 }).obj;
    const p1 = adicionar(doc.raiz, abas.nome, 'TTabSheet', { left: 0, top: 0 }).obj;
    adicionar(doc.raiz, abas.nome, 'TTabSheet', { left: 0, top: 0 });
    expect(paginaAtiva(abas)).toBe(p1);
    expect(valorDe(abas, 'TabIndex')).toEqual({ t: 'inteiro', v: 0 });
  });

  it('remover leva os filhos e as referencias', () => {
    const doc = lerLfm(CADASTRO);
    expect(remover(doc.raiz, 'tabDados')).toEqual(['tabDados', 'lblNome', 'edtNome', 'cbxTipo', 'chkAtivo', 'memObs', 'btnSalvar']);
    expect(valorDe(encontrar(doc.raiz, 'pgcDados')!.obj, 'ActivePage')).toEqual({ t: 'ident', v: 'tabLista' });
    expect(remover(doc.raiz, 'mnuPrincipal')).toContain('mniSair');
    expect(valorDe(doc.raiz, 'Menu')).toBeUndefined();
    expect(remover(doc.raiz, 'FrmCadastro')).toEqual([]);
    expect(() => lerLfm(gerarLfm(doc))).not.toThrow();
  });

  it('renomear atualiza referencias e recusa nome repetido ou invalido', () => {
    const doc = lerLfm(CADASTRO);
    renomear(doc.raiz, 'tabDados', 'tabCliente');
    expect(valorDe(encontrar(doc.raiz, 'pgcDados')!.obj, 'ActivePage')).toEqual({ t: 'ident', v: 'tabCliente' });
    expect(() => renomear(doc.raiz, 'edtNome', 'BTNSALVAR')).toThrow(/Já existe/);
    expect(validarNomeComponente(doc.raiz, 'edt nome')).toMatch(/letras/);
    expect(validarNomeComponente(doc.raiz, 'EdtNome', 'edtNome')).toBeNull();
  });

  it('lista os metodos ligados a eventos', () => {
    expect(manipuladoresDe(lerLfm(CADASTRO).raiz).sort()).toEqual(['FormCreate', 'btnSalvarClick', 'edtNomeChange', 'mniSairClick']);
  });
});

describe('leiaute', () => {
  it('aplica Align e mostra so a pagina ativa', () => {
    const { raiz } = lerLfm(CADASTRO);
    const mapa = leiauteDosFilhos(raiz, 640, 420);
    expect(mapa.get(encontrar(raiz, 'pnlTopo')!.obj)).toEqual({ x: 0, y: 0, l: 640, a: 56 });
    expect(mapa.get(encontrar(raiz, 'pgcDados')!.obj)).toEqual({ x: 8, y: 64, l: 624, a: 348 });
    expect(mapa.has(encontrar(raiz, 'mnuPrincipal')!.obj)).toBe(false);
    const abas = encontrar(raiz, 'pgcDados')!.obj;
    const paginas = leiauteDosFilhos(abas, 624, 348);
    expect([...paginas.keys()].map((o) => o.nome)).toEqual(['tabDados']);
    const lista = encontrar(raiz, 'tabLista')!.obj;
    expect(leiauteDosFilhos(lista, 616, 320).get(lista.filhos[0]!)).toEqual({ x: 0, y: 0, l: 616, a: 320 });
  });
});
