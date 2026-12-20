import { describe, it, expect } from "vitest";
import { Repositorio } from "../src/armazenamento/repositorio.js";
import { calcularPainel, contagem, taxa } from "../src/painel/indicadores.js";

const HOJE = new Date("2027-03-01T12:00:00Z");

function povoar(nJovens: number, opcoes: { consultas?: number; alerta?: "autolesao" | "audicao"; quantosComAlerta?: number } = {}) {
  const repo = new Repositorio();
  const ids: string[] = [];
  for (let i = 0; i < nJovens; i++) {
    const c = repo.criarCrianca({ apelido: `Jovem${i}`, nascimento: `201${i % 6}-05`, falar: "nortista", linguasDaCasa: ["português"] });
    ids.push(c.id);
    for (let d = 0; d < (opcoes.consultas ?? 8); d++) {
      const s = repo.abrirSessao({ criancaId: c.id, data: `2027-02-${String(d + 1).padStart(2, "0")}`, diaDeMedir: d % 7 === 0 });
      repo.atualizarSessao(s.id, { estado: "encerrada", minutosAtivos: 28 });
      repo.registrarTentativa({ sessaoId: s.id, alvoId: "a", estimulo: "sapo", degrau: "palavra", pista: "nenhuma", julgamento: "nao_julgado" });
      const t = repo.registrarTarefa({ criancaId: c.id, sessaoId: s.id, fichaId: "LIN-001", instrucao: "x", data: s.data });
      repo.marcarTarefa(t.id, d % 2 === 0);
    }
  }
  for (const id of ids.slice(0, opcoes.quantosComAlerta ?? 0)) {
    repo.registrarAlertas(id, [{ codigo: opcoes.alerta ?? "audicao", cor: opcoes.alerta === "autolesao" ? "vermelho" : "amarelo", urgencia: "semanas", encaminharPara: ["UBS"], restricoes: [], fala: "x", evidencia: "y" } as never]);
  }
  return repo;
}

describe("supressão de números pequenos", () => {
  it("contagem de 1 a 4 vira 'menos de 5'; 0 e 5+ aparecem", () => {
    expect(contagem(0)).toEqual({ valor: 0 });
    expect(contagem(3)).toEqual({ suprimido: true });
    expect(contagem(5)).toEqual({ valor: 5 });
  });
  it("taxa some quando a base, o numerador ou o complemento é pequeno", () => {
    expect(taxa(2, 40)).toEqual({ suprimido: true });
    expect(taxa(38, 40)).toEqual({ suprimido: true }); // 2 ficariam de fora: reconhecíveis por exclusão
    expect(taxa(1, 3)).toEqual({ suprimido: true });
    expect(taxa(10, 40)).toEqual({ valor: 0.25, base: 40 });
  });
});

describe("painel do gestor", () => {
  it("mostra cobertura, uso e qualidade da IA agregados", () => {
    const repo = povoar(12, { consultas: 10 });
    const p = calcularPainel(repo, { de: "2027-02-01", ate: "2027-02-28", hoje: HOJE });
    expect(p.cobertura.cadastrados).toEqual({ valor: 12 });
    expect(p.cobertura.ativosNoPeriodo).toEqual({ valor: 12 });
    expect(p.uso.consultasConcluidas).toEqual({ valor: 120 });
    expect(p.uso.minutosMedios).toBe(28);
    expect(p.uso.consultasPorSemanaMediana).toBe(2.5);
    expect(p.uso.tarefasFeitas).toEqual({ valor: 0.5, base: 120 });
    expect(p.qualidadeIA.naoSei).toEqual({ valor: 1, base: 120 }); // sem ouvido clínico, a IA nunca julga
  });

  it("município pequeno: quase tudo suprimido", () => {
    const repo = povoar(3);
    const p = calcularPainel(repo, { de: "2027-02-01", ate: "2027-02-28", hoje: HOJE });
    expect(p.cobertura.cadastrados).toEqual({ suprimido: true });
    expect(p.uso.consultasPorSemanaMediana).toBeNull();
    expect(p.uso.minutosMedios).not.toBeNull(); // 24 consultas: a média de minutos não identifica ninguém
  });

  it("sinal raro (autolesão em 2 jovens) não aparece pelo nome", () => {
    const repo = povoar(20, { alerta: "autolesao", quantosComAlerta: 2 });
    const p = calcularPainel(repo, { de: "2026-01-01", ate: "2027-12-31", hoje: HOJE });
    expect(Object.keys(p.seguranca.alertasPorSinal)).toEqual(["outros sinais"]);
    expect(p.seguranca.alertasPorCor.vermelho).toEqual({ suprimido: true });
  });

  it("nada que identifique um jovem sai no painel", () => {
    const repo = povoar(20, { alerta: "audicao", quantosComAlerta: 6 });
    const p = calcularPainel(repo, { de: "2026-01-01", ate: "2027-12-31", hoje: HOJE });
    const texto = JSON.stringify(p);
    expect(texto).not.toMatch(/Jovem\d/);
    for (const c of repo.dadosAgregaveis().criancas) {
      expect(texto).not.toContain(c.id);
      expect(texto).not.toContain(c.nascimento);
    }
    expect(p.seguranca.alertasPorSinal.audicao).toEqual({ valor: 6 });
  });

  it("abandono: começou e sumiu há mais de 14 dias", () => {
    const repo = povoar(10, { consultas: 3 }); // última consulta em 3/2
    const p = calcularPainel(repo, { de: "2027-02-01", ate: "2027-02-28", hoje: HOJE });
    expect(p.uso.abandono).toEqual({ valor: 1, base: 10 });
  });
});
