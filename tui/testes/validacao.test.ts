import { describe, it, expect } from "vitest";
import { kappa, wilson, ece, avaliarV0, avaliarV1, lerCSV, linhasV0, linhasV1 } from "../src/validacao/concordancia.js";

describe("estatística", () => {
  it("kappa: concordância perfeita = 1; ao acaso ≈ 0; exemplo de livro", () => {
    expect(kappa([["a", "a"], ["b", "b"], ["a", "a"]])).toBe(1);
    // 2x2 clássico: 20 sim/sim, 5 sim/não, 10 não/sim, 15 não/não → kappa = 0,4
    const pares: Array<[string, string]> = [
      ...Array(20).fill(["s", "s"]), ...Array(5).fill(["s", "n"]), ...Array(10).fill(["n", "s"]), ...Array(15).fill(["n", "n"]),
    ];
    expect(kappa(pares)).toBeCloseTo(0.4, 5);
  });

  it("Wilson: 0 de 10 não dá intervalo [0,0]", () => {
    const [lo, hi] = wilson(0, 10);
    expect(lo).toBe(0);
    expect(hi).toBeGreaterThan(0.25);
    const [a, b] = wilson(95, 100);
    expect(a).toBeGreaterThan(0.88);
    expect(b).toBeLessThan(0.99);
  });

  it("ECE: calibrado ≈ 0; confiante demais é penalizado", () => {
    const calibrado = [...Array(80)].map(() => ({ confianca: 0.8, acerto: true })).concat([...Array(20)].map(() => ({ confianca: 0.8, acerto: false })));
    expect(ece(calibrado)).toBeCloseTo(0, 5);
    const confiante = [...Array(50)].map((_, i) => ({ confianca: 0.95, acerto: i < 25 }));
    expect(ece(confiante)).toBeCloseTo(0.45, 5);
  });
});

describe("V0: o ouvido clínico ouve certo?", () => {
  it("separa 'não sei' da concordância e aponta quando a IA deixa passar uma troca", () => {
    const r = avaliarV0([
      { id: "1", alvo: "ˈkaza", especialista: "ˈtaza", sistema: "ˈtaza", confianca: 0.9 },
      { id: "2", alvo: "ˈsapu", especialista: "ˈsapu", sistema: "ˈsapu", confianca: 0.92 },
      { id: "3", alvo: "ˈgatu", especialista: "ˈdatu", sistema: "ˈgatu", confianca: 0.85 }, // IA não ouviu a troca
      { id: "4", alvo: "ˈbola", especialista: "ˈbola", sistema: "ˈpola", confianca: 0.3 }, // abaixo do limiar: "não sei"
    ]);
    expect(r.palavras).toBe(4);
    expect(r.julgadas).toBe(3);
    expect(r.taxaNaoSei).toBeCloseTo(0.25);
    expect(r.falsosAdequados).toBe(1);
    expect(r.matriz.substituido.adequado).toBe(1);
    expect(r.acertoAcimaDoLimiar).toBeCloseTo(2 / 3);
    expect(r.acertoAbaixoDoLimiar).toBe(0);
  });
});

describe("V1: encaminha quem precisa?", () => {
  it("sensibilidade com IC e lista de quem a IA deixou passar", () => {
    const linhas = [
      ...[...Array(18)].map((_, i) => ({ id: `vp${i}`, ia: true, presencial: true })),
      { id: "fn1", ia: false, presencial: true },
      { id: "fn2", ia: false, presencial: true },
      ...[...Array(5)].map((_, i) => ({ id: `fp${i}`, ia: true, presencial: false })),
      ...[...Array(25)].map((_, i) => ({ id: `vn${i}`, ia: false, presencial: false })),
    ];
    const r = avaliarV1(linhas);
    expect(r.sensibilidade).toBeCloseTo(0.9);
    expect(r.falsosNegativos).toEqual(["fn1", "fn2"]);
    expect(r.meta).toBe(false); // 18/20: o limite inferior do IC fica abaixo de 90%
    expect(r.especificidade).toBeCloseTo(25 / 30);
  });
});

describe("CSV", () => {
  it("lê vírgula ou ponto e vírgula, aspas e decimal com vírgula", () => {
    expect(lerCSV('id;nome\n1;"a; b"\n')).toEqual([{ id: "1", nome: "a; b" }]);
    const v0 = linhasV0("id;alvo;especialista;sistema;confianca\n1;ˈkaza;ˈtaza;ˈtaza;0,9\n");
    expect(v0[0]).toMatchObject({ alvo: "ˈkaza", confianca: 0.9 });
    expect(linhasV1("id,ia,presencial\nx,sim,não\n")[0]).toEqual({ id: "x", ia: true, presencial: false });
  });
  it("erro claro quando falta coluna", () => {
    expect(() => linhasV0("id,alvo\n1,ˈkaza\n")).toThrow(/faltam colunas/);
  });
});

import { avaliarV2, linhasV2, pontuacaoSUS, faixaDeEscolaridade } from "../src/validacao/usabilidade.js";

describe("V2: usabilidade", () => {
  const cab = "participante;tarefa;concluiu;ajuda;minutos;receita_compreendida;erros_criticos;regiao;escolaridade;aparelho";
  const linha = (p: string, regiao: string, ok: boolean, receita = "sim", esc = 6) =>
    `${p};consulta;${ok ? "sim" : "nao"};${ok ? "nenhuma" : "total"};28;${receita};0;${regiao};${esc};entrada`;

  it("SUS segue a regra de pontuação", () => {
    expect(pontuacaoSUS([5, 1, 5, 1, 5, 1, 5, 1, 5, 1])).toBe(100);
    expect(pontuacaoSUS([3, 3, 3, 3, 3, 3, 3, 3, 3, 3])).toBe(50);
    expect(pontuacaoSUS([1, 2])).toBeNaN();
    expect(faixaDeEscolaridade(3)).toBe("até 4 anos de estudo");
  });

  it("conta sem ajuda, compreensão e famílias", () => {
    const linhas = [cab];
    for (let i = 0; i < 20; i++) linhas.push(linha(`u${i}`, "urbana", true));
    for (let i = 0; i < 10; i++) linhas.push(linha(`u${i}`, "urbana", i !== 0, i < 2 ? "parcial" : "sim"));
    const r = avaliarV2(linhasV2(linhas.join("\n")));
    expect(r.sessoes).toBe(30);
    expect(r.participantes).toBe(20);
    expect(r.semAjuda.k).toBe(29);
    expect(r.participantesSempreSemAjuda.k).toBe(19);
    expect(r.compreensao).toMatchObject({ sim: 28, parcial: 2, nao: 0 });
    expect(r.metas.semAjuda).toBe(true);
    expect(r.metas.compreensao).toBe(true);
  });

  it("aponta o subgrupo que fica para trás (equidade)", () => {
    const linhas = [cab];
    for (let i = 0; i < 30; i++) linhas.push(linha(`u${i}`, "urbana", true));
    for (let i = 0; i < 10; i++) linhas.push(linha(`r${i}`, "ribeirinha", i < 5, "sim", 3));
    const r = avaliarV2(linhasV2(linhas.join("\n")));
    const rib = r.subgrupos.find((g) => g.grupo === "ribeirinha")!;
    expect(rib.semAjuda.p).toBe(0.5);
    expect(rib.abaixoDoTotal).toBe(true);
    expect(r.subgrupos.find((g) => g.grupo === "até 4 anos de estudo")?.abaixoDoTotal).toBe(true);
    expect(r.metas.equidade).toBe(false);
  });

  it("recusa valor fora do protocolo", () => {
    expect(() => linhasV2(`${cab}\np1;consulta;sim;muita;10;sim;0;urbana;5;entrada`)).toThrow(/ajuda/);
  });
});
