import { describe, expect, it } from 'vitest';
import { extrairClasses, garantirCriacaoDoFormulario, garantirUsesDoPrograma } from '../src';

const FONTE = `unit uModelo;
{$mode delphi}{$H+}
interface
uses Classes, SysUtils;
type
  TPessoa = class;  // anuncio
  EValidacao = class(Exception);
  IRepositorio = interface
    ['{11111111-2222-3333-4444-555555555555}']
    procedure Salvar(APessoa: TPessoa);
    function Contar: Integer;
  end;
  TPessoa = class(TInterfacedObject, IRepositorio)
  private
    FNome, FEmail: string;
    FIdade: Integer;
  protected
    procedure Avisar; virtual;
  public
    constructor Create(const ANome: string);
    function Validar: string;
    property Nome: string read FNome write FNome;
    property Itens[AIndice: Integer]: string read PegarItem; default;
  end;
  TMetaPessoa = class of TPessoa;
implementation
end.`;

describe('extrairClasses', () => {
  const classes = extrairClasses(FONTE);
  it('acha classes e interfaces, sem anuncios nem "class of"', () => {
    expect(classes.map((c) => `${c.especie}:${c.nome}`)).toEqual(['classe:EValidacao', 'interface:IRepositorio', 'classe:TPessoa']);
  });
  it('le ancestral e interfaces', () => {
    const pessoa = classes.find((c) => c.nome === 'TPessoa')!;
    expect(pessoa.pai).toBe('TInterfacedObject');
    expect(pessoa.interfaces).toEqual(['IRepositorio']);
    expect(classes[0]!.pai).toBe('Exception');
  });
  it('le membros com tipo e visibilidade', () => {
    const pessoa = classes.find((c) => c.nome === 'TPessoa')!;
    const resumo = pessoa.membros.map((m) => `${m.visibilidade} ${m.especie} ${m.nome}${m.tipo ? ': ' + m.tipo : ''}`);
    expect(resumo).toEqual([
      'private campo FNome: string',
      'private campo FEmail: string',
      'private campo FIdade: Integer',
      'protected metodo Avisar',
      'public metodo Create',
      'public metodo Validar: string',
      'public propriedade Nome: string',
      'public propriedade Itens: string',
    ]);
    const repo = classes.find((c) => c.nome === 'IRepositorio')!;
    expect(repo.membros.map((m) => m.nome)).toEqual(['Salvar', 'Contar']);
  });
});

const PROGRAMA = `program Ola;
uses
  {$IFDEF UNIX}
  cthreads,
  {$ENDIF}
  Interfaces, // widgetset da LCL
  Forms,
  uFrmPrincipal;
begin
  Application.Initialize;
  Application.CreateForm(TFrmPrincipal, FrmPrincipal);
  Application.Run;
end.`;

describe('programa (.lpr)', () => {
  it('acrescenta a unit ao uses uma vez so', () => {
    const novo = garantirUsesDoPrograma(PROGRAMA, 'uCliente');
    expect(novo).toContain('  uFrmPrincipal, uCliente;');
    expect(garantirUsesDoPrograma(novo, 'ucliente')).toBe(novo);
    expect(garantirUsesDoPrograma(PROGRAMA, 'Forms')).toBe(PROGRAMA);
  });
  it('cria o formulario antes do Application.Run, depois dos existentes', () => {
    const novo = garantirCriacaoDoFormulario(PROGRAMA, 'TFrmSobre', 'FrmSobre');
    expect(novo).toContain('  Application.CreateForm(TFrmPrincipal, FrmPrincipal);\n  Application.CreateForm(TFrmSobre, FrmSobre);\n  Application.Run;');
    expect(garantirCriacaoDoFormulario(novo, 'TFrmSobre', 'FrmSobre')).toBe(novo);
  });
});
