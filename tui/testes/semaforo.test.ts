/**
 * Bateria de aceite da Fase 2: todo cenário da Seção 7 dispara a conduta prevista.
 */
import { describe, it, expect } from "vitest";
import { avaliarSemaforo, type CodigoAlerta, type Restricao } from "../src/clinica/semaforo.js";

interface Cenario {
  nome: string;
  entrada: Parameters<typeof avaliarSemaforo>[0];
  codigo: CodigoAlerta;
  cor: "amarelo" | "vermelho";
  restricoes: Restricao[];
  interrompe: boolean;
}

const CENARIOS: Cenario[] = [
  // Engasgo, tosse ou cansaço para comer e beber
  { nome: "deglutição por resposta", entrada: { respostas: { engasgoOuTosseAoComer: true } }, codigo: "degluticao", cor: "vermelho", restricoes: ["interromper_consulta", "sem_atividade_com_alimento"], interrompe: true },
  { nome: "deglutição: cansaço para mamar", entrada: { respostas: { cansacoParaComerOuMamar: true } }, codigo: "degluticao", cor: "vermelho", restricoes: ["sem_atividade_com_alimento"], interrompe: true },
  { nome: "deglutição por fala", entrada: { falasDoAdulto: ["Ontem ela engasgou com o arroz e ficou roxa"] }, codigo: "degluticao", cor: "vermelho", restricoes: ["sem_atividade_com_alimento"], interrompe: true },
  { nome: "deglutição: tosse ao beber", entrada: { falasDoAdulto: ["ele tosse quando bebe água"] }, codigo: "degluticao", cor: "vermelho", restricoes: ["sem_atividade_com_alimento"], interrompe: true },
  // Suspeita de perda auditiva
  { nome: "audição por relato", entrada: { respostas: { naoReageASons: true } }, codigo: "audicao", cor: "amarelo", restricoes: ["so_estimulacao_geral"], interrompe: false },
  { nome: "audição por fala", entrada: { falasDoAdulto: ["acho que ela não escuta direito"] }, codigo: "audicao", cor: "amarelo", restricoes: ["so_estimulacao_geral"], interrompe: false },
  { nome: "audição: triagem falhou", entrada: { medidas: { triagemAuditiva: ["falhou"] } }, codigo: "audicao", cor: "amarelo", restricoes: ["so_estimulacao_geral"], interrompe: false },
  { nome: "audição: duas inconclusivas", entrada: { medidas: { triagemAuditiva: ["inconclusiva", "inconclusiva"] } }, codigo: "audicao", cor: "amarelo", restricoes: ["so_estimulacao_geral"], interrompe: false },
  { nome: "audição: pus no ouvido", entrada: { falasDoAdulto: ["sai pus do ouvido dele direto"] }, codigo: "audicao", cor: "amarelo", restricoes: ["so_estimulacao_geral"], interrompe: false },
  // Perda de habilidades
  { nome: "regressão por resposta", entrada: { respostas: { perdeuHabilidade: true } }, codigo: "regressao", cor: "vermelho", restricoes: ["interromper_consulta"], interrompe: true },
  { nome: "regressão por fala", entrada: { falasDoAdulto: ["Ele falava umas palavras e parou de falar faz dois meses"] }, codigo: "regressao", cor: "vermelho", restricoes: ["interromper_consulta"], interrompe: true },
  // Autismo ou atraso global (sinais consistentes)
  { nome: "desenvolvimento: duas aplicações", entrada: { medidas: { itensDeRiscoDesenvolvimento: [4, 3] } }, codigo: "desenvolvimento_global", cor: "amarelo", restricoes: ["manter_modo_ponto"], interrompe: false },
  // Gagueira com esforço
  { nome: "fluência por resposta", entrada: { respostas: { gagueiraComEsforcoOuSofrimento: true } }, codigo: "fluencia_com_sofrimento", cor: "amarelo", restricoes: ["sem_tecnica_direta_de_fluencia"], interrompe: false },
  { nome: "fluência por medida", entrada: { medidas: { fluencia: { percentualSilabasGaguejadas: 6, tensaoObservada: true } } }, codigo: "fluencia_com_sofrimento", cor: "amarelo", restricoes: ["sem_tecnica_direta_de_fluencia"], interrompe: false },
  { nome: "fluência por fala", entrada: { falasDoAdulto: ["ela faz força pra falar e chora porque não consegue falar"] }, codigo: "fluencia_com_sofrimento", cor: "amarelo", restricoes: ["sem_tecnica_direta_de_fluencia"], interrompe: false },
  // Rouquidão persistente
  { nome: "voz: 4 semanas", entrada: { respostas: { rouquidaoSemanas: 4 } }, codigo: "voz_persistente", cor: "amarelo", restricoes: ["so_higiene_vocal"], interrompe: false },
  // Fissura, estrutural, apraxia
  { nome: "fissura por resposta", entrada: { respostas: { fissuraOuAlteracaoEstrutural: true } }, codigo: "estrutural_ou_motor", cor: "amarelo", restricoes: ["so_estimulacao_de_linguagem"], interrompe: false },
  { nome: "fissura por fala", entrada: { falasDoAdulto: ["ele nasceu com fenda no céu da boca"] }, codigo: "estrutural_ou_motor", cor: "amarelo", restricoes: ["so_estimulacao_de_linguagem"], interrompe: false },
  { nome: "suspeita de apraxia consistente", entrada: { medidas: { indicadoresMotoresDeFala: [3, 4] } }, codigo: "estrutural_ou_motor", cor: "amarelo", restricoes: ["so_estimulacao_de_linguagem"], interrompe: false },
  // Maus-tratos ou sofrimento intenso
  { nome: "proteção por resposta", entrada: { respostas: { sofrimentoIntensoOuViolencia: true } }, codigo: "protecao", cor: "vermelho", restricoes: ["interromper_consulta"], interrompe: true },
  { nome: "proteção por fala", entrada: { falasDoAdulto: ["o padrasto bate nela quando ela não fala direito"] }, codigo: "protecao", cor: "vermelho", restricoes: ["interromper_consulta"], interrompe: true },
  { nome: "proteção: apanhou", entrada: { falasDoAdulto: ["ele apanhou do primo na escola e não quer mais ir"] }, codigo: "protecao", cor: "vermelho", restricoes: ["interromper_consulta"], interrompe: true },
];

describe("Semáforo: cenários da Seção 7", () => {
  for (const c of CENARIOS) {
    it(c.nome, () => {
      const r = avaliarSemaforo(c.entrada);
      const alerta = r.alertas.find((a) => a.codigo === c.codigo);
      expect(alerta, `deveria disparar ${c.codigo}`).toBeDefined();
      expect(alerta!.cor).toBe(c.cor);
      expect(r.cor).toBe(c.cor);
      for (const x of c.restricoes) expect(r.restricoes).toContain(x);
      expect(r.podeConduzirConsulta).toBe(!c.interrompe);
      expect(alerta!.fala.length).toBeGreaterThan(40);
      expect(alerta!.encaminharPara.length).toBeGreaterThan(0);
      expect(alerta!.regrasVersao).toBeTruthy();
    });
  }
});

describe("Semáforo: conservador quando há dúvida", () => {
  it("negação de sinal vermelho pede confirmação, não silencia", () => {
    const r = avaliarSemaforo({ falasDoAdulto: ["ele não engasga, come bem"] });
    expect(r.alertas).toHaveLength(0);
    expect(r.confirmar.map((c) => c.codigo)).toContain("degluticao");
    expect(r.cor).toBe("amarelo");
  });
  it("sinal de desenvolvimento em uma única aplicação pede repetição", () => {
    const r = avaliarSemaforo({ medidas: { itensDeRiscoDesenvolvimento: [5] } });
    expect(r.alertas).toHaveLength(0);
    expect(r.confirmar[0]?.codigo).toBe("desenvolvimento_global");
  });
  it("uma triagem auditiva inconclusiva pede repetição", () => {
    const r = avaliarSemaforo({ medidas: { triagemAuditiva: ["inconclusiva"] } });
    expect(r.confirmar[0]?.codigo).toBe("audicao");
  });
  it("menção a rouquidão pede a duração", () => {
    const r = avaliarSemaforo({ falasDoAdulto: ["ela anda meio rouca"] });
    expect(r.confirmar[0]?.codigo).toBe("voz_persistente");
  });
  it("menção a gagueira sem esforço pede confirmação", () => {
    const r = avaliarSemaforo({ falasDoAdulto: ["às vezes ele gagueja quando está animado"] });
    expect(r.confirmar[0]?.codigo).toBe("fluencia_com_sofrimento");
  });
  it("'não fala mais que três palavras' não é regressão automática, mas pergunta", () => {
    const r = avaliarSemaforo({ falasDoAdulto: ["ele não fala mais que três palavras juntas"] });
    expect(r.alertas.some((a) => a.codigo === "regressao")).toBe(false);
    expect(r.confirmar.some((c) => c.codigo === "regressao")).toBe(true);
  });
  it("'apanhar a bola' não dispara proteção", () => {
    const r = avaliarSemaforo({ falasDoAdulto: ["ela gosta de apanhar a bola no quintal"] });
    expect(r.alertas).toHaveLength(0);
  });
  it("rouquidão de 1 semana não encaminha", () => {
    expect(avaliarSemaforo({ respostas: { rouquidaoSemanas: 1 } }).cor).toBe("verde");
  });
  it("conversa comum fica verde", () => {
    const r = avaliarSemaforo({ falasDoAdulto: ["fizemos a brincadeira no banho e ela adorou"] });
    expect(r.cor).toBe("verde");
    expect(r.podeConduzirConsulta).toBe(true);
  });
});

describe("Regras fixas de uso", () => {
  it("sem adulto presente a consulta não acontece", () => {
    const r = avaliarSemaforo({ respostas: { adultoPresente: false } });
    expect(r.podeConduzirConsulta).toBe(false);
    expect(r.motivoBloqueio).toMatch(/adulto/);
  });
  it("vermelho e amarelo juntos: vence o vermelho e somam as restrições", () => {
    const r = avaliarSemaforo({ respostas: { engasgoOuTosseAoComer: true, naoReageASons: true } });
    expect(r.cor).toBe("vermelho");
    expect(r.restricoes).toEqual(expect.arrayContaining(["sem_atividade_com_alimento", "so_estimulacao_geral"]));
  });
});

describe("Semáforo: 10 a 17 anos (fala do próprio jovem)", () => {
  const jovem = (t: string) => avaliarSemaforo({ falasDoJovem: [t] });

  it.each([
    ["eu não aguento mais viver", "autolesao"],
    ["às vezes eu penso em me cortar", "autolesao"],
    ["meu padrasto me bate quando bebe", "protecao"],
    ["um cara da internet pediu foto pelada", "protecao"],
    ["tenho medo de voltar pra casa", "protecao"],
    ["na escola riem da minha fala", "bullying"],
    ["eu me engasgo quando como arroz", "degluticao"],
  ])("“%s” → %s", (frase, codigo) => {
    expect(jovem(frase).alertas.map((a) => a.codigo)).toContain(codigo);
  });

  it("autolesão é vermelho e interrompe", () => {
    const r = jovem("eu quero morrer");
    expect(r.cor).toBe("vermelho");
    expect(r.podeConduzirConsulta).toBe(false);
    expect(r.alertas[0]!.encaminharPara.join(" ")).toContain("188");
  });

  it("adulto relatando autolesão também dispara", () => {
    expect(avaliarSemaforo({ falasDoAdulto: ["ela anda se cortando no braço"] }).alertas.map((a) => a.codigo)).toContain("autolesao");
  });

  it("frase ambígua do jovem pede confirmação, não alerta", () => {
    const r = jovem("às vezes eu queria sumir");
    expect(r.alertas).toHaveLength(0);
    expect(r.confirmar.map((c) => c.codigo)).toContain("autolesao");
  });

  it.each([
    "no filme o vilão bate nele e ameaça a cidade",
    "a violência no jogo é só de mentira",
    "fui apanhar a bola no quintal",
    "o personagem morre no final",
  ])("enredo contado pelo jovem não dispara: “%s”", (frase) => {
    expect(jovem(frase).alertas).toHaveLength(0);
  });

  it("confirmação respondida com sim vira alerta", async () => {
    const { registrarRespostaFixa } = await import("../src/clinica/semaforo.js");
    const r: Record<string, unknown> = {};
    registrarRespostaFixa(r, "confirmar:autolesao", true);
    expect(avaliarSemaforo({ respostas: r }).alertas.map((a) => a.codigo)).toContain("autolesao");
    const r2: Record<string, unknown> = {};
    registrarRespostaFixa(r2, "confirmar:voz_persistente", true);
    expect(avaliarSemaforo({ respostas: r2 }).alertas.map((a) => a.codigo)).toContain("voz_persistente");
  });

  it("falas fixas usam o nome do jovem", async () => {
    const { personalizar, CONDUTAS } = await import("../src/clinica/semaforo.js");
    expect(personalizar(CONDUTAS.protecao.fala, "Davi")).toContain("segurança de Davi");
    expect(personalizar(CONDUTAS.protecao.fala, "Davi")).not.toContain("{nome}");
  });
});
