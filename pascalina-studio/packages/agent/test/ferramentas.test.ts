import { mkdtemp, readFile, rm, symlink, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { criarProjetoDeModelo } from '@pascalina/build';
import { extrairClasses } from '@pascalina/pascal-parser';
import { ControleDeBuild, conferirFormulario, extrairPlano, FERRAMENTAS, ferramentasDe, gerarDiagrama, sistemaDe, type Contexto, type EventoAgente } from '../src';
import { validarEntrada } from '../src/validar';

// Ferramentas que nao precisam do compilador: leitura, criacao e edicao de fontes dentro do projeto.

const RAIZ = path.resolve(__dirname, '../../..');
const FIXTURES = path.join(__dirname, 'fixtures/cadastro');

let tmp: string;
let ctx: Contexto;
const eventos: EventoAgente[] = [];

const chamar = (nome: string, entrada: Record<string, unknown> = {}): Promise<string> => {
  const ferramenta = FERRAMENTAS.find((f) => f.nome === nome)!;
  expect(validarEntrada(ferramenta.esquema, entrada)).toBeNull();
  return ferramenta.executar(entrada, ctx);
};
const noDisco = (arquivo: string): Promise<string> => readFile(path.join(ctx.dir, arquivo), 'utf8');

beforeAll(async () => {
  tmp = await mkdtemp(path.join(os.tmpdir(), 'pascalina-ferr-'));
  const projeto = await criarProjetoDeModelo({ dirModelo: path.join(RAIZ, 'templates/ola'), dirDestino: path.join(tmp, 'Loja'), nome: 'Loja' });
  ctx = {
    dir: projeto.dir,
    lpi: projeto.lpi,
    toolchain: null,
    builds: new ControleDeBuild(projeto.dir, projeto.lpi, null, 8),
    perguntar: async (_pergunta, opcoes) => opcoes[0] ?? 'sim',
    evento: (e) => eventos.push(e),
  };
});
afterAll(async () => {
  await rm(tmp, { recursive: true, force: true });
});

describe('modos e esquemas', () => {
  it('as nove ferramentas do projeto existem, com esquema fechado', () => {
    expect(FERRAMENTAS.map((f) => f.nome)).toEqual([
      'listar_projeto', 'ler_unit', 'criar_unit', 'criar_form', 'editar_trecho', 'compilar', 'executar', 'diagrama_classes', 'perguntar_pessoa',
    ]);
    for (const f of FERRAMENTAS) expect(f.esquema.additionalProperties).toBe(false);
  });
  it('só o Construtor recebe ferramentas que alteram o projeto', () => {
    for (const modo of ['arquiteto', 'revisor', 'professor'] as const) {
      expect(ferramentasDe(modo).every((f) => f.somenteLeitura)).toBe(true);
    }
    expect(ferramentasDe('corretor').map((f) => f.nome)).toEqual(['editar_trecho', 'ler_unit']);
    expect(ferramentasDe('construtor')).toHaveLength(9);
  });
  it('cada modo tem prompt próprio sobre a base comum', () => {
    for (const modo of ['arquiteto', 'construtor', 'corretor', 'revisor', 'professor'] as const) {
      const sistema = sistemaDe(modo);
      expect(sistema).toContain('{$mode delphi}{$H+}');
      expect(sistema.toLowerCase()).toContain(`## modo ${modo}`);
    }
  });
  it('recusa entrada fora do esquema', () => {
    const esquema = FERRAMENTAS.find((f) => f.nome === 'editar_trecho')!.esquema;
    expect(validarEntrada(esquema, { arquivo: 'a.pas', antigo: 'x' })).toBe('falta novo');
    expect(validarEntrada(esquema, { arquivo: 'a.pas', antigo: 'x', novo: 1 })).toBe('novo deve ser texto');
    expect(validarEntrada(esquema, { arquivo: 'a.pas', antigo: 'x', novo: 'y', extra: true })).toContain('não aceita o campo "extra"');
    expect(validarEntrada(esquema, 'texto solto')).toBe('entrada deve ser um objeto');
    const executar = FERRAMENTAS.find((f) => f.nome === 'executar')!.esquema;
    expect(validarEntrada(executar, { argumentos: ['--autoteste', 3] })).toBe('argumentos[1] deve ser texto');
  });
});

describe('leitura', () => {
  it('listar_projeto mostra arquivos, linhas e classes', async () => {
    const lista = await chamar('listar_projeto');
    expect(lista).toContain('Projeto Loja (programa: Loja.lpr)');
    expect(lista).toMatch(/uFrmPrincipal\.pas — \d+ linhas; declara TFrmPrincipal\(TForm\)/);
    expect(lista).toContain('Plano: nenhum.');
  });
  it('ler_unit numera as linhas e aceita intervalo', async () => {
    const trecho = await chamar('ler_unit', { arquivo: 'uFrmPrincipal.pas', inicio: 1, fim: 3 });
    expect(trecho.split('\n').slice(1)).toEqual(['1 | unit uFrmPrincipal;', '2 | ', '3 | {$mode delphi}{$H+}']);
  });
  it('não sai da pasta do projeto', async () => {
    await writeFile(path.join(tmp, 'segredo.txt'), 'fora', 'utf8');
    await symlink(tmp, path.join(ctx.dir, 'atalho'));
    await expect(chamar('ler_unit', { arquivo: '../segredo.txt' })).rejects.toThrow('fora da pasta do projeto');
    await expect(chamar('ler_unit', { arquivo: path.join(tmp, 'segredo.txt') })).rejects.toThrow('fora da pasta do projeto');
    await expect(chamar('ler_unit', { arquivo: 'atalho/segredo.txt' })).rejects.toThrow('fora da pasta do projeto');
    await expect(chamar('ler_unit', { arquivo: '.git/config' })).rejects.toThrow('não acessa');
    await expect(chamar('editar_trecho', { arquivo: 'Loja.lpi', antigo: 'a', novo: 'b' })).rejects.toThrow('não grava');
    await expect(chamar('ler_unit', { arquivo: 'bin/Loja.exe' })).rejects.toThrow();
  });
});

describe('criar e editar', () => {
  it('criar_unit grava, inclui no programa e no .lpi, e não sobrescreve', async () => {
    const fonte = await readFile(path.join(FIXTURES, 'uCliente.pas'), 'utf8');
    await expect(chamar('criar_unit', { nome: 'uPessoa', conteudo: fonte })).rejects.toThrow('declara "unit uCliente;"');
    await expect(chamar('criar_unit', { nome: 'uCliênte', conteudo: fonte })).rejects.toThrow('não é um nome de unit válido');
    expect(await chamar('criar_unit', { nome: 'uCliente', conteudo: fonte })).toContain('uCliente.pas criada');
    expect(await noDisco('Loja.lpr')).toContain('uFrmPrincipal, uCliente;');
    expect(await noDisco('Loja.lpi')).toMatch(/<Unit>\s+<Filename Value="uCliente\.pas"\/>\s+<IsPartOfProject Value="True"\/>\s+<\/Unit>\s+<\/Units>/);
    await expect(chamar('criar_unit', { nome: 'uCliente', conteudo: fonte })).rejects.toThrow('já existe');
    expect(eventos.filter((e) => e.tipo === 'arquivo').map((e) => e.tipo === 'arquivo' && `${e.arquivo}:${e.acao}`)).toEqual([
      'uCliente.pas:criado', 'Loja.lpr:alterado', 'Loja.lpi:alterado',
    ]);
  });

  const PAS_SOBRE = `unit uFrmSobre;

{$mode delphi}{$H+}

interface

uses
  Classes, SysUtils, Forms, Controls, StdCtrls;

type
  TFrmSobre = class(TForm)
    btnFechar: TButton;
    lblTexto: TLabel;
    procedure btnFecharClick(Sender: TObject);
  end;

var
  FrmSobre: TFrmSobre;

implementation

{$R *.lfm}

procedure TFrmSobre.btnFecharClick(Sender: TObject);
begin
  Close;
end;

end.
`;
  const LFM_SOBRE = `object FrmSobre: TFrmSobre
  Left = 300
  Height = 160
  Top = 200
  Width = 320
  Caption = 'Sobre'
  object lblTexto: TLabel
    Left = 16
    Height = 17
    Top = 16
    Width = 200
    Caption = 'Loja — versão 1.0'
  end
  object btnFechar: TButton
    Left = 16
    Height = 30
    Top = 56
    Width = 90
    Caption = 'Fechar'
    OnClick = btnFecharClick
    TabOrder = 0
  end
end
`;

  it('criar_form recusa formulário cujo .lfm não combina com a unit', async () => {
    const semCampo = PAS_SOBRE.replace('    lblTexto: TLabel;\n', '');
    await expect(chamar('criar_form', { unit: 'uFrmSobre', pas: semCampo, lfm: LFM_SOBRE })).rejects.toThrow(
      'O componente lblTexto: TLabel está no uFrmSobre.lfm, mas não é campo da classe TFrmSobre',
    );
    const semMetodo = LFM_SOBRE.replace('btnFecharClick', 'btnSairClick');
    await expect(chamar('criar_form', { unit: 'uFrmSobre', pas: PAS_SOBRE, lfm: semMetodo })).rejects.toThrow('método btnSairClick, que não existe');
    await expect(chamar('criar_form', { unit: 'uFrmSobre', pas: PAS_SOBRE.replace('{$R *.lfm}', ''), lfm: LFM_SOBRE })).rejects.toThrow('{$R *.lfm}');
    await expect(chamar('criar_form', { unit: 'uFrmSobre', pas: PAS_SOBRE, lfm: LFM_SOBRE.replace(/end\n$/, '') })).rejects.toThrow('não pôde ser lido');
    await expect(chamar('criar_form', { unit: 'uFrmSobre', pas: PAS_SOBRE.replace('  FrmSobre: TFrmSobre;', '  Outro: TFrmSobre;'), lfm: LFM_SOBRE })).rejects.toThrow('var FrmSobre: TFrmSobre;');
    await expect(noDisco('uFrmSobre.pas')).rejects.toThrow();
  });

  it('criar_form grava os dois arquivos e registra a criação no programa', async () => {
    expect(await chamar('criar_form', { unit: 'uFrmSobre', pas: PAS_SOBRE, lfm: LFM_SOBRE })).toContain('criado ao iniciar como FrmSobre');
    const lpr = await noDisco('Loja.lpr');
    expect(lpr).toContain('uFrmPrincipal, uCliente, uFrmSobre;');
    expect(lpr).toContain('  Application.CreateForm(TFrmPrincipal, FrmPrincipal);\n  Application.CreateForm(TFrmSobre, FrmSobre);\n  Application.Run;');
    expect(await noDisco('Loja.lpi')).toContain('<ComponentName Value="FrmSobre"/>');
    expect(await noDisco('uFrmSobre.lfm')).toBe(LFM_SOBRE);
  });

  it('editar_trecho troca um trecho único e devolve a diferença', async () => {
    const r = await chamar('editar_trecho', {
      arquivo: 'uFrmSobre.pas',
      antigo: 'begin\n  Close;\nend;',
      novo: 'begin\n  // Fecha só esta janela\n  Close;\nend;',
    });
    expect(r).toBe('uFrmSobre.pas alterado.\n@@ linha 26 @@\n+   // Fecha só esta janela');
    expect(await noDisco('uFrmSobre.pas')).toContain('begin\n  // Fecha só esta janela\n  Close;\nend;');
  });

  it('editar_trecho recusa trecho ausente, repetido ou que quebra o .lfm', async () => {
    await expect(chamar('editar_trecho', { arquivo: 'uFrmSobre.pas', antigo: 'Fechar;', novo: 'Close;' })).rejects.toThrow('não foi encontrado');
    await expect(chamar('editar_trecho', { arquivo: 'uFrmSobre.lfm', antigo: '    Left = 16\n', novo: '    Left = 24\n' })).rejects.toThrow('aparece 2 vezes');
    await expect(chamar('editar_trecho', { arquivo: 'uFrmSobre.lfm', antigo: "Caption = 'Fechar'", novo: "Caption = 'Fechar" })).rejects.toThrow('Nada foi gravado');
    expect(await noDisco('uFrmSobre.lfm')).toBe(LFM_SOBRE);
    await expect(chamar('editar_trecho', { arquivo: 'uNada.pas', antigo: 'a', novo: 'b' })).rejects.toThrow('não existe');
  });

  it('editar_trecho preserva fim de linha CRLF', async () => {
    await writeFile(path.join(ctx.dir, 'notas.txt'), 'um\r\ndois\r\ntres\r\n', 'utf8');
    await chamar('editar_trecho', { arquivo: 'notas.txt', antigo: 'um\ndois', novo: 'um\n2' });
    expect(await noDisco('notas.txt')).toBe('um\r\n2\r\ntres\r\n');
  });

  it('perguntar_pessoa devolve a resposta', async () => {
    expect(await chamar('perguntar_pessoa', { pergunta: 'Telefone é obrigatório?', opcoes: ['Sim', 'Não'] })).toBe('Resposta da pessoa: Sim');
  });
});

describe('formulários, diagrama e plano', () => {
  it('conferirFormulario aceita o formulário de referência', async () => {
    const lfm = await readFile(path.join(FIXTURES, 'uFrmPrincipal.lfm'), 'utf8');
    const pas = await readFile(path.join(FIXTURES, 'uFrmPrincipal.pas'), 'utf8');
    expect(conferirFormulario('uFrmPrincipal.lfm', lfm, 'uFrmPrincipal.pas', pas)).toEqual([]);
  });

  it('diagrama_classes gera Mermaid com herança, membros e associações', async () => {
    const fontes = await Promise.all(['uCliente.pas', 'uConexao.pas', 'uRepositorioCliente.pas'].map((f) => readFile(path.join(FIXTURES, f), 'utf8')));
    const diagrama = gerarDiagrama(fontes.flatMap(extrairClasses));
    expect(diagrama.split('\n')[0]).toBe('classDiagram');
    expect(diagrama).toContain('  class TCliente {\n    -FId Integer\n    -FNome string');
    expect(diagrama).toContain('    +Validar() string');
    expect(diagrama).toContain('    +Listar() TListaClientes');
    expect(diagrama).toContain('    +Conexao TSQLite3Connection');
    // o projeto de teste tem uCliente (criada acima) e os formularios
    const doProjeto = await chamar('diagrama_classes');
    expect(doProjeto).toContain('TForm <|-- TFrmSobre');
    expect(doProjeto).toContain('class TCliente {');
    // componentes do formulario nao entram como atributos
    expect(doProjeto).not.toContain('lblTexto');
  });

  it('extrairPlano lê o último bloco json e aponta o que falta', () => {
    expect(extrairPlano('Qual o nome da empresa?')).toBeNull();
    expect(extrairPlano('```json\n{ "resumo": "x" \n```')).toMatchObject({ erro: expect.stringContaining('não pôde ser lido') });
    expect(extrairPlano('```json\n{"resumo":"x","entidades":[],"classes":[],"formularios":[]}\n```')).toEqual({ erro: '"tabelas" deve ser uma lista de objetos' });
    expect(extrairPlano('```json\n{"resumo":"x","entidades":[],"classes":[{"nome":"TA"}],"formularios":[],"tabelas":[]}\n```')).toEqual({
      erro: 'toda classe precisa de "nome" e "unit"',
    });
    const ok = extrairPlano('rascunho\n```json\n{}\n```\nfinal\n```json\n{"resumo":"x","entidades":[],"classes":[{"nome":"TA","unit":"uA","responsabilidade":"r"}],"formularios":[],"tabelas":[]}\n```');
    expect(ok).toMatchObject({ plano: { resumo: 'x' } });
  });
});
