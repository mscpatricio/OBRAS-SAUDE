import { describe, expect, it } from 'vitest';
import { apenasErros, errosDeOrigem, interpretarLinha, interpretarSaida } from '../src/erros';

// saida real do lazbuild 3.0 / fpc 3.2.2 (Linux) com um erro de sintaxe proposital
const SAIDA_REAL = `Hint: (11030) Start of reading config file /etc/fpc.cfg
Free Pascal Compiler version 3.2.2+dfsg-32 [2024/01/05] for x86_64
(1002) Target OS: Linux for x86-64
(3104) Compiling Ola.lpr
(3104) Compiling uFrmPrincipal.pas
/proj/ola/uFrmPrincipal.pas(19,30) Hint: (5024) Parameter "Sender" not used
/proj/ola/uFrmPrincipal.pas(36,3) Error: (5000) Identifier not found "lblSaudaca"
/proj/ola/uFrmPrincipal.pas(48) Fatal: (10026) There were 1 errors compiling module, stopping
Fatal: (1018) Compilation aborted
Error: (lazbuild) failed compiling of project /proj/ola/Ola.lpi`;

describe('parser de erros do FPC', () => {
  it('extrai arquivo, linha, coluna, nivel, codigo e mensagem', () => {
    const m = interpretarLinha('/proj/ola/uFrmPrincipal.pas(36,3) Error: (5000) Identifier not found "lblSaudaca"', '/proj/ola');
    expect(m).toEqual({
      arquivo: 'uFrmPrincipal.pas',
      linha: 36,
      coluna: 3,
      nivel: 'erro',
      codigo: 5000,
      mensagem: 'Identifier not found "lblSaudaca"',
    });
  });

  it('entende caminho do Windows e mensagem sem codigo', () => {
    const m = interpretarLinha('C:\\Projetos\\Ola\\uClasses.pas(12,5) Warning: Variable "x" does not seem to be initialized');
    expect(m?.arquivo).toBe('C:\\Projetos\\Ola\\uClasses.pas');
    expect(m?.nivel).toBe('aviso');
    expect(m?.codigo).toBeNull();
    expect(m?.linha).toBe(12);
  });

  it('entende mensagem sem arquivo', () => {
    expect(interpretarLinha('Fatal: (1018) Compilation aborted')).toMatchObject({ arquivo: null, linha: null, nivel: 'fatal', codigo: 1018 });
  });

  it('ignora linhas que nao sao mensagens', () => {
    expect(interpretarLinha('(3104) Compiling Ola.lpr')).toBeNull();
    expect(interpretarLinha('')).toBeNull();
  });

  it('separa os erros do restante na saida inteira', () => {
    const todas = interpretarSaida(SAIDA_REAL, '/proj/ola');
    const erros = apenasErros(todas);
    expect(todas.some((m) => m.nivel === 'dica')).toBe(true);
    expect(erros[0]).toMatchObject({ arquivo: 'uFrmPrincipal.pas', linha: 36, coluna: 3 });
    expect(erros.at(-1)?.mensagem).toContain('failed compiling of project');
  });

  it('conta so os erros de origem quando ha erro com posicao', () => {
    const todas = interpretarSaida(SAIDA_REAL, '/proj/ola');
    expect(apenasErros(todas).length).toBeGreaterThan(1);
    expect(errosDeOrigem(todas)).toHaveLength(1);
    // sem nenhum erro com posicao, as linhas-resumo sao tudo o que se tem
    const soResumo = interpretarSaida('Fatal: (10022) Can\'t find unit uClasses used by Ola', '/proj/ola');
    expect(errosDeOrigem(soResumo)).toHaveLength(1);
  });
});
