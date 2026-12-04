import { readFileSync } from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { encontrarDeclaracoes } from '../src/declaracoes';

// fixture real: a unit do modelo Ola
const UNIT = readFileSync(path.resolve(__dirname, '../../../templates/ola/uFrmPrincipal.pas'), 'utf8');
const linhaDe = (trecho: string): number => UNIT.split('\n').findIndex((l) => l.includes(trecho)) + 1;

const DOMINIO = `unit uClasses;
interface
type
  IRepositorio = interface
    procedure Salvar(ACliente: TCliente);
  end;

  TPessoa = class
  private
    FNome: string;
    FIdade, FPeso: Integer;
  public
    constructor Create(const ANome: string);
    property Nome: string read FNome write FNome;
  end;

  TLista<T> = class(TObject)
  end;
implementation
// TPessoa = comentario nao conta
constructor TPessoa.Create(const ANome: string);
begin
  FNome := ANome; // FNome: atribuicao nao e declaracao
  Writeln('Nome: ', FNome);
end;
end.`;

describe('ir para declaracao', () => {
  it('acha a classe do formulario', () => {
    const [d] = encontrarDeclaracoes(UNIT, 'TFrmPrincipal');
    expect(d).toMatchObject({ tipo: 'tipo', linha: linhaDe('TFrmPrincipal = class(TForm)'), coluna: 3 });
  });

  it('prefere o corpo do metodo ao cabecalho', () => {
    const achados = encontrarDeclaracoes(UNIT, 'MontarSaudacao');
    expect(achados.map((d) => d.tipo)).toEqual(['implementacao', 'rotina']);
    expect(achados[0]!.linha).toBe(linhaDe('function TFrmPrincipal.MontarSaudacao'));
    expect(achados[1]!.linha).toBe(linhaDe('    function MontarSaudacao'));
  });

  it('acha componente do form, variavel global e parametro', () => {
    expect(encontrarDeclaracoes(UNIT, 'edtNome')[0]).toMatchObject({ tipo: 'variavel', linha: linhaDe('edtNome: TEdit') });
    expect(encontrarDeclaracoes(UNIT, 'FrmPrincipal')[0]).toMatchObject({ tipo: 'variavel', linha: linhaDe('  FrmPrincipal: TFrmPrincipal;') });
    expect(encontrarDeclaracoes(UNIT, 'ANome').length).toBeGreaterThan(0);
  });

  it('nao diferencia maiusculas e acha o nome da unit', () => {
    expect(encontrarDeclaracoes(UNIT, 'ufrmprincipal')[0]).toMatchObject({ tipo: 'unit', linha: 1, coluna: 6 });
  });

  it('entende interface, generico, campo em lista, propriedade e construtor', () => {
    expect(encontrarDeclaracoes(DOMINIO, 'IRepositorio')[0]).toMatchObject({ tipo: 'tipo', linha: 4 });
    expect(encontrarDeclaracoes(DOMINIO, 'TLista')[0]).toMatchObject({ tipo: 'tipo', linha: 17 });
    expect(encontrarDeclaracoes(DOMINIO, 'FPeso')[0]).toMatchObject({ tipo: 'variavel', linha: 11, coluna: 13 });
    expect(encontrarDeclaracoes(DOMINIO, 'Nome')[0]).toMatchObject({ tipo: 'propriedade', linha: 14 });
    expect(encontrarDeclaracoes(DOMINIO, 'Create').map((d) => d.linha)).toEqual([21, 13]);
  });

  it('ignora comentarios, strings e atribuicoes', () => {
    expect(encontrarDeclaracoes(DOMINIO, 'TPessoa').map((d) => d.linha)).toEqual([8]);
    expect(encontrarDeclaracoes(DOMINIO, 'FNome').map((d) => d.linha)).toEqual([10]);
  });

  it('devolve vazio para o que nao e identificador ou nao existe', () => {
    expect(encontrarDeclaracoes(UNIT, 'a.b')).toEqual([]);
    expect(encontrarDeclaracoes(UNIT, 'NaoExiste')).toEqual([]);
  });
});
