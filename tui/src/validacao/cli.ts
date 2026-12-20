/**
 * Relatório de validação a partir de CSV.
 *
 *   npx tsx src/validacao/cli.ts v0 transcricoes.csv   # id,alvo,especialista,sistema,confianca[,falar]
 *   npx tsx src/validacao/cli.ts v1 encaminhamentos.csv # id,ia,presencial
 *   npx tsx src/validacao/cli.ts v2 sessoes.csv         # ver src/validacao/usabilidade.ts
 *   (acrescente --json para a saída em JSON)
 *
 * Os dados ficam na máquina: nada é enviado para fora.
 */
import { readFileSync } from "node:fs";
import { avaliarV0, avaliarV1, linhasV0, linhasV1, METAS_PADRAO } from "./concordancia.js";
import { avaliarV2, linhasV2, METAS_V2, type Taxa } from "./usabilidade.js";

const [tipo, arquivo, ...resto] = process.argv.slice(2);
const json = resto.includes("--json");
const pct = (x: number) => (Number.isNaN(x) ? "—" : `${(x * 100).toFixed(1)}%`);
const num = (x: number) => (Number.isNaN(x) ? "—" : x.toFixed(3));
const ok = (b: boolean) => (b ? "atinge" : "NÃO atinge");

if (!arquivo || (tipo !== "v0" && tipo !== "v1" && tipo !== "v2")) {
  console.error("uso: tsx src/validacao/cli.ts v0|v1|v2 arquivo.csv [--json]");
  process.exit(2);
}
const csv = readFileSync(arquivo, "utf8");

if (tipo === "v0") {
  const r = avaliarV0(linhasV0(csv));
  if (json) console.log(JSON.stringify(r, null, 2));
  else {
    console.log(`V0 — o ouvido clínico ouve certo? (${r.palavras} palavras)`);
    console.log(`  "Não sei" (abaixo do limiar): ${pct(r.taxaNaoSei)} — ${r.julgadas} palavras julgadas, ${r.consoantesJulgadas} consoantes`);
    console.log(`  Concordância por consoante: ${pct(r.concordancia)}; kappa ${num(r.kappa)} (meta ≥ ${METAS_PADRAO.kappaMinimo}: ${ok(r.metas.kappa)})`);
    console.log(`  Mesmo som produzido: ${pct(r.mesmoSom)}`);
    console.log(`  Calibração (ECE): ${num(r.ece)} (meta ≤ ${METAS_PADRAO.eceMaximo}: ${ok(r.metas.ece)})`);
    console.log(`  Palavra inteira certa: ${pct(r.acertoAcimaDoLimiar)} acima do limiar; ${pct(r.acertoAbaixoDoLimiar)} abaixo`);
    console.log(`  IA disse "adequado" e o especialista não: ${r.falsosAdequados} consoantes`);
    console.log("  Matriz (linhas: especialista; colunas: IA):");
    console.log(`    ${"".padEnd(12)} ${["adeq", "dist", "omit", "subst"].map((c) => c.padStart(6)).join("")}`);
    for (const [a, linha] of Object.entries(r.matriz)) console.log(`    ${a.padEnd(12)} ${Object.values(linha).map((v) => String(v).padStart(6)).join("")}`);
    console.log("  Metas provisórias: o protocolo aprovado no CEP define as metas finais.");
  }
} else if (tipo === "v2") {
  const r = avaliarV2(linhasV2(csv));
  const t = (x: Taxa) => `${pct(x.p)} (${x.k} de ${x.n}; IC 95% ${pct(x.ic[0])}–${pct(x.ic[1])})`;
  if (json) console.log(JSON.stringify(r, null, 2));
  else {
    console.log(`V2 — a família consegue usar? (${r.sessoes} sessões, ${r.participantes} famílias)`);
    console.log(`  Concluídas sem ajuda: ${t(r.semAjuda)} — meta: limite inferior ≥ ${pct(METAS_V2.semAjudaMinimaIC)}: ${ok(r.metas.semAjuda)}`);
    console.log(`  Concluídas com ou sem ajuda: ${t(r.concluidas)}`);
    console.log(`  Famílias que fizeram tudo sem ajuda: ${t(r.participantesSempreSemAjuda)}`);
    console.log(`  Receitas explicadas corretamente: ${t(r.compreensao.taxa)} — ${r.compreensao.parcial} em parte, ${r.compreensao.nao} não — meta ≥ ${pct(METAS_V2.compreensaoMinima)}: ${ok(r.metas.compreensao)}`);
    console.log(`  Sessões com erro crítico: ${t(r.sessoesComErroCritico)}`);
    if (r.sus) console.log(`  Escala de usabilidade (SUS): média ${r.sus.media.toFixed(1)} em ${r.sus.respondentes} respostas`);
    console.log("  Por tarefa (sem ajuda · mediana de minutos):");
    for (const [tarefa, v] of Object.entries(r.porTarefa)) {
      console.log(`    ${tarefa.padEnd(14)} ${pct(v.semAjuda.p).padStart(7)} de ${String(v.semAjuda.n).padStart(3)} · ${Number.isNaN(v.minutosMediana) ? "—" : v.minutosMediana.toFixed(1)} min`);
    }
    console.log(`  Equidade (nenhum subgrupo mais de ${Math.round(METAS_V2.distanciaMaximaSubgrupo * 100)} pontos abaixo do total): ${ok(r.metas.equidade)}`);
    for (const g of r.subgrupos) {
      console.log(`    ${(g.dimensao + ": " + g.grupo).padEnd(52)} ${pct(g.semAjuda.p).padStart(7)} de ${String(g.semAjuda.n).padStart(3)}${g.abaixoDoTotal ? "  ← abaixo" : ""}`);
    }
    console.log("  Os intervalos por sessão tratam sessões como independentes; a linha por família não depende disso.");
    console.log("  Metas provisórias: o protocolo aprovado no CEP define as metas finais.");
  }
} else {
  const r = avaliarV1(linhasV1(csv));
  if (json) console.log(JSON.stringify(r, null, 2));
  else {
    console.log(`V1 — a avaliação autônoma encaminha quem precisa? (${r.n} jovens)`);
    console.log(`  Sensibilidade: ${pct(r.sensibilidade)} (IC 95% ${pct(r.sensibilidadeIC[0])}–${pct(r.sensibilidadeIC[1])}; meta: limite inferior ≥ ${pct(METAS_PADRAO.sensibilidadeMinimaIC)}: ${ok(r.meta)})`);
    console.log(`  Especificidade: ${pct(r.especificidade)} (IC 95% ${pct(r.especificidadeIC[0])}–${pct(r.especificidadeIC[1])})`);
    console.log(`  VPP ${pct(r.vpp)} · VPN ${pct(r.vpn)}`);
    console.log(`  Deixados passar (revisar um por um): ${r.falsosNegativos.join(", ") || "nenhum"}`);
  }
}
