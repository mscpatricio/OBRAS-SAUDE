import { readFileSync } from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { adicionarCampo, adicionarManipulador, garantirUses, removerCampo, renomearIdentificador } from '../src/formulario';

// fixture real: a unit do modelo Ola
const UNIT = readFileSync(path.resolve(__dirname, '../../../templates/ola/uFrmPrincipal.pas'), 'utf8');
const linhas = (t: string): string[] => t.split('\n');

describe('campos do formulario', () => {
  it('declara o componente depois do ultimo campo e antes dos metodos', () => {
    const novo = linhas(adicionarCampo(UNIT, 'TFrmPrincipal', 'chkAtivo', 'TCheckBox'));
    const i = novo.indexOf('    chkAtivo: TCheckBox;');
    expect(novo[i - 1]).toBe('    lblSaudacao: TLabel;');
    expect(novo[i + 1]).toBe('    procedure btnSaudarClick(Sender: TObject);');
    expect(novo.length).toBe(linhas(UNIT).length + 1);
  });

  it('nao duplica campo ja declarado', () => {
    expect(adicionarCampo(UNIT, 'TFrmPrincipal', 'EDTNOME', 'TEdit')).toBe(UNIT);
  });

  it('funciona em classe sem membros', () => {
    const vazia = 'unit u;\ninterface\ntype\n  TFrmVazio = class(TForm)\n  end;\nimplementation\nend.\n';
    expect(linhas(adicionarCampo(vazia, 'TFrmVazio', 'btn1', 'TButton'))[4]).toBe('    btn1: TButton;');
  });

  it('remove o campo e, em lista, so o nome pedido', () => {
    expect(removerCampo(UNIT, 'TFrmPrincipal', 'edtNome')).not.toContain('edtNome: TEdit;');
    const lista = UNIT.replace('    edtNome: TEdit;', '    edtNome, edtFone: TEdit;');
    expect(removerCampo(lista, 'TFrmPrincipal', 'edtNome')).toContain('    edtFone: TEdit;');
  });

  it('avisa quando a classe nao existe', () => {
    expect(() => adicionarCampo(UNIT, 'TFrmOutro', 'x', 'TEdit')).toThrow(/não foi encontrada/);
  });
});

describe('renomear componente no codigo', () => {
  it('troca declaracao e usos, mas nao textos, comentarios nem membros de outros objetos', () => {
    const fonte = UNIT.replace(
      '  lblSaudacao.Caption := MontarSaudacao(edtNome.Text);',
      "  lblSaudacao.Caption := MontarSaudacao(edtNome.Text); // edtNome\n  ShowMessage('edtNome' + Outro.edtNome + Self.edtNome.Text);",
    );
    const novo = renomearIdentificador(fonte, 'edtNome', 'edtCliente');
    expect(novo).toContain('    edtCliente: TEdit;');
    expect(novo).toContain('MontarSaudacao(edtCliente.Text); // edtNome');
    expect(novo).toContain("ShowMessage('edtNome' + Outro.edtNome + Self.edtCliente.Text);");
  });
});

describe('metodo de evento', () => {
  it('cria a declaracao na classe e o corpo antes do end. final', () => {
    const r = adicionarManipulador(UNIT, 'TFrmPrincipal', 'edtNomeChange', '(Sender: TObject)');
    const novo = linhas(r.fonte);
    expect(r.criado).toBe(true);
    const decl = novo.indexOf('    procedure edtNomeChange(Sender: TObject);');
    expect(novo[decl - 1]).toBe('    procedure btnSaudarClick(Sender: TObject);');
    expect(novo[decl + 1]).toBe('  private');
    const corpo = novo.indexOf('procedure TFrmPrincipal.edtNomeChange(Sender: TObject);');
    expect(novo.slice(corpo, corpo + 6)).toEqual([
      'procedure TFrmPrincipal.edtNomeChange(Sender: TObject);',
      'begin',
      '  ',
      'end;',
      '',
      'end.',
    ]);
    // cursor na linha vazia entre begin e end
    expect(novo[r.linha - 1]).toBe('  ');
    expect(r.coluna).toBe(3);
    expect(r.linha).toBe(corpo + 3);
  });

  it('nao recria metodo existente e aponta o corpo', () => {
    const r = adicionarManipulador(UNIT, 'TFrmPrincipal', 'btnSaudarClick', '(Sender: TObject)');
    expect(r.criado).toBe(false);
    expect(r.fonte).toBe(UNIT);
    expect(linhas(UNIT)[r.linha - 1]).toContain('lblSaudacao.Caption');
  });

  it('respeita initialization e fim de linha do Windows', () => {
    const fonte = UNIT.replace('\nend.', '\ninitialization\n  Randomize;\n\nend.').replace(/\n/g, '\r\n');
    const r = adicionarManipulador(fonte, 'TFrmPrincipal', 'FormCreate', '(Sender: TObject)');
    expect(r.fonte.indexOf('procedure TFrmPrincipal.FormCreate')).toBeLessThan(r.fonte.indexOf('initialization'));
    expect(r.fonte.split('\r\n').length).toBe(r.fonte.split('\n').length);
  });
});

describe('uses', () => {
  it('acrescenta a unit que falta e nao repete a que existe', () => {
    const novo = garantirUses(UNIT, 'DBGrids');
    expect(novo).toContain('Dialogs, StdCtrls, DBGrids;');
    expect(garantirUses(novo, 'dbgrids')).toBe(novo);
    expect(garantirUses(UNIT, 'StdCtrls')).toBe(UNIT);
  });

  it('cria a clausula quando a interface nao tem uses', () => {
    const semUses = 'unit u;\ninterface\ntype\n  TX = class\n  end;\nimplementation\nuses SysUtils;\nend.\n';
    expect(garantirUses(semUses, 'Classes')).toContain('interface\n\nuses\n  Classes;\ntype');
  });
});
