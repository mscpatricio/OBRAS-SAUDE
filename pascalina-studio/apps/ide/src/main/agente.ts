// Agente no processo principal: configuracao do provedor, chave no cofre do sistema,
// conversa por modo e a ponte de eventos com o chat do renderer.

import { app, ipcMain, safeStorage } from 'electron';
import { existsSync } from 'node:fs';
import { mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { aprovarPlano, executarAgente, lerConfig, type ModoEscolhido } from '@pascalina/agent';
import { executavelDoLpi, type Toolchain } from '@pascalina/build';
import {
  criarClaude,
  criarOllama,
  MODELO_CLAUDE_PADRAO,
  MODELO_OLLAMA_PADRAO,
  MODELOS_CLAUDE,
  MODELOS_OLLAMA,
  URL_OLLAMA_PADRAO,
  type Mensagem,
  type Provedor,
} from '@pascalina/providers';
import { CANAIS, type ConfigDoAgente, type EstadoDoPlano, type EventoDoChat, type FimDoAgente, type LinhaConsole, type NomeProvedor, type Resposta } from '../comum/api';

interface PreferenciasDoAgente {
  provedor: NomeProvedor;
  modeloClaude: string;
  modeloOllama: string;
  urlOllama: string;
}

/** O que o agente precisa do restante do processo principal. */
export interface Ambiente {
  projeto(): { nome: string; dir: string; lpi: string } | null;
  toolchain(): Promise<Toolchain | null>;
  /** true enquanto a pessoa compila ou roda o programa pelos botoes da IDE. */
  ocupado(): boolean;
  enviar(canal: string, dado: unknown): void;
  enviarLinha(linha: LinhaConsole): void;
  /** O agente gerou um executavel: o botao Executar da IDE passa a usa-lo. */
  aoGerarExecutavel(caminho: string): void;
}

const MODOS: ModoEscolhido[] = ['arquiteto', 'construtor', 'revisor', 'professor'];
const PADRAO: PreferenciasDoAgente = {
  provedor: 'claude',
  modeloClaude: MODELO_CLAUDE_PADRAO,
  modeloOllama: MODELO_OLLAMA_PADRAO,
  urlOllama: URL_OLLAMA_PADRAO,
};

const arquivoPreferencias = (): string => path.join(app.getPath('userData'), 'agente.json');
const arquivoChave = (): string => path.join(app.getPath('userData'), 'chave-anthropic.bin');

/** Chave que so vale ate fechar a IDE (maquina sem cofre de senhas). */
let chaveDaSessao: string | null = null;
let emCurso: AbortController | null = null;
/** Uma conversa por modo, do projeto aberto. */
let conversas = new Map<ModoEscolhido, Mensagem[]>();
let dirDasConversas: string | null = null;
let sequenciaDePerguntas = 0;
const perguntasAbertas = new Map<number, (resposta: string) => void>();

export const agenteTrabalhando = (): boolean => emCurso !== null;

/** Esquece as conversas e cancela o que estiver rodando (troca ou fechamento de projeto). */
export function reiniciarAgente(): void {
  emCurso?.abort();
  conversas = new Map();
  dirDasConversas = null;
  for (const responder of perguntasAbertas.values()) responder('Parar aqui');
  perguntasAbertas.clear();
}

/**
 * O cofre do sistema (DPAPI, Keychain, libsecret) cifra a chave. Em Linux sem cofre o Electron
 * cai em "basic_text", que nao protege nada: nesse caso a chave fica so na memoria.
 */
function cofreDisponivel(): boolean {
  if (!safeStorage.isEncryptionAvailable()) return false;
  return process.platform !== 'linux' || safeStorage.getSelectedStorageBackend() !== 'basic_text';
}

async function lerChave(): Promise<{ chave: string; origem: ConfigDoAgente['chave'] } | null> {
  if (cofreDisponivel() && existsSync(arquivoChave())) {
    try {
      return { chave: safeStorage.decryptString(await readFile(arquivoChave())), origem: 'guardada' };
    } catch {
      // arquivo cifrado por outro usuario ou corrompido: trata como ausente
    }
  }
  if (chaveDaSessao) return { chave: chaveDaSessao, origem: 'sessao' };
  const doAmbiente = process.env.ANTHROPIC_API_KEY?.trim();
  return doAmbiente ? { chave: doAmbiente, origem: 'ambiente' } : null;
}

async function lerPreferencias(): Promise<PreferenciasDoAgente> {
  try {
    const lido = JSON.parse(await readFile(arquivoPreferencias(), 'utf8')) as Partial<PreferenciasDoAgente>;
    return {
      provedor: lido.provedor === 'ollama' ? 'ollama' : 'claude',
      modeloClaude: typeof lido.modeloClaude === 'string' && lido.modeloClaude ? lido.modeloClaude : PADRAO.modeloClaude,
      modeloOllama: typeof lido.modeloOllama === 'string' && lido.modeloOllama ? lido.modeloOllama : PADRAO.modeloOllama,
      urlOllama: typeof lido.urlOllama === 'string' && lido.urlOllama ? lido.urlOllama : PADRAO.urlOllama,
    };
  } catch {
    return { ...PADRAO };
  }
}

async function configAtual(): Promise<ConfigDoAgente> {
  return {
    ...(await lerPreferencias()),
    modelosClaude: [...MODELOS_CLAUDE],
    modelosOllama: [...MODELOS_OLLAMA],
    chave: (await lerChave())?.origem ?? 'nenhuma',
    cofreDisponivel: cofreDisponivel(),
  };
}

function urlLocalValida(url: string): boolean {
  try {
    const u = new URL(url);
    return u.protocol === 'http:' || u.protocol === 'https:';
  } catch {
    return false;
  }
}

async function criarProvedor(): Promise<Provedor> {
  const prefs = await lerPreferencias();
  if (prefs.provedor === 'ollama') return criarOllama({ modelo: prefs.modeloOllama, url: prefs.urlOllama });
  const chave = await lerChave();
  if (!chave) throw new Error('Informe a chave da API da Anthropic nas configurações do agente, ou escolha o Ollama local.');
  return criarClaude({ chave: chave.chave, modelo: prefs.modeloClaude });
}

export function registrarAgente(amb: Ambiente): void {
  const evento = (e: EventoDoChat): void => amb.enviar(CANAIS.eventoDoAgente, e);

  ipcMain.handle(CANAIS.agenteConfig, () => configAtual());

  ipcMain.handle(CANAIS.agenteConfigurar, async (_e, mudanca: unknown): Promise<ConfigDoAgente> => {
    const m = (typeof mudanca === 'object' && mudanca !== null ? mudanca : {}) as Record<string, unknown>;
    const prefs = await lerPreferencias();
    if (m.provedor === 'claude' || m.provedor === 'ollama') prefs.provedor = m.provedor;
    if (typeof m.modeloClaude === 'string' && /^claude-[a-z0-9-]+$/.test(m.modeloClaude)) prefs.modeloClaude = m.modeloClaude;
    if (typeof m.modeloOllama === 'string' && /^[\w.:/-]{1,80}$/.test(m.modeloOllama)) prefs.modeloOllama = m.modeloOllama;
    if (typeof m.urlOllama === 'string' && urlLocalValida(m.urlOllama)) prefs.urlOllama = m.urlOllama;
    await mkdir(path.dirname(arquivoPreferencias()), { recursive: true });
    await writeFile(arquivoPreferencias(), JSON.stringify(prefs, null, 2), 'utf8');
    return configAtual();
  });

  ipcMain.handle(CANAIS.agenteDefinirChave, async (_e, chave: unknown): Promise<ConfigDoAgente> => {
    const texto = typeof chave === 'string' ? chave.trim() : '';
    chaveDaSessao = null;
    await rm(arquivoChave(), { force: true });
    if (texto !== '') {
      if (cofreDisponivel()) {
        await mkdir(path.dirname(arquivoChave()), { recursive: true });
        await writeFile(arquivoChave(), safeStorage.encryptString(texto), { mode: 0o600 });
      } else {
        chaveDaSessao = texto;
      }
    }
    return configAtual();
  });

  ipcMain.handle(CANAIS.agentePlano, async (): Promise<EstadoDoPlano> => {
    const p = amb.projeto();
    if (!p) return { plano: null, aprovado: false };
    const config = await lerConfig(p.dir);
    return { plano: config.plano, aprovado: config.planoAprovado };
  });

  ipcMain.handle(CANAIS.agenteAprovarPlano, async (): Promise<Resposta<null>> => {
    try {
      const p = amb.projeto();
      if (!p) throw new Error('Nenhum projeto aberto.');
      await aprovarPlano(p.dir);
      return { ok: true, valor: null };
    } catch (e) {
      return { ok: false, erro: e instanceof Error ? e.message : String(e) };
    }
  });

  ipcMain.handle(CANAIS.agenteNovaConversa, () => {
    if (!emCurso) conversas = new Map();
  });

  ipcMain.handle(CANAIS.agenteCancelar, () => {
    emCurso?.abort();
    // quem espera resposta da pessoa tambem e liberado
    for (const responder of perguntasAbertas.values()) responder('Parar aqui');
    perguntasAbertas.clear();
  });

  ipcMain.handle(CANAIS.agenteResponder, (_e, id: unknown, resposta: unknown) => {
    if (typeof id !== 'number' || typeof resposta !== 'string') return;
    perguntasAbertas.get(id)?.(resposta.trim() || 'Sem resposta.');
    perguntasAbertas.delete(id);
  });

  ipcMain.handle(CANAIS.agenteEnviar, async (_e, modo: unknown, texto: unknown): Promise<Resposta<FimDoAgente>> => {
    const p = amb.projeto();
    try {
      if (!p) throw new Error('Abra ou crie um projeto antes de falar com o agente.');
      if (!MODOS.includes(modo as ModoEscolhido) || typeof texto !== 'string' || texto.trim() === '') throw new Error('Pedido inválido.');
      if (emCurso) throw new Error('O agente ainda está trabalhando no pedido anterior.');
      if (amb.ocupado()) throw new Error('Espere o build ou o programa em execução terminar.');
      const provedor = await criarProvedor();
      if (dirDasConversas !== p.dir) {
        conversas = new Map();
        dirDasConversas = p.dir;
      }
      const escolhido = modo as ModoEscolhido;
      const controle = new AbortController();
      emCurso = controle;
      amb.enviarLinha({ origem: 'ide', texto: `Agente (${provedor.nome}, ${provedor.modelo}) trabalhando no modo ${escolhido}…` });

      const resultado = await executarAgente({
        modo: escolhido,
        texto: texto.trim(),
        historico: conversas.get(escolhido) ?? [],
        provedor,
        dir: p.dir,
        lpi: p.lpi,
        toolchain: await amb.toolchain(),
        sinal: controle.signal,
        aoEvento: evento,
        aoReceberLinhaDoBuild: (linha) => amb.enviarLinha({ origem: 'build', texto: linha, erro: /\b(Error|Fatal):/.test(linha) }),
        perguntar: (pergunta, opcoes) =>
          new Promise<string>((responder) => {
            const id = ++sequenciaDePerguntas;
            perguntasAbertas.set(id, responder);
            evento({ tipo: 'pergunta', id, pergunta, opcoes });
          }),
      });

      // a conversa so e guardada se o projeto ainda e o mesmo
      if (amb.projeto()?.dir === p.dir && dirDasConversas === p.dir) conversas.set(escolhido, resultado.historico);
      const exe = executavelDoLpi(p.lpi);
      if (exe && existsSync(exe)) amb.aoGerarExecutavel(exe);
      amb.enviarLinha({ origem: 'ide', texto: `Agente terminou: ${resultado.situacao}.`, erro: resultado.situacao === 'erro' });
      return { ok: true, valor: { situacao: resultado.situacao, erro: resultado.erro, entrega: resultado.entrega, uso: resultado.uso } };
    } catch (e) {
      return { ok: false, erro: e instanceof Error ? e.message : String(e) };
    } finally {
      emCurso = null;
    }
  });
}
