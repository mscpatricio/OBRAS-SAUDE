/**
 * Direitos do titular (LGPD art. 18) para a família e o jovem:
 * ver e levar uma cópia, desligar permissões opcionais, apagar tudo.
 * Rascunho técnico: o texto final passa pelo advogado (Seção 9).
 */
import type { Repositorio, TipoConsentimento } from "../armazenamento/repositorio.js";

/** Permissões opcionais: desligar não impede as consultas. */
export const PERMISSOES_OPCIONAIS: ReadonlyArray<{ tipo: TipoConsentimento; nome: string; efeito: string }> = [
  { tipo: "camera_na_consulta", nome: "Câmera nas consultas", efeito: "O Tuí deixa de usar a câmera e segue só com a voz e a boca desenhada." },
  { tipo: "guardar_trechos_de_video", nome: "Guardar trechos de vídeo", efeito: "Nenhum trecho de vídeo é guardado." },
  { tipo: "corpus_de_pesquisa", nome: "Usar os dados em pesquisa", efeito: "Os dados de vocês deixam de entrar em estudos daqui para a frente." },
];

export function situacao(repo: Repositorio, criancaId: string) {
  const c = repo.crianca(criancaId);
  if (!c) return undefined;
  return {
    apelido: c.apelido,
    permissoes: PERMISSOES_OPCIONAIS.map((p) => ({ tipo: p.tipo, nome: p.nome, efeito: p.efeito, ligada: repo.temConsentimento(criancaId, p.tipo) })),
  };
}

const SOBRE =
  "Esta é a cópia de tudo o que o Tuí guarda sobre o jovem: cadastro, adultos, consentimentos, avaliação, planos, " +
  "consultas, tentativas, tarefas, alertas e registros de uso. O Tuí não guarda áudio nem vídeo. " +
  "Vocês podem pedir para corrigir ou apagar estes dados a qualquer momento, no próprio aplicativo.";

export function pacoteDeExportacao(repo: Repositorio, criancaId: string, agora = new Date()) {
  const dados = repo.exportarDadosDoJovem(criancaId);
  if (!dados) return undefined;
  repo.auditar({ criancaId, tipo: "dados_exportados", detalhe: {} });
  const data = agora.toISOString().slice(0, 10);
  const nomeSeguro = dados.crianca.apelido.normalize("NFD").replace(/[^\w]+/g, "-").replace(/^-|-$/g, "").toLowerCase() || "jovem";
  return {
    arquivo: `tui-dados-${nomeSeguro}-${data}.json`,
    conteudo: JSON.stringify({ sobre: SOBRE, geradoEm: agora.toISOString(), ...dados }, null, 2),
  };
}

export function revogarOpcional(repo: Repositorio, criancaId: string, tipo: string): string {
  const p = PERMISSOES_OPCIONAIS.find((x) => x.tipo === tipo);
  if (!p) return "Essa permissão não pode ser desligada por aqui.";
  return repo.revogarConsentimento(criancaId, p.tipo) ? `Pronto. ${p.efeito}` : "Essa permissão já estava desligada.";
}

export function apagarTudo(repo: Repositorio, criancaId: string): string {
  const c = repo.crianca(criancaId);
  if (!c) return "Não encontrei esse cadastro. Talvez ele já tenha sido apagado.";
  repo.eliminarDadosDoJovem(criancaId);
  return `Pronto. Apaguei tudo sobre ${c.apelido}. Os documentos que vocês já baixaram continuam com vocês.`;
}
