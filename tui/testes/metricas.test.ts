/** Latência e custo por consulta (aceite da Fase 1). */
import { describe, it, expect } from "vitest";
import { MedidorDaConsulta } from "../src/metricas/consulta.js";
import { Repositorio } from "../src/armazenamento/repositorio.js";
import { calcularPainel } from "../src/painel/indicadores.js";

describe("Medidor da consulta", () => {
  it("soma tokens e calcula o custo pela tabela", () => {
    const m = new MedidorDaConsulta("claude-opus-5-5");
    m.registrarChamada({ input_tokens: 1000, output_tokens: 200, cache_read_input_tokens: 10_000, cache_creation_input_tokens: 0 }, 900);
    m.registrarChamada({ input_tokens: 500, output_tokens: 100, cache_read_input_tokens: 10_000 }, 1500);
    m.registrarTranscricao(1300);
    const r = m.resumo();
    expect(r.chamadas).toBe(2);
    expect(r.tokens).toEqual({ entrada: 1500, saida: 300, leituraCache: 20_000, escritaCache: 0 });
    // 1500×4 + 300×20 + 20000×0,2 = 16000 → US$ 0,016
    expect(r.custoUSD).toBeCloseTo(0.016, 6);
    expect(r.primeiraFalaMs).toEqual({ mediana: 1500, p90: 1500, n: 2 });
    expect(r.transcricaoMs.n).toBe(1);
  });
  it("modelo fora da tabela não inventa custo", () => {
    expect(new MedidorDaConsulta("outro").resumo().custoUSD).toBeNull();
  });
  it("o painel só mostra custo e tempo com 5 consultas medidas ou mais", () => {
    const repo = new Repositorio();
    const c = repo.criarCrianca({ apelido: "X", nascimento: "2013-01", falar: "geral", linguasDaCasa: [] });
    const medir = (n: number) => {
      for (let i = 0; i < n; i++) {
        const s = repo.abrirSessao({ criancaId: c.id, data: `2026-12-0${i + 1}`, diaDeMedir: false });
        const m = new MedidorDaConsulta("claude-opus-5-5");
        m.registrarChamada({ input_tokens: 10_000, output_tokens: 1000 }, 1000 + i * 100);
        m.registrarTranscricao(1200);
        repo.atualizarSessao(s.id, { estado: "encerrada", metricas: m.resumo(), minutosAtivos: 30 });
      }
    };
    medir(4);
    const antes = calcularPainel(repo, { de: "2026-12-01", ate: "2026-12-31", hoje: new Date("2026-12-20T12:00:00Z") });
    expect(antes.custoELatencia.custoMedioPorConsultaUSD).toBeNull();
    medir(1);
    const depois = calcularPainel(repo, { de: "2026-12-01", ate: "2026-12-31", hoje: new Date("2026-12-20T12:00:00Z") });
    expect(depois.custoELatencia.custoMedioPorConsultaUSD).toBeCloseTo(0.06, 6);
    expect(depois.custoELatencia.primeiraFalaMedianaMs).toBe(1100); // 1000, 1000, 1100, 1200, 1300
    expect(depois.custoELatencia.transcricaoMedianaMs).toBe(1200);
  });
});
