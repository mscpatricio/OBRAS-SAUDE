// Catalogo dos componentes da LCL que o designer conhece: os dez da paleta do MVP, o formulario
// e os filhos que eles carregam (TTabSheet, TMenuItem). Componentes fora do catalogo continuam
// no arquivo e aparecem no designer como uma caixa generica.

import type { ValorLfm } from './tipos';

export type TipoEditor = 'texto' | 'inteiro' | 'logico' | 'enum' | 'linhas' | 'referencia';

export interface DescPropriedade {
  nome: string;
  tipo: TipoEditor;
  opcoes?: string[];
  /** Valor padrao da LCL: quando a propriedade vale isto, ela nao e gravada no .lfm. */
  padrao?: string | number | boolean;
}

export interface DescEvento {
  nome: string;
  /** Parametros do metodo, com parenteses. */
  assinatura: string;
}

export interface DescComponente {
  classe: string;
  rotulo: string;
  /** Prefixo do nome padrao: edt -> edtNome1. */
  prefixo: string;
  /** Unit que declara a classe, para a clausula uses. */
  unit: string;
  naPaleta: boolean;
  /** Tem posicao e tamanho no formulario. */
  visual: boolean;
  /** Aceita outros componentes dentro. */
  recipiente: boolean;
  /** Entra na ordem de tabulacao (recebe TabOrder). */
  focavel: boolean;
  largura: number;
  altura: number;
  /** Filho criado pelo botao "novo" do inspetor (pagina, item de menu). */
  filho?: string;
  /** So pode ser filho destas classes. */
  paiObrigatorio?: string[];
  propriedades: DescPropriedade[];
  eventos: DescEvento[];
}

const NOTIFICACAO = '(Sender: TObject)';
const ev = (...nomes: string[]): DescEvento[] => nomes.map((nome) => ({ nome, assinatura: NOTIFICACAO }));
const TECLA: DescEvento = { nome: 'OnKeyPress', assinatura: '(Sender: TObject; var Key: char)' };

const LIMITES: DescPropriedade[] = [
  { nome: 'Left', tipo: 'inteiro' },
  { nome: 'Top', tipo: 'inteiro' },
  { nome: 'Width', tipo: 'inteiro' },
  { nome: 'Height', tipo: 'inteiro' },
];
const CONTROLE: DescPropriedade[] = [
  ...LIMITES,
  { nome: 'Align', tipo: 'enum', opcoes: ['alNone', 'alTop', 'alBottom', 'alLeft', 'alRight', 'alClient'], padrao: 'alNone' },
  { nome: 'Enabled', tipo: 'logico', padrao: true },
  { nome: 'Visible', tipo: 'logico', padrao: true },
  { nome: 'Hint', tipo: 'texto', padrao: '' },
];

const base = { naPaleta: true, visual: true, recipiente: false, focavel: true, unit: 'StdCtrls' };

export const CATALOGO: DescComponente[] = [
  {
    ...base,
    classe: 'TLabel',
    rotulo: 'Rótulo',
    prefixo: 'lbl',
    focavel: false,
    largura: 64,
    altura: 17,
    propriedades: [{ nome: 'Caption', tipo: 'texto', padrao: '' }, ...CONTROLE],
    eventos: ev('OnClick', 'OnDblClick'),
  },
  {
    ...base,
    classe: 'TEdit',
    rotulo: 'Campo de texto',
    prefixo: 'edt',
    largura: 160,
    altura: 28,
    propriedades: [
      { nome: 'Text', tipo: 'texto', padrao: '' },
      { nome: 'TextHint', tipo: 'texto', padrao: '' },
      { nome: 'MaxLength', tipo: 'inteiro', padrao: 0 },
      { nome: 'ReadOnly', tipo: 'logico', padrao: false },
      ...CONTROLE,
    ],
    eventos: [...ev('OnChange', 'OnClick', 'OnEnter', 'OnExit'), TECLA],
  },
  {
    ...base,
    classe: 'TButton',
    rotulo: 'Botão',
    prefixo: 'btn',
    largura: 96,
    altura: 32,
    propriedades: [
      { nome: 'Caption', tipo: 'texto', padrao: '' },
      { nome: 'Default', tipo: 'logico', padrao: false },
      { nome: 'Cancel', tipo: 'logico', padrao: false },
      ...CONTROLE,
    ],
    eventos: ev('OnClick', 'OnEnter', 'OnExit'),
  },
  {
    ...base,
    classe: 'TComboBox',
    rotulo: 'Caixa de seleção',
    prefixo: 'cbx',
    largura: 160,
    altura: 28,
    propriedades: [
      { nome: 'Items.Strings', tipo: 'linhas' },
      { nome: 'Style', tipo: 'enum', opcoes: ['csDropDown', 'csDropDownList', 'csSimple'], padrao: 'csDropDown' },
      { nome: 'Text', tipo: 'texto', padrao: '' },
      { nome: 'ItemIndex', tipo: 'inteiro', padrao: -1 },
      ...CONTROLE,
    ],
    eventos: ev('OnChange', 'OnClick', 'OnEnter', 'OnExit'),
  },
  {
    ...base,
    classe: 'TCheckBox',
    rotulo: 'Caixa de marcação',
    prefixo: 'chk',
    largura: 96,
    altura: 21,
    propriedades: [{ nome: 'Caption', tipo: 'texto', padrao: '' }, { nome: 'Checked', tipo: 'logico', padrao: false }, ...CONTROLE],
    eventos: ev('OnChange', 'OnClick'),
  },
  {
    ...base,
    classe: 'TMemo',
    rotulo: 'Texto longo',
    prefixo: 'mem',
    largura: 240,
    altura: 96,
    propriedades: [
      { nome: 'Lines.Strings', tipo: 'linhas' },
      { nome: 'ReadOnly', tipo: 'logico', padrao: false },
      { nome: 'ScrollBars', tipo: 'enum', opcoes: ['ssNone', 'ssVertical', 'ssHorizontal', 'ssBoth', 'ssAutoVertical', 'ssAutoBoth'], padrao: 'ssNone' },
      { nome: 'WordWrap', tipo: 'logico', padrao: true },
      ...CONTROLE,
    ],
    eventos: [...ev('OnChange', 'OnEnter', 'OnExit'), TECLA],
  },
  {
    ...base,
    classe: 'TDBGrid',
    rotulo: 'Grade de dados',
    prefixo: 'grd',
    unit: 'DBGrids',
    largura: 320,
    altura: 160,
    propriedades: [{ nome: 'DataSource', tipo: 'referencia', padrao: '' }, { nome: 'ReadOnly', tipo: 'logico', padrao: false }, ...CONTROLE],
    eventos: [
      ...ev('OnDblClick', 'OnEnter', 'OnExit'),
      { nome: 'OnCellClick', assinatura: '(Column: TColumn)' },
      { nome: 'OnTitleClick', assinatura: '(Column: TColumn)' },
    ],
  },
  {
    ...base,
    classe: 'TPanel',
    rotulo: 'Painel',
    prefixo: 'pnl',
    unit: 'ExtCtrls',
    recipiente: true,
    largura: 240,
    altura: 120,
    propriedades: [
      { nome: 'Caption', tipo: 'texto', padrao: '' },
      { nome: 'BevelOuter', tipo: 'enum', opcoes: ['bvNone', 'bvLowered', 'bvRaised', 'bvSpace'], padrao: 'bvRaised' },
      ...CONTROLE,
    ],
    eventos: ev('OnClick', 'OnDblClick', 'OnResize'),
  },
  {
    ...base,
    classe: 'TPageControl',
    rotulo: 'Abas',
    prefixo: 'pgc',
    unit: 'ComCtrls',
    largura: 320,
    altura: 200,
    filho: 'TTabSheet',
    propriedades: [...CONTROLE],
    eventos: ev('OnChange'),
  },
  {
    ...base,
    classe: 'TMainMenu',
    rotulo: 'Menu principal',
    prefixo: 'mnu',
    unit: 'Menus',
    visual: false,
    focavel: false,
    largura: 28,
    altura: 28,
    filho: 'TMenuItem',
    propriedades: [
      { nome: 'Left', tipo: 'inteiro' },
      { nome: 'Top', tipo: 'inteiro' },
    ],
    eventos: [],
  },
  // ---- fora da paleta: criados por dentro de outro componente ----
  {
    ...base,
    classe: 'TTabSheet',
    rotulo: 'Página',
    prefixo: 'tab',
    unit: 'ComCtrls',
    naPaleta: false,
    recipiente: true,
    focavel: false,
    largura: 0,
    altura: 0,
    paiObrigatorio: ['TPageControl'],
    propriedades: [{ nome: 'Caption', tipo: 'texto', padrao: '' }],
    eventos: ev('OnShow'),
  },
  {
    ...base,
    classe: 'TMenuItem',
    rotulo: 'Item de menu',
    prefixo: 'mni',
    unit: 'Menus',
    naPaleta: false,
    visual: false,
    focavel: false,
    largura: 0,
    altura: 0,
    filho: 'TMenuItem',
    paiObrigatorio: ['TMainMenu', 'TMenuItem'],
    propriedades: [
      { nome: 'Caption', tipo: 'texto', padrao: '' },
      { nome: 'Checked', tipo: 'logico', padrao: false },
      { nome: 'Enabled', tipo: 'logico', padrao: true },
      { nome: 'Visible', tipo: 'logico', padrao: true },
    ],
    eventos: ev('OnClick'),
  },
];

/** Descricao do formulario (objeto raiz), qualquer que seja a classe TFrmX. */
export const FORMULARIO: DescComponente = {
  ...base,
  classe: 'TForm',
  rotulo: 'Formulário',
  prefixo: 'Frm',
  unit: 'Forms',
  naPaleta: false,
  recipiente: true,
  focavel: false,
  largura: 480,
  altura: 320,
  propriedades: [
    { nome: 'Caption', tipo: 'texto', padrao: '' },
    ...LIMITES,
    {
      nome: 'Position',
      tipo: 'enum',
      opcoes: ['poDesigned', 'poDefault', 'poScreenCenter', 'poMainFormCenter', 'poOwnerFormCenter', 'poDesktopCenter'],
      padrao: 'poDesigned',
    },
    {
      nome: 'BorderStyle',
      tipo: 'enum',
      opcoes: ['bsSizeable', 'bsSingle', 'bsDialog', 'bsNone', 'bsToolWindow', 'bsSizeToolWin'],
      padrao: 'bsSizeable',
    },
  ],
  eventos: [
    ...ev('OnCreate', 'OnShow', 'OnActivate', 'OnResize', 'OnDestroy'),
    { nome: 'OnClose', assinatura: '(Sender: TObject; var CloseAction: TCloseAction)' },
  ],
};

const POR_CLASSE = new Map(CATALOGO.map((c) => [c.classe.toLowerCase(), c]));

export function descricaoDe(classe: string): DescComponente | null {
  return POR_CLASSE.get(classe.toLowerCase()) ?? null;
}

export const PALETA: DescComponente[] = CATALOGO.filter((c) => c.naPaleta);

/** Propriedades com que um componente novo nasce, alem da posicao (como o Lazarus grava). */
export function propriedadesIniciais(desc: DescComponente, nome: string): Array<[string, ValorLfm]> {
  switch (desc.classe) {
    case 'TLabel':
      return [
        ['Caption', { t: 'texto', v: nome }],
        ['ParentColor', { t: 'logico', v: false }],
      ];
    case 'TButton':
    case 'TCheckBox':
      return [['Caption', { t: 'texto', v: nome }]];
    case 'TComboBox':
      return [['ItemHeight', { t: 'inteiro', v: 0 }]];
    case 'TDBGrid':
      return [
        ['Color', { t: 'ident', v: 'clWindow' }],
        ['Columns', { t: 'colecao', itens: [] }],
      ];
    case 'TTabSheet':
    case 'TMenuItem':
      return [['Caption', { t: 'texto', v: nome }]];
    default:
      return [];
  }
}
