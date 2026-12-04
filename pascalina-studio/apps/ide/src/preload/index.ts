import { contextBridge, ipcRenderer, type IpcRendererEvent } from 'electron';
import { CANAIS, type ApiPascalina, type EventoDoChat, type LinhaConsole } from '../comum/api';

// Ponte IPC: unica superficie que o renderer enxerga do processo principal.
const api: ApiPascalina = {
  verificarToolchain: () => ipcRenderer.invoke(CANAIS.verificarToolchain),
  escolherToolchain: () => ipcRenderer.invoke(CANAIS.escolherToolchain),
  listarModelos: () => ipcRenderer.invoke(CANAIS.listarModelos),
  pastaDeProjetos: () => ipcRenderer.invoke(CANAIS.pastaDeProjetos),
  novoProjeto: (modelo, nome) => ipcRenderer.invoke(CANAIS.novoProjeto, modelo, nome),
  abrirProjeto: () => ipcRenderer.invoke(CANAIS.abrirProjeto),
  fecharProjeto: () => ipcRenderer.invoke(CANAIS.fecharProjeto),
  lerArquivo: (relativo) => ipcRenderer.invoke(CANAIS.lerArquivo, relativo),
  gravarArquivo: (relativo, conteudo) => ipcRenderer.invoke(CANAIS.gravarArquivo, relativo, conteudo),
  procurarDeclaracao: (identificador) => ipcRenderer.invoke(CANAIS.procurarDeclaracao, identificador),
  compilar: (reconstruir) => ipcRenderer.invoke(CANAIS.compilar, reconstruir),
  cancelarBuild: () => ipcRenderer.invoke(CANAIS.cancelarBuild),
  executar: () => ipcRenderer.invoke(CANAIS.executar),
  pararPrograma: () => ipcRenderer.invoke(CANAIS.pararPrograma),
  mostrarPasta: () => ipcRenderer.invoke(CANAIS.mostrarPasta),
  atualizarProjeto: () => ipcRenderer.invoke(CANAIS.atualizarProjeto),
  agenteConfig: () => ipcRenderer.invoke(CANAIS.agenteConfig),
  agenteConfigurar: (mudanca) => ipcRenderer.invoke(CANAIS.agenteConfigurar, mudanca),
  agenteDefinirChave: (chave) => ipcRenderer.invoke(CANAIS.agenteDefinirChave, chave),
  agentePlano: () => ipcRenderer.invoke(CANAIS.agentePlano),
  agenteAprovarPlano: () => ipcRenderer.invoke(CANAIS.agenteAprovarPlano),
  agenteEnviar: (modo, texto) => ipcRenderer.invoke(CANAIS.agenteEnviar, modo, texto),
  agenteCancelar: () => ipcRenderer.invoke(CANAIS.agenteCancelar),
  agenteResponder: (id, resposta) => ipcRenderer.invoke(CANAIS.agenteResponder, id, resposta),
  agenteNovaConversa: () => ipcRenderer.invoke(CANAIS.agenteNovaConversa),
  aoEventoDoAgente: (ouvinte) => {
    const tratar = (_e: IpcRendererEvent, evento: EventoDoChat): void => ouvinte(evento);
    ipcRenderer.on(CANAIS.eventoDoAgente, tratar);
    return () => ipcRenderer.removeListener(CANAIS.eventoDoAgente, tratar);
  },
  aoReceberLinha: (ouvinte) => {
    const tratar = (_e: IpcRendererEvent, linha: LinhaConsole): void => ouvinte(linha);
    ipcRenderer.on(CANAIS.linha, tratar);
    return () => ipcRenderer.removeListener(CANAIS.linha, tratar);
  },
  aoEncerrarPrograma: (ouvinte) => {
    const tratar = (_e: IpcRendererEvent, codigo: number | null): void => ouvinte(codigo);
    ipcRenderer.on(CANAIS.programaEncerrado, tratar);
    return () => ipcRenderer.removeListener(CANAIS.programaEncerrado, tratar);
  },
};

contextBridge.exposeInMainWorld('pascalina', api);
