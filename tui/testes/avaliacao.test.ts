import { describe, it, expect } from "vitest";
import { NOMEACAO, cobertura, COMANDOS } from "../src/avaliacao/estimulos.js";
import {
  respostaAceita, novaAvaliacao, iniciarProximoDia, passoAtual, responder, diaConcluido, avaliacaoConcluida, falaDoPasso,
  type EstadoAvaliacao, type Resposta, type Passo,
} from "../src/avaliacao/protocolo.js";
import { consolidar, entradaSemaforo } from "../src/avaliacao/consolidacao.js";
import { filtrar } from "../src/consulta/filtroSaida.js";
import type { Enunciado } from "../src/clinica/linguagem.js";

/** Jovem simulado: troca /k g/ por /t d/ (frontalização de velares). */
function frontaliza(ipa: string): string {
  return ipa.replace(/k/g, "t").replace(/g/g, "d");
}

function amostraBoa(): Enunciado[] {
  const e: Enunciado[] = [];
  let t = 0;
  for (let i = 0; i < 30; i++) {
    e.push({ falante: "adulto", texto: "e o que aconteceu depois", inicioSeg: t, fimSeg: t + 2, confianca: 0.9 });
    t += 3;
    e.push({ falante: "crianca", texto: "aí o menino voltou pra casa e encontrou o cachorro dormindo no sofá da sala", inicioSeg: t, fimSeg: t + 4, confianca: 0.9 });
    t += 5;
  }
  return e;
}

type Politica = (p: Passo, e: EstadoAvaliacao) => Resposta;

const politicaPadrao = (comOuvido: boolean): Politica => (p) => {
  switch (p.tipo) {
    case "sim_nao": return { tipo: "sim_nao", sim: p.item.respostaDeRisco === undefined ? true : !p.item.respostaDeRisco };
    case "aberta": return { tipo: "texto", texto: "fala rápido e às vezes não entendem" };
    case "nomeacao":
      return comOuvido
        ? { tipo: "producao", produzido: frontaliza(p.estimulo.alvo), confianca: 0.9, contexto: "espontanea" }
        : { tipo: "texto", texto: p.estimulo.palavra };
    case "estimulabilidade": return { tipo: "producao", produzido: p.silaba.replace(/c|qu/g, "k"), confianca: 0.9, contexto: "imitacao" };
    case "comando": return { tipo: "texto", texto: `acho que ${p.comando.aceitas[0]}` };
    case "discriminacao": return { tipo: "escolha", palavra: p.par.falada };
    case "medida_audio": return { tipo: "medida", valor: p.medida === "qualidade" ? 1 : 8, confianca: 0.9 };
    case "amostra": return { tipo: "amostra", enunciados: amostraBoa() };
    case "consciencia": return { tipo: "texto", texto: p.item.resposta };
  }
};

function rodarDia1(idade: number): EstadoAvaliacao {
  let e = novaAvaliacao(idade, "geral");
  let guarda = 0;
  while (!diaConcluido(e) && guarda++ < 500) e = responder(e, politicaPadrao(false)(passoAtual(e)!, e)).estado;
  return e;
}

function rodar(idade: number, politica: Politica): EstadoAvaliacao {
  let e = novaAvaliacao(idade, "geral");
  for (let dia = 1; dia <= 3; dia++) {
    if (dia > 1) e = iniciarProximoDia(e);
    let guarda = 0;
    while (!diaConcluido(e) && guarda++ < 500) {
      const p = passoAtual(e)!;
      e = responder(e, politica(p, e)).estado;
    }
  }
  return e;
}

describe("estímulos próprios", () => {
  it("cada som:posição tem pelo menos 3 oportunidades", () => {
    for (const [chave, n] of cobertura()) expect(n, chave).toBeGreaterThanOrEqual(3);
  });
  it("a lista é dividida nos três dias e não repete palavra", () => {
    expect(new Set(NOMEACAO.map((n) => n.palavra)).size).toBe(NOMEACAO.length);
    for (const d of [1, 2, 3]) expect(NOMEACAO.some((n) => n.dia === d)).toBe(true);
  });
});

describe("protocolo da avaliação", () => {
  it("nomeação: espontânea → pista → modelo, sem dar a palavra antes", () => {
    let e = novaAvaliacao(144, "geral");
    while (passoAtual(e)?.tipo !== "nomeacao") e = responder(e, passoAtual(e)!.tipo === "aberta" ? { tipo: "texto", texto: "nada" } : passoAtual(e)!.tipo === "medida_audio" ? { tipo: "medida", valor: 1, confianca: 1 } : { tipo: "sim_nao", sim: true }).estado;
    const p = passoAtual(e) as Extract<Passo, { tipo: "nomeacao" }>;
    expect(falaDoPasso(e, "Bia")).not.toContain(p.estimulo.palavra);
    e = responder(e, { tipo: "sem_resposta" }).estado;
    expect(falaDoPasso(e, "Bia")).toBe(p.estimulo.pista);
    e = responder(e, { tipo: "sem_resposta" }).estado;
    expect(falaDoPasso(e, "Bia")).toContain(p.estimulo.palavra);
    e = responder(e, { tipo: "sem_resposta" }).estado;
    expect(passoAtual(e)).not.toBe(p);
  });

  it("compreensão para depois de 2 erros seguidos no mesmo nível", () => {
    let e = novaAvaliacao(150, "geral");
    let aplicados = 0;
    while (!diaConcluido(e)) {
      const p = passoAtual(e)!;
      if (p.tipo === "comando") aplicados++;
      e = responder(e, p.tipo === "comando" ? { tipo: "texto", texto: "não sei" } : politicaPadrao(false)(p, e)).estado;
    }
    expect(aplicados).toBe(2);
    expect(COMANDOS.length).toBeGreaterThan(2);
  });

  it("retoma o dia que não terminou em vez de pular", () => {
    let e = novaAvaliacao(132, "geral");
    e = responder(e, { tipo: "sim_nao", sim: false }).estado;
    const indice = e.indice;
    const r = iniciarProximoDia(e);
    expect(r.dia).toBe(1);
    expect(r.indice).toBe(indice);
  });

  it("texto livre da pergunta aberta vai para o semáforo", () => {
    let e = novaAvaliacao(132, "geral");
    while (passoAtual(e)?.tipo !== "aberta") e = responder(e, { tipo: "sim_nao", sim: false }).estado;
    const r = responder(e, { tipo: "texto", texto: "ele engasga quando come" });
    expect(r.falasParaSemaforo).toEqual([{ falante: "adulto", texto: "ele engasga quando come" }]);
  });

  it("perguntas têm o nome do jovem e há perguntas para o próprio jovem", () => {
    let e = novaAvaliacao(144, "geral");
    const vistos: string[] = [];
    let jovem = 0;
    while (e.dia === 1 && !diaConcluido(e)) {
      const p = passoAtual(e)!;
      vistos.push(falaDoPasso(e, "Rafa"));
      if ((p.tipo === "sim_nao" || p.tipo === "aberta") && p.item.para === "jovem") jovem++;
      e = responder(e, politicaPadrao(false)(p, e)).estado;
    }
    expect(vistos.join(" ")).not.toContain("{nome}");
    expect(vistos.join(" ")).not.toMatch(/criança|brinca/i);
    expect(jovem).toBeGreaterThanOrEqual(5);
  });

  it("modelo da nomeação usa o artigo da palavra", () => {
    let e = novaAvaliacao(144, "geral");
    while (passoAtual(e)?.tipo !== "nomeacao") e = responder(e, politicaPadrao(false)(passoAtual(e)!, e)).estado;
    const p = passoAtual(e) as Extract<Passo, { tipo: "nomeacao" }>;
    e = responder(e, { tipo: "sem_resposta" }).estado;
    e = responder(e, { tipo: "sem_resposta" }).estado;
    expect(falaDoPasso(e, "Rafa")).toContain(`${p.estimulo.artigo === "a" ? "uma" : "um"} ${p.estimulo.palavra}`);
  });

  it("dia 2 tem discriminação, TMF, diadococinesia e narrativa para qualquer idade da faixa", () => {
    const e = iniciarProximoDia(rodarDia1(120));
    const tipos = e.passos.map((p) => (p.tipo === "medida_audio" ? p.medida : p.tipo));
    expect(tipos).toEqual(expect.arrayContaining(["discriminacao", "tmf", "ddk", "amostra"]));
    e.indice = e.passos.findIndex((p) => p.tipo === "amostra");
    expect(falaDoPasso(e, "Rafa")).toMatch(/filme|série|jogo/);
  });

  it("compreensão: resposta livre comparada com as aceitas", () => {
    expect(respostaAceita("ela foi no posto de saúde", ["posto", "saude"])).toBe(true);
    expect(respostaAceita("tava distraído", ["distraid"])).toBe(true);
    expect(respostaAceita("ele errou feio", ["errou", "vacilou"])).toBe(true);
    expect(respostaAceita("não sei", ["facil"])).toBe(false);
    expect(respostaAceita("é difícil", ["facil"])).toBe(false);
    expect(respostaAceita("ele fez algo errado", ["fez algo errado"])).toBe(true);
  });

  it("dia 3 tem estimulabilidade dos sons com erro", () => {
    const e = rodar(144, politicaPadrao(true));
    expect(avaliacaoConcluida(e)).toBe(true);
    expect(Object.keys(e.estimulabilidade)).toEqual(expect.arrayContaining(["k"]));
  });
});

describe("consolidação", () => {
  it("jovem com frontalização: hipótese interna, plano com o processo e texto da família limpo", () => {
    const e = rodar(144, politicaPadrao(true));
    const c = consolidar(e, "Rafa");
    expect(c.semaforo.alertas).toHaveLength(0);
    expect(c.mapa.processos.some((p) => p.processo === "frontalizacao_de_velares")).toBe(true);
    expect(c.hipoteses.some((h) => h.regra === "H-FON-01")).toBe(true);
    expect(c.plano.alvos.some((a) => a.processo === "frontalizacao_de_velares")).toBe(true);
    expect(c.estimulaveis).toContain("k");
    expect(c.compreensao).toBe(1);
    // nada de nome de doença nem palavra de erro para a família
    const f = filtrar(c.textoFamilia);
    expect(f.violacoes).toEqual([]);
    expect(c.textoFamilia).not.toMatch(/atraso|transtorno|dist[uú]rbio/i);
  });

  it("sem ouvido clínico: não julga os sons e pede para repetir", () => {
    const e = rodar(144, politicaPadrao(false));
    const c = consolidar(e, "Rafa");
    expect(c.hipoteses.some((h) => h.regra === "H-DADOS-01")).toBe(true);
    expect(c.hipoteses.some((h) => h.regra.startsWith("H-FON"))).toBe(false);
    expect(c.repetir.join(" ")).toContain("ouvido clínico");
  });

  it("resposta de risco na anamnese vira alerta do semáforo e trava o plano", () => {
    const e = rodar(144, (p, est) =>
      p.tipo === "sim_nao" && p.item.campoSemaforo === "engasgoOuTosseAoComer"
        ? { tipo: "sim_nao", sim: p.item.respostaDeRisco! }
        : politicaPadrao(true)(p, est),
    );
    const c = consolidar(e, "Rafa");
    expect(c.semaforo.alertas.map((a) => a.codigo)).toContain("degluticao");
    expect(c.perfil.precisaSerVistoPresencialmente.length).toBeGreaterThan(0);
  });

  it("discriminação ruim vira triagem auditiva falhou", () => {
    const e = rodar(144, (p, est) => (p.tipo === "discriminacao" ? { tipo: "escolha", palavra: "nada" } : politicaPadrao(true)(p, est)));
    expect(entradaSemaforo(e).medidas?.triagemAuditiva).toContain("falhou");
  });

  it("jovem conta que trava e evita falar: hipótese de fluência e alerta com sofrimento", () => {
    const e = rodar(144, (p, est) =>
      p.tipo === "sim_nao" && ["J02", "J03"].includes(p.item.id) ? { tipo: "sim_nao", sim: true } : politicaPadrao(true)(p, est),
    );
    const c = consolidar(e, "Rafa");
    expect(c.hipoteses.some((h) => h.regra === "H-FLU-01")).toBe(true);
    expect(c.semaforo.alertas.map((a) => a.codigo)).toContain("fluencia_com_sofrimento");
  });

  it("queixa de leitura vai para avaliação presencial, sem nome de doença", () => {
    const e = rodar(144, (p, est) => (p.tipo === "sim_nao" && p.item.id === "A11" ? { tipo: "sim_nao", sim: true } : politicaPadrao(true)(p, est)));
    const c = consolidar(e, "Rafa");
    expect(c.hipoteses.some((h) => h.regra === "H-LEI-01")).toBe(true);
    expect(c.perfil.precisaSerVistoPresencialmente.join(" ")).toMatch(/escola/);
    expect(c.textoFamilia).not.toMatch(/dislexia|transtorno|dist[uú]rbio/i);
    expect(filtrar(c.textoFamilia).violacoes).toEqual([]);
  });

  it("jovem relata zoação: semáforo de bullying", () => {
    const e = rodar(144, (p, est) => (p.tipo === "sim_nao" && p.item.id === "J04" ? { tipo: "sim_nao", sim: true } : politicaPadrao(true)(p, est)));
    expect(consolidar(e, "Rafa").semaforo.alertas.map((a) => a.codigo)).toContain("bullying");
  });
});
