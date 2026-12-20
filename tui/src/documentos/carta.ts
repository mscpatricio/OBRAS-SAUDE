/**
 * Carta de Encaminhamento e Passaporte de Comunicação (Seções 5 e 7).
 * Modelos fixos (sem IA generativa), em HTML para imprimir ou salvar em PDF.
 */
import type { Crianca, Sessao, RegistroAlerta } from "../armazenamento/repositorio.js";
import type { Plano } from "../clinica/plano.js";
import type { Decisao } from "../clinica/decisao.js";
import { REGRAS } from "../clinica/versao.js";

const esc = (s: string) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!);

const AVISO =
  "Documento gerado pelo TUÍ, uma inteligência artificial. Não é laudo nem diagnóstico e não foi feito por profissional de saúde. " +
  "Resume observações feitas em casa, por celular, para ajudar o serviço de saúde que receber o jovem.";

const NOMES_DECISAO: Record<Decisao["tipo"], string> = {
  avancar: "avançar para o próximo alvo",
  manter: "manter o plano",
  mudar_estrategia: "mudar a estratégia",
  encerrar_com_manutencao: "metas alcançadas; seguir com manutenção",
  encaminhar: "encaminhar para atendimento presencial",
};

const PORTAS_DE_ENTRADA = [
  "Unidade Básica de Saúde (UBS) ou equipe de Saúde da Família: porta de entrada do SUS, faz o pedido de exames e encaminhamentos.",
  "CER — Centro Especializado em Reabilitação: atende fala, audição e desenvolvimento, por encaminhamento da UBS.",
  "Telessaúde: a UBS pode pedir apoio a especialistas a distância.",
];

function idade(nascimento: string, hoje = new Date()): string {
  const [a, m] = nascimento.split("-").map(Number);
  const meses = (hoje.getFullYear() - (a ?? 0)) * 12 + (hoje.getMonth() + 1 - (m ?? 1));
  const anos = Math.floor(meses / 12);
  const resto = meses % 12;
  return anos > 0 ? `${anos} ano${anos > 1 ? "s" : ""}${resto ? ` e ${resto} ${resto > 1 ? "meses" : "mês"}` : ""}` : `${meses} meses`;
}

const ESTILO = `
  :root { color-scheme: light; }
  body { font: 1rem/1.5 system-ui, sans-serif; max-width: 42rem; margin: 2rem auto; padding: 0 1rem; color: #1d2424; }
  h1 { font-size: 1.5rem; line-height: 1.2; margin: 0 0 .25rem; }
  h2 { font-size: 1.125rem; line-height: 1.3; margin: 1.75rem 0 .5rem; }
  .aviso { border-inline-start: 4px solid #a86a00; padding: .5rem .75rem; background: #fff7e6; }
  li { margin: .25rem 0; }
  footer { margin-top: 2rem; font-size: .875rem; color: #4a5555; }
  @media print { body { margin: 0; } }
`;

export interface DadosCarta {
  crianca: Crianca;
  alertas: RegistroAlerta[];
  decisao?: Decisao;
  plano?: Plano;
  sessoes: Sessao[];
  hoje?: Date;
}

export function cartaDeEncaminhamento(d: DadosCarta): string {
  const hoje = d.hoje ?? new Date();
  const data = new Intl.DateTimeFormat("pt-BR", { dateStyle: "long" }).format(hoje);
  const motivos = [
    ...d.alertas.map((a) => `${a.evidencia} (encaminhar para: ${a.encaminharPara.join("; ")})`),
    ...(d.decisao?.tipo === "encaminhar" ? d.decisao.justificativa : []),
  ];
  const feitas = d.sessoes.filter((s) => s.estado === "encerrada");
  return `<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Carta de Encaminhamento — ${esc(d.crianca.apelido)}</title>
<style>${ESTILO}</style></head><body>
<h1>Carta de Encaminhamento</h1>
<p>${esc(data)}</p>
<p class="aviso">${esc(AVISO)}</p>
<h2>Jovem</h2>
<p>${esc(d.crianca.apelido)}, ${esc(idade(d.crianca.nascimento, hoje))}. Línguas da casa: ${esc(d.crianca.linguasDaCasa.join(", ") || "português")}.</p>
<h2>Por que estamos pedindo atendimento</h2>
<ul>${motivos.map((m) => `<li>${esc(m)}</li>`).join("") || "<li>Pedido da família.</li>"}</ul>
<h2>O que já foi feito em casa</h2>
<p>${feitas.length} consulta${feitas.length === 1 ? "" : "s"} diária${feitas.length === 1 ? "" : "s"} de estimulação com o TUÍ, com um adulto presente.</p>
${d.plano ? `<p>Abordagem em uso: ${esc(d.plano.abordagem.replace(/_/g, " "))}. Alvos: ${esc(d.plano.alvos.map((a) => a.descricao).join("; "))}.</p>` : ""}
<h2>Onde procurar</h2>
<ul>${PORTAS_DE_ENTRADA.map((p) => `<li>${esc(p)}</li>`).join("")}</ul>
<p>Enquanto a família espera, o TUÍ continua só com estimulação segura, dentro dos limites deste encaminhamento.</p>
<footer>Regras clínicas versão ${esc(REGRAS.versao)}. O Passaporte de Comunicação vai anexado.</footer>
</body></html>`;
}

export function passaporte(d: DadosCarta & { mapaResumo?: string }): string {
  const hoje = d.hoje ?? new Date();
  const feitas = d.sessoes.filter((s) => s.estado === "encerrada");
  return `<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Passaporte de Comunicação — ${esc(d.crianca.apelido)}</title>
<style>${ESTILO}</style></head><body>
<h1>Passaporte de Comunicação</h1>
<p>${esc(d.crianca.apelido)}, ${esc(idade(d.crianca.nascimento, hoje))}</p>
<p class="aviso">${esc(AVISO)}</p>
<h2>Perfil de comunicação</h2>
<p>${esc(d.mapaResumo ?? "Avaliação em andamento.")}</p>
<h2>Plano</h2>
${d.plano ? `<ul>${d.plano.alvos.map((a) => `<li>${esc(a.descricao)} — motivo: ${esc(a.motivo)}</li>`).join("")}</ul>` : "<p>Sem plano ainda.</p>"}
${d.decisao ? `<h2>Última reavaliação${d.decisao.ciclo ? ` (ciclo ${d.decisao.ciclo})` : ""}</h2>
<p>Decisão: ${esc(NOMES_DECISAO[d.decisao.tipo])}. Adesão no ciclo: ${Math.round(d.decisao.adesao * 100)}%.</p>
<ul>${d.decisao.justificativa.map((j) => `<li>${esc(j)}</li>`).join("")}</ul>` : ""}
<h2>Histórico</h2>
<p>${feitas.length} consultas concluídas. Última: ${esc(feitas[feitas.length - 1]?.data ?? "—")}.</p>
<ul>${feitas.slice(-10).map((s) => `<li>${esc(s.data)}: ${s.minutosAtivos} min${s.resumo ? ` — ${esc(s.resumo)}` : ""}</li>`).join("")}</ul>
<h2>Sinais de atenção registrados</h2>
<ul>${d.alertas.map((a) => `<li>${esc(a.em.slice(0, 10))}: ${esc(a.evidencia)}</li>`).join("") || "<li>Nenhum.</li>"}</ul>
<footer>Regras clínicas versão ${esc(REGRAS.versao)}.</footer>
</body></html>`;
}
