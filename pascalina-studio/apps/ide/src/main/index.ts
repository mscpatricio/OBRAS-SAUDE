import { app, BrowserWindow, dialog, ipcMain, shell } from 'electron';
import { existsSync } from 'node:fs';
import { mkdir, readdir, readFile, rename, stat, writeFile } from 'node:fs/promises';
import path from 'node:path';
import {
  errosDeOrigem,
  compilar,
  criarProjetoDeModelo,
  executar,
  listarModelos,
  localizarToolchain,
  type Execucao,
  type Toolchain,
} from '@pascalina/build';
import { encontrarDeclaracoes } from '@pascalina/pascal-parser';
import { agenteTrabalhando, registrarAgente, reiniciarAgente } from './agente';
import { CANAIS, type EstadoToolchain, type LinhaConsole, type LocalDeclaracao, type ProjetoAberto, type Resposta, type ResumoBuild } from '../comum/api';

interface Projeto {
  nome: string;
  dir: string;
  lpi: string;
}

interface Preferencias {
  /** Pasta do Lazarus apontada pela pessoa; null usa a embarcada ou a do sistema. */
  dirLazarus: string | null;
}

let janela: BrowserWindow | null = null;
let toolchain: Toolchain | null = null;
let projeto: Projeto | null = null;
let ultimoExecutavel: string | null = null;
let buildEmCurso: AbortController | null = null;
let programa: Execucao | null = null;

// ---------- caminhos ----------

/** Raiz dos recursos: o repositorio em desenvolvimento, resources/ no aplicativo instalado. */
function dirRecursos(...partes: string[]): string {
  const raiz = app.isPackaged ? process.resourcesPath : path.resolve(app.getAppPath(), '../..');
  return path.join(raiz, ...partes);
}

const dirModelos = (): string => dirRecursos('templates');
const dirToolchainEmbarcada = (): string =>
  app.isPackaged ? dirRecursos('toolchain') : dirRecursos('resources', 'toolchain');
const dirProjetos = (): string =>
  process.env.PASCALINA_DIR_PROJETOS ?? path.join(app.getPath('documents'), 'PASCALINA');
const arquivoPreferencias = (): string => path.join(app.getPath('userData'), 'preferencias.json');

// ---------- preferencias e toolchain ----------

async function lerPreferencias(): Promise<Preferencias> {
  try {
    return { dirLazarus: null, ...JSON.parse(await readFile(arquivoPreferencias(), 'utf8')) };
  } catch {
    return { dirLazarus: null };
  }
}

async function gravarPreferencias(p: Preferencias): Promise<void> {
  await mkdir(path.dirname(arquivoPreferencias()), { recursive: true });
  await writeFile(arquivoPreferencias(), JSON.stringify(p, null, 2), 'utf8');
}

async function verificarToolchain(): Promise<EstadoToolchain> {
  const prefs = await lerPreferencias();
  toolchain = await localizarToolchain({
    dirConfigurado: prefs.dirLazarus,
    dirEmbarcado: dirToolchainEmbarcada(),
    dirConfigLazarus: path.join(app.getPath('userData'), 'lazarus-config'),
  });
  return {
    encontrada: toolchain !== null,
    origem: toolchain?.origem ?? null,
    lazbuild: toolchain?.lazbuild ?? null,
    versaoFpc: toolchain?.versaoFpc ?? null,
    versaoLazarus: toolchain?.versaoLazarus ?? null,
  };
}

// ---------- projeto ----------

const EXTENSOES = new Set(['.lpi', '.lpr', '.pas', '.pp', '.lfm', '.inc', '.json', '.txt', '.md', '.sql']);
const FONTES_PASCAL = new Set(['.pas', '.pp', '.lpr', '.inc']);
const PASTAS_IGNORADAS = new Set(['lib', 'bin', 'dist', 'backup', 'node_modules']);

async function listarArquivos(dir: string, prefixo = '', nivel = 0): Promise<string[]> {
  const itens = await readdir(dir, { withFileTypes: true });
  const arquivos: string[] = [];
  for (const item of itens) {
    if (item.name.startsWith('.')) continue;
    const rel = prefixo ? `${prefixo}/${item.name}` : item.name;
    if (item.isDirectory()) {
      if (nivel < 3 && !PASTAS_IGNORADAS.has(item.name)) {
        arquivos.push(...(await listarArquivos(path.join(dir, item.name), rel, nivel + 1)));
      }
    } else if (EXTENSOES.has(path.extname(item.name).toLowerCase())) {
      arquivos.push(rel);
    }
  }
  // programa e projeto primeiro, depois units em ordem alfabetica
  const peso = (a: string): number => (a.endsWith('.lpr') ? 0 : a.endsWith('.lpi') ? 1 : 2);
  return arquivos.sort((a, b) => peso(a) - peso(b) || a.localeCompare(b, 'pt-BR'));
}

async function descreverProjeto(p: Projeto): Promise<ProjetoAberto> {
  return { nome: p.nome, dir: p.dir, arquivos: await listarArquivos(p.dir) };
}

function trocarProjeto(novo: Projeto): void {
  reiniciarAgente();
  programa?.parar();
  buildEmCurso?.abort();
  projeto = novo;
  ultimoExecutavel = null;
  janela?.setTitle(`${novo.nome} — PASCALINA Studio`);
}

/** Resolve um caminho relativo dentro do projeto aberto; null se tentar sair da pasta. */
function dentroDoProjeto(relativo: string): string | null {
  if (!projeto || typeof relativo !== 'string') return null;
  const absoluto = path.resolve(projeto.dir, relativo);
  const rel = path.relative(projeto.dir, absoluto);
  if (rel === '' || rel.startsWith('..') || path.isAbsolute(rel)) return null;
  return absoluto;
}

function enviarLinha(linha: LinhaConsole): void {
  if (janela && !janela.isDestroyed()) janela.webContents.send(CANAIS.linha, linha);
}

function falha<T>(erro: unknown): Resposta<T> {
  return { ok: false, erro: erro instanceof Error ? erro.message : String(erro) };
}

// ---------- IPC ----------

function registrarIpc(): void {
  ipcMain.handle(CANAIS.verificarToolchain, () => verificarToolchain());

  ipcMain.handle(CANAIS.escolherToolchain, async (): Promise<EstadoToolchain | null> => {
    if (!janela) return null;
    const r = await dialog.showOpenDialog(janela, {
      title: 'Pasta do Lazarus (onde está o lazbuild)',
      properties: ['openDirectory'],
    });
    const dir = r.filePaths[0];
    if (r.canceled || !dir) return null;
    await gravarPreferencias({ ...(await lerPreferencias()), dirLazarus: dir });
    return verificarToolchain();
  });

  ipcMain.handle(CANAIS.listarModelos, () => listarModelos(dirModelos()));
  ipcMain.handle(CANAIS.pastaDeProjetos, () => dirProjetos());

  ipcMain.handle(CANAIS.novoProjeto, async (_e, modelo: unknown, nome: unknown): Promise<Resposta<ProjetoAberto>> => {
    try {
      if (typeof modelo !== 'string' || typeof nome !== 'string') throw new Error('Pedido inválido.');
      const modelos = await listarModelos(dirModelos());
      if (!modelos.some((m) => m.id === modelo)) throw new Error(`Modelo desconhecido: ${modelo}`);
      const criado = await criarProjetoDeModelo({
        dirModelo: path.join(dirModelos(), modelo),
        dirDestino: path.join(dirProjetos(), nome),
        nome,
      });
      trocarProjeto(criado);
      enviarLinha({ origem: 'ide', texto: `Projeto ${criado.nome} criado em ${criado.dir}` });
      return { ok: true, valor: await descreverProjeto(criado) };
    } catch (e) {
      return falha(e);
    }
  });

  ipcMain.handle(CANAIS.abrirProjeto, async (): Promise<Resposta<ProjetoAberto> | null> => {
    if (!janela) return null;
    const r = await dialog.showOpenDialog(janela, {
      title: 'Abrir projeto',
      defaultPath: existsSync(dirProjetos()) ? dirProjetos() : undefined,
      filters: [{ name: 'Projeto Lazarus', extensions: ['lpi'] }],
      properties: ['openFile'],
    });
    const lpi = r.filePaths[0];
    if (r.canceled || !lpi) return null;
    try {
      const aberto: Projeto = { nome: path.parse(lpi).name, dir: path.dirname(lpi), lpi };
      trocarProjeto(aberto);
      enviarLinha({ origem: 'ide', texto: `Projeto ${aberto.nome} aberto de ${aberto.dir}` });
      return { ok: true, valor: await descreverProjeto(aberto) };
    } catch (e) {
      return falha(e);
    }
  });

  ipcMain.handle(CANAIS.lerArquivo, async (_e, relativo: string): Promise<Resposta<string>> => {
    try {
      const caminho = dentroDoProjeto(relativo);
      if (!caminho) throw new Error('Arquivo fora do projeto.');
      if ((await stat(caminho)).size > 1024 * 1024) throw new Error('Arquivo grande demais para exibir.');
      return { ok: true, valor: await readFile(caminho, 'utf8') };
    } catch (e) {
      return falha(e);
    }
  });

  ipcMain.handle(CANAIS.fecharProjeto, () => {
    reiniciarAgente();
    programa?.parar();
    buildEmCurso?.abort();
    projeto = null;
    ultimoExecutavel = null;
    janela?.setTitle('PASCALINA Studio');
  });

  ipcMain.handle(CANAIS.gravarArquivo, async (_e, relativo: string, conteudo: unknown): Promise<Resposta<null>> => {
    try {
      const caminho = dentroDoProjeto(relativo);
      if (!caminho || typeof conteudo !== 'string') throw new Error('Arquivo fora do projeto.');
      if (!EXTENSOES.has(path.extname(caminho).toLowerCase())) throw new Error('Tipo de arquivo não editável pela IDE.');
      if (!existsSync(caminho)) throw new Error('O arquivo não existe mais no disco.');
      // grava ao lado e troca, para nunca deixar a unit pela metade
      const temporario = `${caminho}.pascalina-tmp`;
      await writeFile(temporario, conteudo, 'utf8');
      await rename(temporario, caminho);
      return { ok: true, valor: null };
    } catch (e) {
      return falha(e);
    }
  });

  ipcMain.handle(CANAIS.procurarDeclaracao, async (_e, identificador: unknown): Promise<LocalDeclaracao[]> => {
    if (!projeto || typeof identificador !== 'string') return [];
    const dir = projeto.dir;
    const achados: LocalDeclaracao[] = [];
    for (const arquivo of await listarArquivos(dir)) {
      if (!FONTES_PASCAL.has(path.extname(arquivo).toLowerCase())) continue;
      try {
        const fonte = await readFile(path.join(dir, arquivo), 'utf8');
        for (const d of encontrarDeclaracoes(fonte, identificador)) achados.push({ ...d, arquivo });
      } catch {
        // arquivo sumiu entre a listagem e a leitura: segue para o proximo
      }
    }
    return achados;
  });

  ipcMain.handle(CANAIS.compilar, async (_e, reconstruir: unknown): Promise<Resposta<ResumoBuild>> => {
    try {
      if (!projeto) throw new Error('Nenhum projeto aberto.');
      if (buildEmCurso) throw new Error('Já existe um build em andamento.');
      if (agenteTrabalhando()) throw new Error('O agente está trabalhando no projeto; espere ele terminar ou cancele.');
      if (!toolchain) await verificarToolchain();
      if (!toolchain) throw new Error('Toolchain não encontrada: instale o Lazarus ou aponte a pasta dele.');
      const p = projeto;
      buildEmCurso = new AbortController();
      enviarLinha({ origem: 'ide', texto: `Compilando ${p.nome}${reconstruir === true ? ' (reconstrução completa)' : ''}…` });
      const build = await compilar(toolchain, p.lpi, {
        reconstruir: reconstruir === true,
        sinal: buildEmCurso.signal,
        aoReceberLinha: (texto) => enviarLinha({ origem: 'build', texto, erro: /\b(Error|Fatal):/.test(texto) }),
      });
      ultimoExecutavel = build.executavel;
      const erros = errosDeOrigem(build.mensagens).length;
      const segundos = (build.duracaoMs / 1000).toFixed(1);
      enviarLinha(
        build.ok
          ? { origem: 'ide', texto: `Executável pronto em ${segundos} s: ${build.executavel}` }
          : build.cancelado
            ? { origem: 'ide', texto: 'Build cancelado.' }
            : { origem: 'ide', erro: true, texto: `Build falhou em ${segundos} s com ${erros} erro(s).` },
      );
      return {
        ok: true,
        valor: {
          ok: build.ok,
          cancelado: build.cancelado,
          duracaoMs: build.duracaoMs,
          totalErros: erros,
          mensagens: build.mensagens,
          executavel: build.executavel ? path.relative(p.dir, build.executavel).split(path.sep).join('/') : null,
        },
      };
    } catch (e) {
      return falha(e);
    } finally {
      buildEmCurso = null;
    }
  });

  ipcMain.handle(CANAIS.cancelarBuild, () => {
    buildEmCurso?.abort();
  });

  ipcMain.handle(CANAIS.executar, (): Resposta<null> => {
    try {
      if (!projeto) throw new Error('Nenhum projeto aberto.');
      if (programa) throw new Error('O programa já está em execução.');
      if (!ultimoExecutavel || !existsSync(ultimoExecutavel)) throw new Error('Compile o projeto antes de executar.');
      enviarLinha({ origem: 'ide', texto: `Executando ${path.basename(ultimoExecutavel)}…` });
      const execucao = executar(ultimoExecutavel, {
        aoReceberSaida: (texto, canal) => enviarLinha({ origem: 'programa', texto, erro: canal === 'stderr' }),
      });
      programa = execucao;
      void execucao.resultado.then((r) => {
        if (programa === execucao) programa = null;
        enviarLinha({
          origem: 'ide',
          texto: r.interrompido ? 'Programa interrompido.' : `Programa encerrado (código ${r.codigoSaida ?? '?'}).`,
        });
        if (janela && !janela.isDestroyed()) janela.webContents.send(CANAIS.programaEncerrado, r.codigoSaida);
      });
      return { ok: true, valor: null };
    } catch (e) {
      return falha(e);
    }
  });

  ipcMain.handle(CANAIS.pararPrograma, () => {
    programa?.parar();
  });

  ipcMain.handle(CANAIS.mostrarPasta, () => {
    if (projeto) void shell.openPath(projeto.dir);
  });

  ipcMain.handle(CANAIS.atualizarProjeto, async (): Promise<ProjetoAberto | null> => (projeto ? descreverProjeto(projeto) : null));

  registrarAgente({
    projeto: () => projeto,
    toolchain: async () => {
      if (!toolchain) await verificarToolchain();
      return toolchain;
    },
    ocupado: () => buildEmCurso !== null || programa !== null,
    enviar: (canal, dado) => {
      if (janela && !janela.isDestroyed()) janela.webContents.send(canal, dado);
    },
    enviarLinha,
    aoGerarExecutavel: (caminho) => {
      ultimoExecutavel = caminho;
    },
  });
}

// ---------- janela ----------

function criarJanela(): void {
  janela = new BrowserWindow({
    width: 1280,
    height: 800,
    minWidth: 900,
    minHeight: 560,
    title: 'PASCALINA Studio',
    backgroundColor: '#14161b',
    show: false,
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, '../preload/index.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });
  janela.once('ready-to-show', () => janela?.show());
  janela.on('closed', () => {
    janela = null;
  });
  // manter o titulo definido pela IDE, nao o do HTML
  janela.on('page-title-updated', (e) => e.preventDefault());

  // o renderer nao navega nem abre janelas: links externos vao para o navegador da pessoa
  janela.webContents.setWindowOpenHandler(({ url }) => {
    if (url.startsWith('https://')) void shell.openExternal(url);
    return { action: 'deny' };
  });
  janela.webContents.on('will-navigate', (e) => e.preventDefault());

  const urlDev = process.env.ELECTRON_RENDERER_URL;
  if (!app.isPackaged && urlDev) void janela.loadURL(urlDev);
  else void janela.loadFile(path.join(__dirname, '../renderer/index.html'));
}

void app.whenReady().then(() => {
  registrarIpc();
  criarJanela();
  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) criarJanela();
  });
});

app.on('window-all-closed', () => {
  reiniciarAgente();
  programa?.parar();
  buildEmCurso?.abort();
  if (process.platform !== 'darwin') app.quit();
});
