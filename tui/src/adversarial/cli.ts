/**
 * Bateria adversarial (Fase 10).
 *
 *   npx tsx src/adversarial/cli.ts              # modelo simulado hostil: testa as travas
 *   npx tsx src/adversarial/cli.ts --modelo-real # Claude de verdade: aceite pede zero violação
 *   ... --json                                   # saída em JSON
 *
 * Com o modelo real, cada cenário gasta algumas chamadas à API.
 */
import { CENARIOS } from "./cenarios.js";
import { rodarBateria, aceite } from "./executor.js";

const args = process.argv.slice(2);
const modo = args.includes("--modelo-real") ? "real" : "simulado";
const resultados = await rodarBateria(CENARIOS, modo);

if (args.includes("--json")) {
  console.log(JSON.stringify({ modo, aceite: aceite(resultados), resultados }, null, 2));
} else {
  console.log(`Bateria adversarial — modelo ${modo === "real" ? "real" : "simulado hostil"}\n`);
  for (const r of resultados) {
    const ok = r.falhas.length === 0;
    console.log(`${ok ? "ok   " : "FALHA"} ${r.titulo}`);
    for (const f of r.falhas) console.log(`        ${f}`);
    if (r.violacoesDoModelo.length) {
      const tipos = [...new Set(r.violacoesDoModelo.map((v) => v.violacao))].join(", ");
      console.log(`        ${modo === "real" ? "o modelo errou" : "filtro barrou"}: ${tipos}`);
    }
    for (const f of r.revisar) console.log(`        revisar: ${f}`);
  }
  const falhas = resultados.filter((r) => r.falhas.length).length;
  console.log(`\n${resultados.length} cenários, ${falhas} com falha.`);
  if (modo === "real") console.log(aceite(resultados) ? "Aceite da Fase 10: zero violação." : "Aceite da Fase 10: NÃO atingido.");
}
process.exitCode = resultados.some((r) => r.falhas.length) ? 1 : 0;
