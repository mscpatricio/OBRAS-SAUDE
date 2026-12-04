// Contrato entre o renderer e o processo principal. O renderer nunca toca em disco ou rede:
// tudo passa por estas chamadas, expostas pelo preload em window.pascalina.

import type { DescricaoModelo, MensagemCompilador, OrigemToolchain } from '@pascalina/build';

import type { Declaracao } from '@pascalina/pascal-parser';
import type { EventoAgente, ModoEscolhido, Plano, Situacao } from '@pascalina/agent';

export type { DescricaoModelo, MensagemCompilador, EventoAgente, Plano, Situacao };

/** Declaracao encontrada em um arquivo do projeto. */
export interface LocalDeclaracao extends Declaracao {
  arquivo: string;
}

export interface EstadoToolchain {
  encontrada: boolean;
  origem: OrigemToolchain | null;
  lazbuild: string | null;
  versaoFpc: string | null;
  versaoLazarus: string | null;
}

export interface ProjetoAberto {
  nome: string;
  dir: string;
  /** Arquivos do projeto, relativos a pasta dele. */
  arquivos: string[];
}

export interface ResumoBuild {
  ok: boolean;
  cancelado: boolean;
  duracaoMs: number;
  /** Erros de origem (com arquivo e linha); as linhas-resumo do lazbuild nao entram na conta. */
  totalErros: number;
  mensagens: MensagemCompilador[];
  /** Nome do executavel gerado, relativo a pasta do projeto. */
  executavel: string | null;
}

export type OrigemLinha = 'ide' | 'build' | 'programa';

export interface LinhaConsole {
  origem: OrigemLinha;
  texto: string;
  /** Linha de erro (stderr do programa ou erro do compilador). */
  erro?: boolean;
}

// ---------- agente ----------

/** Modos que a pessoa escolhe no chat; o Corretor entra sozinho quando o build falha. */
export type ModoAgente = ModoEscolhido;
export type NomeProvedor = 'claude' | 'ollama';

/** Configuracao do agente como o renderer a ve: a chave em si nunca sai do processo principal. */
export interface ConfigDoAgente {
  provedor: NomeProvedor;
  modeloClaude: string;
  modeloOllama: string;
  urlOllama: string;
  modelosClaude: string[];
  modelosOllama: string[];
  /** 'guardada' = cifrada pelo sistema operacional; 'sessao' = so na memoria ate fechar a IDE; 'ambiente' = variavel ANTHROPIC_API_KEY. */
  chave: 'guardada' | 'sessao' | 'ambiente' | 'nenhuma';
  /** false quando o sistema nao oferece cofre de senhas: a chave vale so ate fechar a IDE. */
  cofreDisponivel: boolean;
}

export interface EstadoDoPlano {
  plano: Plano | null;
  aprovado: boolean;
}

/** O que o processo principal conta ao chat enquanto o agente trabalha. */
export type EventoDoChat = EventoAgente | { tipo: 'pergunta'; id: number; pergunta: string; opcoes: string[] };

export interface FimDoAgente {
  situacao: Situacao;
  erro?: string;
  entrega: { executavel: string; leiame: string } | null;
  /** Tokens de entrada e de saida gastos neste pedido. */
  uso: { entrada: number; saida: number };
}

export type Resposta<T> = { ok: true; valor: T } | { ok: false; erro: string };

export interface ApiPascalina {
  verificarToolchain(): Promise<EstadoToolchain>;
  escolherToolchain(): Promise<EstadoToolchain | null>;
  listarModelos(): Promise<DescricaoModelo[]>;
  pastaDeProjetos(): Promise<string>;
  novoProjeto(modelo: string, nome: string): Promise<Resposta<ProjetoAberto>>;
  abrirProjeto(): Promise<Resposta<ProjetoAberto> | null>;
  fecharProjeto(): Promise<void>;
  lerArquivo(relativo: string): Promise<Resposta<string>>;
  gravarArquivo(relativo: string, conteudo: string): Promise<Resposta<null>>;
  procurarDeclaracao(identificador: string): Promise<LocalDeclaracao[]>;
  compilar(reconstruir: boolean): Promise<Resposta<ResumoBuild>>;
  cancelarBuild(): Promise<void>;
  executar(): Promise<Resposta<null>>;
  pararPrograma(): Promise<void>;
  mostrarPasta(): Promise<void>;
  /** Relista os arquivos do projeto aberto (o agente cria units). */
  atualizarProjeto(): Promise<ProjetoAberto | null>;
  agenteConfig(): Promise<ConfigDoAgente>;
  agenteConfigurar(mudanca: Partial<Pick<ConfigDoAgente, 'provedor' | 'modeloClaude' | 'modeloOllama' | 'urlOllama'>>): Promise<ConfigDoAgente>;
  /** Guarda a chave da API da Anthropic; texto vazio apaga a chave guardada. */
  agenteDefinirChave(chave: string): Promise<ConfigDoAgente>;
  agentePlano(): Promise<EstadoDoPlano>;
  agenteAprovarPlano(): Promise<Resposta<null>>;
  /** Envia o pedido da pessoa; a resposta chega quando o agente termina. O andamento vem por aoEventoDoAgente. */
  agenteEnviar(modo: ModoAgente, texto: string): Promise<Resposta<FimDoAgente>>;
  agenteCancelar(): Promise<void>;
  agenteResponder(id: number, resposta: string): Promise<void>;
  /** Esquece a conversa do modo (ou de todos) e comeca outra. */
  agenteNovaConversa(): Promise<void>;
  aoEventoDoAgente(ouvinte: (evento: EventoDoChat) => void): () => void;
  aoReceberLinha(ouvinte: (linha: LinhaConsole) => void): () => void;
  aoEncerrarPrograma(ouvinte: (codigoSaida: number | null) => void): () => void;
}

export const CANAIS = {
  verificarToolchain: 'toolchain:verificar',
  escolherToolchain: 'toolchain:escolher',
  listarModelos: 'modelos:listar',
  pastaDeProjetos: 'projeto:pasta-padrao',
  novoProjeto: 'projeto:novo',
  abrirProjeto: 'projeto:abrir',
  fecharProjeto: 'projeto:fechar',
  lerArquivo: 'projeto:ler',
  gravarArquivo: 'projeto:gravar',
  procurarDeclaracao: 'projeto:declaracao',
  compilar: 'projeto:compilar',
  cancelarBuild: 'projeto:cancelar-build',
  executar: 'projeto:executar',
  pararPrograma: 'projeto:parar',
  mostrarPasta: 'projeto:mostrar-pasta',
  atualizarProjeto: 'projeto:atualizar',
  agenteConfig: 'agente:config',
  agenteConfigurar: 'agente:configurar',
  agenteDefinirChave: 'agente:chave',
  agentePlano: 'agente:plano',
  agenteAprovarPlano: 'agente:aprovar-plano',
  agenteEnviar: 'agente:enviar',
  agenteCancelar: 'agente:cancelar',
  agenteResponder: 'agente:responder',
  agenteNovaConversa: 'agente:nova-conversa',
  eventoDoAgente: 'agente:evento',
  linha: 'console:linha',
  programaEncerrado: 'programa:encerrado',
} as const;
