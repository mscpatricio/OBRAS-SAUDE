import { execFileSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { mkdtemp, readdir, readFile, rm } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { criarProjetoDeModelo, localizarToolchain, procurarNoPath, type Toolchain } from '@pascalina/build';
import type { Mensagem } from '@pascalina/providers';
import { aprovarPlano, executarAgente, lerConfig, type EventoAgente, type OpcoesAgente, type Plano } from '../src';
import { dizer, roteiro, ultimosResultados, usar, type Passo } from './apoio';

// Ciclo completo com um "modelo" roteirizado e compilacao de verdade: o Arquiteto propoe o plano,
// a pessoa aprova, o Construtor escreve o cadastro de clientes (com dois erros de proposito),
// o Corretor conserta, a IDE entrega em dist/. O roteiro usa o cadastro de referencia de test/fixtures.

const RAIZ = path.resolve(__dirname, '../../..');
const FIXTURES = path.join(__dirname, 'fixtures/cadastro');
const tc: Toolchain | null = await localizarToolchain({ dirEmbarcado: path.join(RAIZ, 'resources/toolchain') });
const temGit = procurarNoPath('git') !== null;
const temTela = process.platform !== 'linux' || Boolean(process.env.DISPLAY) || procurarNoPath('xvfb-run') !== null;

const fixture = (nome: string): Promise<string> => readFile(path.join(FIXTURES, nome), 'utf8');

const PLANO: Plano = {
  resumo: 'Cadastro de clientes com nome, e-mail e telefone, gravado em SQLite.',
  entidades: [{ nome: 'Cliente', campos: [{ nome: 'Nome', tipo: 'string', obrigatorio: true }] }],
  classes: [
    { nome: 'TCliente', unit: 'uCliente', responsabilidade: 'Dados e validação' },
    { nome: 'TConexao', unit: 'uConexao', responsabilidade: 'Abre o banco' },
    { nome: 'TRepositorioCliente', unit: 'uRepositorioCliente', responsabilidade: 'SQL de clientes', padrao: 'Repositório' },
  ],
  formularios: [{ nome: 'TFrmPrincipal', unit: 'uFrmPrincipal', titulo: 'Cadastro de clientes', descricao: 'Lista e edita clientes' }],
  tabelas: [{ nome: 'clientes', colunas: [{ nome: 'id', tipo: 'INTEGER', restricoes: 'PRIMARY KEY AUTOINCREMENT' }] }],
  padroes: ['Repositório'],
};

describe.skipIf(!tc)('ciclo do agente com compilação real', () => {
  let tmp: string;
  let dir: string;
  let lpi: string;
  const eventos: EventoAgente[] = [];
  const perguntas: string[] = [];

  const rodar = (modo: OpcoesAgente['modo'], texto: string, passos: Passo[], historico: Mensagem[] = []) => {
    const provedor = roteiro(passos);
    return executarAgente({
      modo,
      texto,
      historico,
      provedor,
      dir,
      lpi,
      toolchain: tc,
      perguntar: async (pergunta) => {
        perguntas.push(pergunta);
        return 'Tentar outra abordagem';
      },
      aoEvento: (e) => eventos.push(e),
    }).then((resultado) => ({ resultado, provedor }));
  };

  beforeAll(async () => {
    tmp = await mkdtemp(path.join(os.tmpdir(), 'pascalina-agente-'));
    const projeto = await criarProjetoDeModelo({ dirModelo: path.join(RAIZ, 'templates/ola'), dirDestino: path.join(tmp, 'Cadastro'), nome: 'Cadastro' });
    dir = projeto.dir;
    lpi = projeto.lpi;
  });
  afterAll(async () => {
    await rm(tmp, { recursive: true, force: true });
  });

  it('Arquiteto: grava o plano proposto e não escreve código', async () => {
    const { resultado, provedor } = await rodar('arquiteto', 'Quero um cadastro de clientes com SQLite.', [
      () => [usar('listar_projeto')],
      (p) => {
        expect(ultimosResultados(p)).toContain('uFrmPrincipal.pas');
        expect(ultimosResultados(p)).toContain('declara TFrmPrincipal(TForm)');
        return [dizer(`O sistema terá uma tela de cadastro.\n\n\`\`\`json\n${JSON.stringify(PLANO, null, 2)}\n\`\`\``)];
      },
    ]);
    expect(resultado.situacao).toBe('concluido');
    // o Arquiteto so recebe ferramentas de leitura
    expect(provedor.pedidos[0]!.ferramentas.map((f) => f.nome).sort()).toEqual(['diagrama_classes', 'ler_unit', 'listar_projeto', 'perguntar_pessoa']);
    expect(provedor.pedidos[0]!.sistema).toContain('Modo Arquiteto');
    const config = await lerConfig(dir);
    expect(config.plano?.resumo).toBe(PLANO.resumo);
    expect(config.planoAprovado).toBe(false);
    expect(eventos.some((e) => e.tipo === 'plano')).toBe(true);
  });

  it('Construtor: recusa plano não aprovado', async () => {
    const { resultado, provedor } = await rodar('construtor', 'Construa.', []);
    expect(resultado.situacao).toBe('erro');
    expect(resultado.erro).toContain('ainda não foi aprovado');
    expect(provedor.pedidos).toHaveLength(0);
  });

  let conversa: Mensagem[] = [];

  it('Construtor e Corretor: escrevem o cadastro, consertam os erros e entregam em dist/', async () => {
    await aprovarPlano(dir);
    eventos.length = 0;
    const cliente = await fixture('uCliente.pas');
    const formPas = await fixture('uFrmPrincipal.pas');

    const { resultado, provedor } = await rodar('construtor', 'Construa o sistema do plano.', [
      (p) => {
        // o plano aprovado abre a conversa
        const primeira = p.mensagens[0]!.blocos[0]!;
        expect(primeira.tipo === 'texto' && primeira.texto).toContain('"resumo": "Cadastro de clientes');
        return [usar('listar_projeto'), usar('ler_unit', { arquivo: 'uFrmPrincipal.pas' })];
      },
      // erro de proposito: "Resul" em vez de "Result"
      () => [usar('criar_unit', { nome: 'uCliente', conteudo: cliente.replace("Result := '';", "Resul := '';") })],
      () => [usar('compilar')],
      (p) => {
        const build = JSON.parse(ultimosResultados(p)) as { ok: boolean; tentativa: number; erros_novos: Array<{ arquivo: string; linha: number; mensagem: string; contexto: string }> };
        expect(build.ok).toBe(false);
        expect(build.tentativa).toBe(1);
        expect(build.erros_novos[0]!.arquivo).toBe('uCliente.pas');
        expect(build.erros_novos[0]!.mensagem).toContain('Resul');
        expect(build.erros_novos[0]!.contexto).toContain(`>${build.erros_novos[0]!.linha} |   Resul := '';`);
        return [usar('editar_trecho', { arquivo: 'uCliente.pas', antigo: "Resul := '';", novo: "Result := '';" })];
      },
      async (p) => {
        expect(ultimosResultados(p)).toContain("- Resul := '';");
        expect(ultimosResultados(p)).toContain("+ Result := '';");
        return [
          usar('criar_unit', { nome: 'uConexao', conteudo: await fixture('uConexao.pas') }),
          usar('criar_unit', { nome: 'uRepositorioCliente', conteudo: await fixture('uRepositorioCliente.pas') }),
          usar('criar_unit', { nome: 'uAutoteste', conteudo: await fixture('uAutoteste.pas') }),
        ];
      },
      () => [usar('compilar')],
      async (p) => {
        expect(JSON.parse(ultimosResultados(p))).toMatchObject({ ok: true });
        // o formulario do modelo vira a tela do cadastro; a unit sai sem o campo da grade (segundo erro de proposito)
        const pasAtual = await readFile(path.join(dir, 'uFrmPrincipal.pas'), 'utf8');
        const lfmAtual = await readFile(path.join(dir, 'uFrmPrincipal.lfm'), 'utf8');
        const lpr = await readFile(path.join(dir, 'Cadastro.lpr'), 'utf8');
        expect(lpr).toContain('uFrmPrincipal, uCliente, uConexao, uRepositorioCliente, uAutoteste;');
        return [
          usar('editar_trecho', { arquivo: 'uFrmPrincipal.pas', antigo: pasAtual, novo: formPas.replace('    grdClientes: TDBGrid;\n', '') }),
          usar('editar_trecho', { arquivo: 'uFrmPrincipal.lfm', antigo: lfmAtual, novo: await fixture('uFrmPrincipal.lfm') }),
          usar('editar_trecho', {
            arquivo: 'Cadastro.lpr',
            antigo: 'begin\n  RequireDerivedFormResource',
            novo: "begin\n  if (ParamCount > 0) and (ParamStr(1) = '--autoteste') then\n    Halt(RodarAutoteste);\n  RequireDerivedFormResource",
          }),
        ];
      },
      // o "modelo" da o trabalho por terminado sem compilar: a IDE confere mesmo assim
      () => [dizer('Sistema construído.')],
      // --- Modo Corretor, chamado pela IDE depois do build final ---
      (p) => {
        expect(p.sistema).toContain('Modo Corretor');
        expect(p.ferramentas.map((f) => f.nome).sort()).toEqual(['editar_trecho', 'ler_unit']);
        expect(ultimosResultados(p)).toContain('O componente grdClientes: TDBGrid está no uFrmPrincipal.lfm, mas não é campo da classe TFrmPrincipal');
        return [usar('editar_trecho', { arquivo: 'uFrmPrincipal.pas', antigo: '    edtTelefone: TEdit;\n', novo: '    edtTelefone: TEdit;\n    grdClientes: TDBGrid;\n' })];
      },
      () => [dizer('Faltava declarar a grade na classe do formulário.')],
    ]);

    expect(resultado.erro).toBeUndefined();
    expect(resultado.situacao).toBe('concluido');
    expect(provedor.restantes()).toBe(0);
    conversa = resultado.historico;

    // entrega
    expect(resultado.entrega).toEqual({ executavel: `dist/Cadastro${process.platform === 'win32' ? '.exe' : ''}`, leiame: 'dist/LEIA-ME.txt' });
    expect(existsSync(path.join(dir, resultado.entrega!.executavel))).toBe(true);
    const leiame = await readFile(path.join(dir, 'dist/LEIA-ME.txt'), 'utf8');
    expect(leiame).toContain(PLANO.resumo);
    expect(leiame).toContain('sqlite3.dll');

    // eventos que a IDE mostra: modos, arquivos, builds, entrega
    expect(eventos.filter((e) => e.tipo === 'modo').map((e) => e.tipo === 'modo' && e.modo)).toEqual(['construtor', 'corretor']);
    expect(eventos.filter((e) => e.tipo === 'arquivo' && e.acao === 'criado').map((e) => e.tipo === 'arquivo' && e.arquivo)).toEqual([
      'uCliente.pas',
      'uConexao.pas',
      'uRepositorioCliente.pas',
      'uAutoteste.pas',
    ]);
    expect(eventos.filter((e) => e.tipo === 'build').map((e) => e.tipo === 'build' && e.ok)).toEqual([false, true, false, true]);
    expect(eventos.at(-1)?.tipo).toBe('entrega');

    // o .lpi tambem conhece as units novas
    expect(await readFile(lpi, 'utf8')).toContain('<Filename Value="uRepositorioCliente.pas"/>');

    // historico de ferramentas em .pascalina/log
    const logs = await readdir(path.join(dir, '.pascalina/log'));
    // o mais recente: o pedido recusado antes tambem deixou um registro
    const registro = await readFile(path.join(dir, '.pascalina/log', logs.filter((l) => l.endsWith('-construtor.jsonl')).sort().at(-1)!), 'utf8');
    const linhas = registro.trim().split('\n').map((l) => JSON.parse(l) as { tipo: string; nome?: string });
    expect(linhas.filter((l) => l.tipo === 'ferramenta').map((l) => l.nome)).toContain('criar_unit');
    expect(linhas.at(-1)!.tipo).toBe('fim');

    // um commit antes de cada build
    if (temGit) {
      const commits = execFileSync('git', ['log', '--format=%s'], { cwd: dir, encoding: 'utf8' }).trim().split('\n');
      // dist/ fica fora do git: o ultimo commit e o que antecedeu o build limpo, ja com a correcao
      expect(commits[0]).toMatch(/^agente: antes do build \d+$/);
      expect(commits.filter((c) => c.startsWith('agente: antes do build')).length).toBeGreaterThanOrEqual(3);
      expect(execFileSync('git', ['status', '--porcelain'], { cwd: dir, encoding: 'utf8' }).trim()).toBe('');
    }
  });

  it.skipIf(!temTela)('Construtor: continua a conversa, roda o autoteste e a janela', async () => {
    const { resultado } = await rodar(
      'construtor',
      'Rode o autoteste.',
      [
        () => [usar('compilar')],
        () => [usar('executar', { argumentos: ['--autoteste'] })],
        (p) => {
          const r = JSON.parse(ultimosResultados(p)) as { encerrou_sozinho: boolean; codigo_de_saida: number; autoteste_log: string };
          expect(r.encerrou_sozinho).toBe(true);
          expect(r.codigo_de_saida).toBe(0);
          expect(r.autoteste_log).toContain('AUTOTESTE OK');
          return [usar('executar', { segundos: 3 })];
        },
        (p) => {
          expect(JSON.parse(ultimosResultados(p))).toMatchObject({ encerrou_sozinho: false });
          return [dizer('Autoteste passou e a janela abre.')];
        },
      ],
      conversa,
    );
    expect(resultado.situacao).toBe('concluido');
    // nada mudou nos fontes: nao ha nova entrega
    expect(resultado.entrega).toBeNull();
    expect(resultado.historico.length).toBeGreaterThan(conversa.length);
  });

  it('erro que não sai: pergunta à pessoa a cada 3 falhas e para no limite de tentativas', async () => {
    perguntas.length = 0;
    eventos.length = 0;
    const compilarDeNovo: Passo = () => [usar('compilar')];
    const { resultado, provedor } = await rodar('construtor', 'Mude a validação.', [
      () => [usar('editar_trecho', { arquivo: 'uCliente.pas', antigo: "Result := '';", novo: "Resultado := '';" })],
      compilarDeNovo,
      compilarDeNovo,
      compilarDeNovo,
      (p) => {
        const build = JSON.parse(ultimosResultados(p)) as { tentativa: number; erros_novos: unknown[]; erros_que_continuam: unknown[]; orientacao_da_pessoa: string };
        expect(build.tentativa).toBe(3);
        // so o primeiro build trouxe o erro como novo
        expect(build.erros_novos).toHaveLength(0);
        expect(build.erros_que_continuam.length).toBeGreaterThan(0);
        expect(build.orientacao_da_pessoa).toBe('Tentar outra abordagem');
        return [usar('compilar')];
      },
      ...Array.from({ length: 4 }, () => compilarDeNovo),
    ]);
    // a contagem recomeça depois de cada orientação: pergunta no 3º e no 6º build
    expect(perguntas).toHaveLength(2);
    expect(perguntas[0]).toContain('O mesmo erro continua depois de 3 tentativas');
    expect(resultado.situacao).toBe('limite-de-tentativas');
    // 8 tentativas (padrao do pascalina.json) e o agente e parado sem nova chamada ao modelo
    expect(eventos.filter((e) => e.tipo === 'build')).toHaveLength(8);
    expect(provedor.restantes()).toBe(0);
    expect(resultado.entrega).toBeNull();
  });
});
