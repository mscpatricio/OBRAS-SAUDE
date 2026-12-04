// Contrato entre o renderer e o processo principal. O renderer nunca toca em disco ou rede:
// tudo passa por estas chamadas, expostas pelo preload em window.delphia.

import type { DescricaoModelo, MensagemCompilador, OrigemToolchain } from '@delphia/build';

import type { Declaracao } from '@delphia/pascal-parser';

export type { DescricaoModelo, MensagemCompilador };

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

export type Resposta<T> = { ok: true; valor: T } | { ok: false; erro: string };

export interface ApiDelphia {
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
  linha: 'console:linha',
  programaEncerrado: 'programa:encerrado',
} as const;
