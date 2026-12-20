/**
 * Relatório de validação a partir de CSV.
 *
 *   npx tsx src/validacao/cli.ts v0 transcricoes.csv   # id,alvo,especialista,sistema,confianca[,falar]
 *   npx tsx src/validacao/cli.ts v1 encaminhamentos.csv # id,ia,presencial
 *   (acrescente --json para a saída em JSON)
 *
 * Os dados ficam na máquina: nada é enviado para fora.
 */
import { readFileSync } from "node:fs";
import { avaliarV0, avaliarV1, linhasV0, linhasV1, METAS_PADRAO } from "./concordancia.js";

const [tipo, arquivo, ...resto] = process.argv.slice(2);
const json = resto.includes("--json");
const pct = (x: number) => (Number.isNaN(x) ? "—" : `${(x * 100).toFixed(1)}%`);
const num = (x: number) => (Number.isNaN(x) ? "—" : x.toFixed(3));
const ok = (b: boolean) => (b ? "atinge" : "NÃO atinge");

if (!arquivo || (tipo !== "v0" && tipo !== "v1")) {
  console.error("uso: tsx src/validacao/cli.ts v0|v1 arquivo.csv [--json]");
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
