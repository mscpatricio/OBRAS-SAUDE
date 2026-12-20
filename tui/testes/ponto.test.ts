import { describe, it, expect } from "vitest";
import { ModoPonto, DICAS, INTERVALO_MIN_S, type Dica } from "../src/ponto/dicas.js";
import { SessaoPonto, type EventoPonto } from "../src/ponto/sessao.js";
import { Repositorio } from "../src/armazenamento/repositorio.js";
import type { Enunciado } from "../src/clinica/linguagem.js";

const A = (texto: string, ini: number, fim = ini + 1.5): Enunciado => ({ falante: "adulto", texto, inicioSeg: ini, fimSeg: fim, confianca: 0.9 });
const C = (texto: string, ini: number, fim = ini + 1): Enunciado => ({ falante: "crianca", texto, inicioSeg: ini, fimSeg: fim, confianca: 0.9 });

function rodar(p: ModoPonto, es: Enunciado[]): Array<Dica | null> {
  return es.map((e) => p.receber(e));
}

describe("Modo Ponto: regras", () => {
  it("correção explícita → não corrigir", () => {
    const d = rodar(new ModoPonto(), [C("tato", 0), A("fala direito, é gato", 7)]);
    expect(d[1]?.id).toBe("nao_corrigir");
  });

  it("adulto emenda falas sem esperar → esperar", () => {
    const d = rodar(new ModoPonto(), [A("olha o carro", 30), A("pega o carro", 31.8), A("vamos, pega", 33.6), A("pega, filho", 35.4)]);
    expect(d[1]).toBeNull(); // duas falas seguidas ainda é normal
    expect(d.map((x) => x?.id)).toContain("esperar");
  });

  it("criança diz uma palavra e o adulto não aproveita → expandir", () => {
    const d = rodar(new ModoPonto(), [A("vamos brincar", 30), C("bola", 32), A("agora vamos guardar", 33)]);
    expect(d.at(-1)?.id).toBe("expandir");
  });

  it("adulto expande a palavra da criança → sem dica corretiva", () => {
    const d = rodar(new ModoPonto(), [A("vamos brincar", 30), C("bola", 32), A("a bola azul", 33)]);
    expect(d.at(-1)).toBeNull();
  });

  it("três perguntas seguidas → comentar em vez de perguntar", () => {
    const d = rodar(new ModoPonto(), [A("o que é isso?", 30), C("carro", 34), A("qual a cor do carro", 37), C("azul", 41), A("onde o carro azul vai?", 44)]);
    expect(d.at(-1)?.id).toBe("comentar_em_vez_de_perguntar");
  });

  it("no máximo uma dica a cada intervalo e sem repetir a mesma", () => {
    const p = new ModoPonto();
    const es: Enunciado[] = [];
    for (let t = 0; t < 120; t += 4) es.push(C("tato", t), A("fala direito", t + 1.5));
    const dicas = rodar(p, es).filter((d): d is Dica => d !== null);
    expect(dicas.filter((d) => d.corretiva).length).toBeLessThanOrEqual(Math.ceil(120 / INTERVALO_MIN_S));
    expect(dicas.filter((d) => d.id === "nao_corrigir").length).toBeLessThanOrEqual(2);
  });

  it("só falas da lista aprovada; {palavra} só da lista do plano", () => {
    const p = new ModoPonto({ palavrasPermitidas: ["casa", "copo"] });
    const dicas = rodar(p, [A("vamos brincar de carrinho", 0), A("olha que legal", 60), A("vruum vruum", 130)]).filter(Boolean) as Dica[];
    const aprovados = Object.values(DICAS).map((d) => d.texto);
    for (const d of dicas) {
      const modelo = aprovados.find((t) => (t.includes("{palavra}") ? d.texto.startsWith(t.split("{palavra}")[0]!) : t === d.texto));
      expect(modelo, d.texto).toBeDefined();
      if (d.id === "modelar_palavra") expect(["casa", "copo"].some((w) => d.texto.includes(w))).toBe(true);
    }
    expect(dicas.some((d) => d.id === "modelar_palavra")).toBe(true);
  });

  it("jovem: pedir calma ou interromper vira dica amiga da fluência", () => {
    const p1 = new ModoPonto();
    p1.receber(C("eu fui no no no", 0, 3)); // reforço; a próxima dica respeita o espaço mínimo
    expect(p1.receber(A("calma, respira", 8.5))?.id).toBe("nao_pedir_calma");
    const p2 = new ModoPonto();
    p2.receber(A("como foi o treino", 0, 1.5));
    p2.receber(C("ontem no treino o técnico falou que", 2, 6));
    expect(p2.receber(A("que você vai jogar", 5, 7))?.id).toBe("nao_interromper");
  });

  it("dicas falam do jovem, não de criança pequena", () => {
    for (const d of Object.values(DICAS)) expect(d.texto).not.toMatch(/\bela\b|brinc|certinh/i);
  });

  it("decide rápido (tempo de conversa)", () => {
    const p = new ModoPonto();
    const t0 = performance.now();
    for (let i = 0; i < 1000; i++) p.receber(i % 2 ? A("o que é isso?", i * 3) : C("bola", i * 3));
    expect((performance.now() - t0) / 1000).toBeLessThan(5); // < 5 ms por enunciado, com folga
  });
});

describe("Modo Ponto: sessão", () => {
  function montar() {
    const repo = new Repositorio();
    const c = repo.criarCrianca({ apelido: "Léo", nascimento: "2012-01", falar: "geral", linguasDaCasa: [] });
    const cu = repo.criarCuidador({ criancaId: c.id, nome: "Pai", relacao: "pai" });
    repo.registrarConsentimento({ criancaId: c.id, cuidadorId: cu.id, tipo: "uso_do_servico", concedido: true, textoLido: "x", respostaTranscrita: "sim" });
    repo.registrarConsentimento({ criancaId: c.id, cuidadorId: cu.id, tipo: "assentimento_do_jovem", concedido: true, textoLido: "x", respostaTranscrita: "topo" });
    return { repo, c };
  }

  it("semáforo vem antes da dica e interrompe", () => {
    const { repo, c } = montar();
    const ev: EventoPonto[] = [];
    const s = new SessaoPonto({ repo, criancaId: c.id, emitir: (e) => ev.push(e), relogio: () => 0 });
    s.abrir();
    s.receberFala({ falante: "adulto", texto: "ele engasga toda vez que come", confianca: 0.9 });
    expect(ev.some((e) => e.tipo === "alerta")).toBe(true);
    expect(ev.at(-1)).toMatchObject({ tipo: "fim", motivo: "interrompida" });
    expect(repo.interacoesPonto(c.id)).toHaveLength(1);
  });

  it("sem consentimento não abre", () => {
    const repo = new Repositorio();
    const c = repo.criarCrianca({ apelido: "Léo", nascimento: "2012-01", falar: "geral", linguasDaCasa: [] });
    expect(() => new SessaoPonto({ repo, criancaId: c.id, emitir: () => {} }).abrir()).toThrow(/autorização/);
  });

  it("guarda o resumo da interação ao encerrar", () => {
    const { repo, c } = montar();
    let ms = 0;
    const ev: EventoPonto[] = [];
    const s = new SessaoPonto({ repo, criancaId: c.id, emitir: (e) => ev.push(e), relogio: () => ms });
    s.abrir();
    for (let i = 0; i < 6; i++) {
      ms += 3000; s.receberFala({ falante: "adulto", texto: "olha o carro", confianca: 0.9 });
      ms += 3000; s.receberFala({ falante: "crianca", texto: "carro", confianca: 0.9 });
    }
    s.encerrar();
    const r = repo.interacoesPonto(c.id)[0]!.resumo as { enunciados: number; interacao: { turnosDeConversa: number } };
    expect(r.enunciados).toBe(12);
    expect(r.interacao.turnosDeConversa).toBeGreaterThan(5);
  });
});
