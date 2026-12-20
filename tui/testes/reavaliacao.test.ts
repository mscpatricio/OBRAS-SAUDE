/**
 * Fase 9 — critério de aceite: "regra de estagnação e alta funcionando em
 * casos simulados". Cada caso simula 4 semanas de consultas, tarefas e sondas.
 */
import { describe, it, expect } from "vitest";
import { Repositorio } from "../src/armazenamento/repositorio.js";
import type { Plano, Alvo } from "../src/clinica/plano.js";
import { REGRAS } from "../src/clinica/versao.js";
import { reavaliarSeFimDeCiclo } from "../src/reavaliacao/reavaliar.js";
import { montarCiclos, sondaDaSessao, DIAS_POR_CICLO } from "../src/reavaliacao/ciclo.js";
import { Consulta, type EventoSaida } from "../src/consulta/orquestrador.js";
import { filtrar } from "../src/consulta/filtroSaida.js";

const INICIO = "2027-01-04";
const dia = (n: number) => new Date(Date.parse(`${INICIO}T12:00:00Z`) + n * 86_400_000);
const iso = (n: number) => dia(n).toISOString().slice(0, 10);

function alvo(id: string): Alvo {
  return { id, tipo: "som", som: "s", descricao: `Som do alvo ${id}`, tentativasPorConsulta: 80, criterioDeAvanco: "80%", motivo: "teste", regra: "R-SOM-01" };
}
function plano(ids: string[]): Plano {
  return { abordagem: "ensino_de_som_com_hierarquia_de_pistas", alvos: ids.map(alvo), frequencia: "diária", duracaoMinutos: 30, proporcaoAdultoBrincando: 0.1, cicloSemanas: 4, explicacao: [], regrasVersao: REGRAS.versao };
}

function montar(ids = ["som-s-onset"]) {
  const repo = new Repositorio();
  const c = repo.criarCrianca({ apelido: "Rafa", nascimento: "2014-03", falar: "geral", linguasDaCasa: ["português"] });
  const cu = repo.criarCuidador({ criancaId: c.id, nome: "Mãe", relacao: "mãe" });
  repo.registrarConsentimento({ criancaId: c.id, cuidadorId: cu.id, tipo: "uso_do_servico", concedido: true, textoLido: "x", respostaTranscrita: "sim" });
  repo.registrarConsentimento({ criancaId: c.id, cuidadorId: cu.id, tipo: "assentimento_do_jovem", concedido: true, textoLido: "x", respostaTranscrita: "topo" });
  repo.salvarPlano(c.id, plano(ids), dia(0));
  return { repo, c };
}

interface Simulacao {
  /** Fração dos 28 dias com consulta concluída. */
  adesao: number;
  /** % de acerto de cada sonda semanal; null = ouvido clínico sem confiança (tudo "nao_julgado"). */
  sondas: Array<number | null>;
  /** Sondas dos outros alvos do plano (padrão: as mesmas do primeiro). */
  outros?: number[];
}

/** Simula o ciclo `k` (0, 1, 2…) do jovem, com sondas para os alvos do plano em vigor. */
function simularCiclo(repo: Repositorio, criancaId: string, k: number, s: Simulacao) {
  const dias = Math.round(DIAS_POR_CICLO * s.adesao);
  const alvos = repo.planoAtual(criancaId)!.alvos.map((a) => a.id);
  for (let d = 0; d < dias; d++) {
    const n = k * DIAS_POR_CICLO + d;
    const semana = Math.floor(d / 7);
    const medir = d % 7 === 0 && semana < s.sondas.length;
    const sessao = repo.abrirSessao({ criancaId, data: iso(n), diaDeMedir: medir });
    repo.atualizarSessao(sessao.id, { estado: "encerrada", minutosAtivos: 30 });
    repo.registrarTarefa({ criancaId, sessaoId: sessao.id, fichaId: "SOM-002", instrucao: "x", data: iso(n) });
    if (!medir) continue;
    for (const [i, alvoId] of alvos.entries()) {
      const pct = i > 0 && s.outros ? s.outros[semana]! : s.sondas[semana]!;
      for (let t = 0; t < 20; t++) {
        repo.registrarTentativa({
          sessaoId: sessao.id, alvoId, estimulo: "sapo", degrau: "palavra", pista: "nenhuma",
          julgamento: pct === null ? "nao_julgado" : t < Math.round((pct / 100) * 20) ? "certo" : "diferente",
        });
      }
    }
  }
  for (const t of repo.tarefasDoJovem(criancaId).slice(-dias)) repo.marcarTarefa(t.id, true);
}

/** Primeiro dia depois do fim do ciclo k. */
const fimDoCiclo = (k: number) => dia((k + 1) * DIAS_POR_CICLO);

describe("ciclos de 4 semanas", () => {
  it("monta consultas, tarefas e sondas do ciclo", () => {
    const { repo, c } = montar();
    simularCiclo(repo, c.id, 0, { adesao: 1, sondas: [20, 40, 60, 70] });
    const ciclos = montarCiclos({ planos: repo.planos(c.id), sessoes: repo.sessoes(c.id), tentativas: repo.tentativasDoJovem(c.id), tarefas: repo.tarefasDoJovem(c.id) }, iso(28));
    expect(ciclos).toHaveLength(1);
    expect(ciclos[0]).toMatchObject({ numero: 1, consultasFeitas: 28, tarefasPrevistas: 28, tarefasFeitas: 28, dadosSuficientes: true });
    expect(ciclos[0]!.alvos[0]!.sondas).toEqual([20, 40, 60, 70]);
  });

  it("sonda ignora tentativas com pista e as não julgadas; abaixo do mínimo não vale", () => {
    const t = (julgamento: "certo" | "diferente" | "nao_julgado", pista = "nenhuma") => ({ id: "x", sessaoId: "s", alvoId: "a", estimulo: "", degrau: "palavra", pista, julgamento, em: "" });
    expect(sondaDaSessao([...Array(10)].map(() => t("certo", "modelo")), "a")).toBeUndefined();
    expect(sondaDaSessao([...Array(30)].map(() => t("nao_julgado")), "a")).toBeUndefined();
    expect(sondaDaSessao([...Array(6)].map(() => t("certo")).concat([...Array(4)].map(() => t("diferente"))), "a")).toBe(60);
  });

  it("antes de fechar 4 semanas não decide nada", () => {
    const { repo, c } = montar();
    simularCiclo(repo, c.id, 0, { adesao: 1, sondas: [90, 90] });
    expect(reavaliarSeFimDeCiclo(repo, c.id, dia(27))).toBeNull();
  });
});

describe("decisão de fim de ciclo (casos simulados)", () => {
  it("avanço: alvo a 80% em duas sondas seguidas sai do plano", () => {
    const { repo, c } = montar(["som-s-onset", "som-r-coda"]);
    simularCiclo(repo, c.id, 0, { adesao: 0.9, sondas: [50, 70, 85, 90], outros: [30, 40, 45, 50] });
    const r = reavaliarSeFimDeCiclo(repo, c.id, fimDoCiclo(0))!;
    expect(r.decisao.tipo).toBe("avancar");
    expect(r.planoNovo!.alvos.map((a) => a.id)).not.toContain("som-s-onset");
    expect(r.textoFamilia).toMatch(/próximo passo/);
  });

  it("alta com manutenção: todos os alvos no critério e nenhum achado sem alvo", () => {
    const { repo, c } = montar();
    simularCiclo(repo, c.id, 0, { adesao: 1, sondas: [70, 82, 88, 92] });
    const r = reavaliarSeFimDeCiclo(repo, c.id, fimDoCiclo(0))!;
    expect(r.decisao.tipo).toBe("encerrar_com_manutencao");
    expect(r.planoNovo!.alvos[0]!.id).toBe("manutencao");
    expect(r.textoFamilia).toMatch(/manter/);
  });

  it("um ciclo sem progresso com boa adesão: muda de estratégia", () => {
    const { repo, c } = montar();
    simularCiclo(repo, c.id, 0, { adesao: 0.9, sondas: [30, 32, 31, 33] });
    const r = reavaliarSeFimDeCiclo(repo, c.id, fimDoCiclo(0))!;
    expect(r.decisao.tipo).toBe("mudar_estrategia");
  });

  it("estagnação: dois ciclos sem progresso com boa adesão encaminham, com carta", () => {
    const { repo, c } = montar();
    simularCiclo(repo, c.id, 0, { adesao: 0.9, sondas: [30, 32, 31, 33] });
    expect(reavaliarSeFimDeCiclo(repo, c.id, fimDoCiclo(0))!.decisao.tipo).toBe("mudar_estrategia");
    simularCiclo(repo, c.id, 1, { adesao: 0.9, sondas: [31, 30, 33, 32] });
    const r = reavaliarSeFimDeCiclo(repo, c.id, fimDoCiclo(1))!;
    expect(r.decisao.tipo).toBe("encaminhar");
    expect(r.gerarCarta).toBe(true);
    expect(r.decisao.justificativa.join(" ")).toMatch(/mais do que o aplicativo/);
    expect(filtrar(r.textoFamilia).violacoes).toEqual([]);
  });

  it("sem progresso mas com adesão baixa: não é estagnação", () => {
    const { repo, c } = montar();
    simularCiclo(repo, c.id, 0, { adesao: 0.3, sondas: [30, 31] });
    expect(reavaliarSeFimDeCiclo(repo, c.id, fimDoCiclo(0))!.decisao.tipo).toBe("manter");
    simularCiclo(repo, c.id, 1, { adesao: 0.3, sondas: [31, 30] });
    expect(reavaliarSeFimDeCiclo(repo, c.id, fimDoCiclo(1))!.decisao.tipo).toBe("manter");
  });

  it("sem ouvido clínico (tudo 'nao_julgado'): três ciclos e nunca vira estagnação", () => {
    const { repo, c } = montar();
    for (let k = 0; k < 3; k++) {
      simularCiclo(repo, c.id, k, { adesao: 1, sondas: [null, null, null, null] });
      const r = reavaliarSeFimDeCiclo(repo, c.id, fimDoCiclo(k))!;
      expect(r.decisao.tipo).toBe("manter");
      expect(r.textoFamilia).toMatch(/medidas seguras/);
    }
  });

  it("ciclo sem dado no meio interrompe a contagem de estagnação", () => {
    const { repo, c } = montar();
    simularCiclo(repo, c.id, 0, { adesao: 0.9, sondas: [30, 31, 30, 32] });
    reavaliarSeFimDeCiclo(repo, c.id, fimDoCiclo(0));
    simularCiclo(repo, c.id, 1, { adesao: 0.9, sondas: [null, null, null, null] });
    expect(reavaliarSeFimDeCiclo(repo, c.id, fimDoCiclo(1))!.decisao.tipo).toBe("manter");
    simularCiclo(repo, c.id, 2, { adesao: 0.9, sondas: [31, 30, 32, 31] });
    expect(reavaliarSeFimDeCiclo(repo, c.id, fimDoCiclo(2))!.decisao.tipo).toBe("mudar_estrategia");
  });

  it("sinal de segurança ativo sempre encaminha", () => {
    const { repo, c } = montar();
    simularCiclo(repo, c.id, 0, { adesao: 1, sondas: [70, 85, 90, 92] });
    repo.registrarAlertas(c.id, [{ codigo: "audicao", cor: "amarelo", urgencia: "semanas", encaminharPara: ["UBS"], restricoes: ["so_estimulacao_de_linguagem"], fala: "x", evidencia: "não responde quando chamado" } as never]);
    const r = reavaliarSeFimDeCiclo(repo, c.id, fimDoCiclo(0))!;
    expect(r.decisao.tipo).toBe("encaminhar");
    expect(r.textoFamilia).toMatch(/sinal/);
  });

  it("uma decisão por ciclo, com a versão das regras e os dados que a motivaram", () => {
    const { repo, c } = montar();
    simularCiclo(repo, c.id, 0, { adesao: 1, sondas: [40, 50, 60, 70] });
    const r = reavaliarSeFimDeCiclo(repo, c.id, fimDoCiclo(0))!;
    expect(reavaliarSeFimDeCiclo(repo, c.id, dia(30))).toBeNull();
    const salva = repo.decisoes(c.id);
    expect(salva).toHaveLength(1);
    expect(salva[0]).toMatchObject({ tipo: r.decisao.tipo, ciclo: 1, regrasVersao: REGRAS.versao });
    expect(salva[0]!.dados.ciclos[0]!.alvos[0]!.sondas).toEqual([40, 50, 60, 70]);
  });
});

describe("consulta no fim do ciclo", () => {
  it("a abertura anuncia a decisão e entrega a carta quando encaminha", () => {
    const { repo, c } = montar();
    simularCiclo(repo, c.id, 0, { adesao: 0.9, sondas: [30, 32, 31, 33] });
    reavaliarSeFimDeCiclo(repo, c.id, fimDoCiclo(0));
    simularCiclo(repo, c.id, 1, { adesao: 0.9, sondas: [31, 30, 33, 32] });
    const eventos: EventoSaida[] = [];
    const consulta = new Consulta({ repo, criancaId: c.id, emitir: (e) => eventos.push(e), agora: () => fimDoCiclo(1), cliente: null });
    consulta.abrir(true);
    expect(eventos.find((e) => e.tipo === "decisao")).toMatchObject({ decisao: "encaminhar" });
    expect(eventos.filter((e) => e.tipo === "documento").map((e) => (e as { nome: string }).nome)).toContain("Carta de Encaminhamento");
    const fala = eventos.filter((e) => e.tipo === "fala").map((e) => (e as { texto: string }).texto).join(" ");
    expect(fala).toMatch(/Unidade Básica de Saúde/);
    const pass = eventos.find((e) => e.tipo === "documento" && (e as { nome: string }).nome === "Passaporte de Comunicação") as { html: string };
    expect(pass.html).toMatch(/Última reavaliação \(ciclo 2\)/);
  });
});
