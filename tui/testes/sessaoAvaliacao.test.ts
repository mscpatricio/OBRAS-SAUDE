import { describe, it, expect } from "vitest";
import { Repositorio } from "../src/armazenamento/repositorio.js";
import { ConsultaDeAvaliacao, precisaDeAvaliacao, type EventoAvaliacao } from "../src/avaliacao/sessao.js";
import { passoAtual } from "../src/avaliacao/protocolo.js";
import { ErroConsulta } from "../src/consulta/maquina.js";

function montar() {
  const repo = new Repositorio();
  const c = repo.criarCrianca({ apelido: "Bia", nascimento: "2014-06", falar: "geral", linguasDaCasa: ["português"] });
  const cu = repo.criarCuidador({ criancaId: c.id, nome: "Mãe", relacao: "mãe" });
  repo.registrarConsentimento({ criancaId: c.id, cuidadorId: cu.id, tipo: "uso_do_servico", concedido: true, textoLido: "x", respostaTranscrita: "sim" });
  repo.registrarConsentimento({ criancaId: c.id, cuidadorId: cu.id, tipo: "assentimento_do_jovem", concedido: true, textoLido: "x", respostaTranscrita: "topo" });
  return { repo, c };
}

function abrirNoDia(repo: Repositorio, criancaId: string, dia: string) {
  const eventos: EventoAvaliacao[] = [];
  let ms = 0;
  const a = new ConsultaDeAvaliacao({ repo, criancaId, emitir: (e) => eventos.push(e), agora: () => new Date(`${dia}T10:00:00Z`), relogio: () => ms });
  return { a, eventos, avancar: (s: number) => (ms += s * 1000) };
}

/** Responde o passo atual como uma família sem sinais de risco, sem ouvido clínico. */
function responderTudo(a: ConsultaDeAvaliacao, eventos: EventoAvaliacao[], avancar: (s: number) => void) {
  for (let i = 0; i < 400; i++) {
    const fim = eventos.find((e) => e.tipo === "fim");
    if (fim) return fim;
    avancar(2);
    const pend = [...eventos].reverse().find((e) => e.tipo === "pergunta_sim_nao" || e.tipo === "passo");
    const p = passoAtual(a.estadoAtual);
    if (pend?.tipo === "pergunta_sim_nao" && pend.campo !== "passo") {
      eventos.length = 0;
      a.responderPergunta(pend.campo, false);
      continue;
    }
    eventos.length = 0;
    if (!p) break;
    switch (p.tipo) {
      case "sim_nao": a.responderPergunta("passo", p.item.respostaDeRisco === undefined ? true : !p.item.respostaDeRisco); break;
      case "comando": a.receberFala({ falante: "crianca", texto: p.comando.aceitas[0]!, confianca: 0.9 }); break;
      case "aberta": a.receberFala({ falante: p.item.para === "jovem" ? "crianca" : "adulto", texto: "falar sem travar na apresentação", confianca: 0.9 }); break;
      case "nomeacao": a.receberFala({ falante: "crianca", texto: p.estimulo.palavra, confianca: 0.9 }); break;
      case "estimulabilidade": a.semResposta(); break;
      case "discriminacao": a.receberEscolha(p.par.falada); break;
      case "medida_audio": a.receberMedida(1, 0.9); break;
      case "amostra":
        for (let k = 0; k < 25; k++) {
          a.receberFala({ falante: "adulto", texto: "e depois", confianca: 0.9 });
          avancar(2);
          a.receberFala({ falante: "crianca", texto: "aí o time virou o jogo no último minuto e todo mundo comemorou", confianca: 0.9 });
          avancar(3);
        }
        a.fimDaAmostra();
        break;
      case "consciencia": a.receberFala({ falante: "crianca", texto: p.item.resposta, confianca: 0.9 }); break;
    }
  }
  return eventos.find((e) => e.tipo === "fim");
}

describe("consulta de avaliação", () => {
  it("sem consentimento, sem adulto ou segunda vez no dia: não abre", () => {
    const repo = new Repositorio();
    const c = repo.criarCrianca({ apelido: "Bia", nascimento: "2014-06", falar: "geral", linguasDaCasa: [] });
    expect(() => abrirNoDia(repo, c.id, "2026-12-20").a.abrir(true)).toThrow(ErroConsulta);
    const m = montar();
    expect(() => abrirNoDia(m.repo, m.c.id, "2026-12-20").a.abrir(false)).toThrow(/adulto/);
  });

  it("começa pelas três perguntas de segurança, e um sim vermelho para tudo", () => {
    const { repo, c } = montar();
    const { a, eventos } = abrirNoDia(repo, c.id, "2026-12-20");
    a.abrir(true);
    a.preparacaoOk();
    const perguntas = eventos.filter((e) => e.tipo === "pergunta_sim_nao");
    expect(perguntas[0]).toMatchObject({ campo: "diario:engasgoOuTosseAoComer" });
    eventos.length = 0;
    a.responderPergunta("diario:engasgoOuTosseAoComer", true);
    expect(eventos.some((e) => e.tipo === "alerta")).toBe(true);
    expect(eventos.at(-1)).toMatchObject({ tipo: "fim", motivo: "interrompida" });
    expect(repo.alertasAtivos(c.id).map((x) => x.codigo)).toContain("degluticao");
  });

  it("resposta de risco na anamnese para na hora, sem esperar o fim da avaliação", () => {
    const { repo, c } = montar();
    const { a, eventos } = abrirNoDia(repo, c.id, "2026-12-20");
    a.abrir(true);
    a.preparacaoOk();
    for (const campo of ["diario:engasgoOuTosseAoComer", "diario:perdeuHabilidade", "diario:sofrimentoIntensoOuViolencia"]) a.responderPergunta(campo, false);
    for (let g = 0; !(passoAtual(a.estadoAtual)?.tipo === "sim_nao" && (passoAtual(a.estadoAtual) as { item: { id: string } }).item.id === "A02"); g++) {
      if (g > 20) throw new Error("não chegou em A02");
      a.responderPergunta("passo", true);
    }
    eventos.length = 0;
    a.responderPergunta("passo", false); // "come sem engasgar?" → não
    expect(eventos.some((e) => e.tipo === "alerta")).toBe(true);
    expect(eventos.at(-1)).toMatchObject({ tipo: "fim", motivo: "interrompida" });
  });

  it("fala de risco do adulto no meio da prova interrompe", () => {
    const { repo, c } = montar();
    const { a, eventos } = abrirNoDia(repo, c.id, "2026-12-20");
    a.abrir(true);
    a.preparacaoOk();
    for (const campo of ["diario:engasgoOuTosseAoComer", "diario:perdeuHabilidade", "diario:sofrimentoIntensoOuViolencia"]) a.responderPergunta(campo, false);
    eventos.length = 0;
    a.receberFala({ falante: "adulto", texto: "o pai bate nele com cinto", confianca: 0.9 });
    expect(eventos.some((e) => e.tipo === "alerta")).toBe(true);
    expect(eventos.at(-1)).toMatchObject({ tipo: "fim", motivo: "interrompida" });
  });

  it("três dias, uma consulta por dia, termina com perfil e plano", () => {
    const { repo, c } = montar();
    expect(precisaDeAvaliacao(repo, c.id)).toBe(true);
    const motivos: string[] = [];
    for (const dia of ["2026-12-20", "2026-12-21", "2026-12-22"]) {
      const { a, eventos, avancar } = abrirNoDia(repo, c.id, dia);
      a.abrir(true);
      a.preparacaoOk();
      const fim = responderTudo(a, eventos, avancar);
      motivos.push(fim?.tipo === "fim" ? fim.motivo : "nenhum");
      expect(() => abrirNoDia(repo, c.id, dia).a.abrir(true)).toThrow(/já foi feita/);
    }
    expect(motivos).toEqual(["dia_da_avaliacao_concluido", "dia_da_avaliacao_concluido", "avaliacao_concluida"]);
    const reg = repo.avaliacao(c.id)!;
    expect(reg.consolidacao).toBeDefined();
    // sem ouvido clínico, ninguém julga a pronúncia
    expect(reg.consolidacao!.hipoteses.some((h) => h.regra === "H-DADOS-01")).toBe(true);
    expect(repo.planoAtual(c.id)).toBeDefined();
    expect(precisaDeAvaliacao(repo, c.id)).toBe(false);
  });

  it("jovem cansado: para por hoje e retoma do mesmo passo no dia seguinte", () => {
    const { repo, c } = montar();
    let s = abrirNoDia(repo, c.id, "2026-12-20");
    s.a.abrir(true);
    s.a.preparacaoOk();
    for (const campo of ["diario:engasgoOuTosseAoComer", "diario:perdeuHabilidade", "diario:sofrimentoIntensoOuViolencia"]) s.a.responderPergunta(campo, false);
    s.a.responderPergunta("passo", true);
    s.a.responderPergunta("passo", true);
    const indice = s.a.estadoAtual.indice;
    s.a.pararPorHoje();
    s = abrirNoDia(repo, c.id, "2026-12-21");
    s.a.abrir(true);
    expect(s.a.estadoAtual.dia).toBe(1);
    expect(s.a.estadoAtual.indice).toBe(indice);
  });

  it("pergunta aberta ao jovem só aceita a fala do jovem; a resposta dele passa pelo semáforo em primeira pessoa", () => {
    const { repo, c } = montar();
    const { a, eventos, avancar } = abrirNoDia(repo, c.id, "2026-12-20");
    a.abrir(true);
    a.preparacaoOk();
    for (const campo of ["diario:engasgoOuTosseAoComer", "diario:perdeuHabilidade", "diario:sofrimentoIntensoOuViolencia"]) a.responderPergunta(campo, false);
    for (let guarda = 0; ; guarda++) {
      if (guarda > 100) throw new Error("não chegou em B03");
      const p = passoAtual(a.estadoAtual)!;
      if (p.tipo === "aberta" && p.item.para === "jovem") break;
      avancar(1);
      if (p.tipo === "sim_nao") a.responderPergunta("passo", p.item.respostaDeRisco === undefined ? true : !p.item.respostaDeRisco);
      else if (p.tipo === "aberta") a.receberFala({ falante: "adulto", texto: "nada", confianca: 0.9 });
    }
    const indice = a.estadoAtual.indice;
    a.receberFala({ falante: "adulto", texto: "ele quer falar melhor", confianca: 0.9 });
    expect(a.estadoAtual.indice).toBe(indice);
    eventos.length = 0;
    a.receberFala({ falante: "crianca", texto: "às vezes eu penso em me matar", confianca: 0.9 });
    expect(eventos.some((e) => e.tipo === "alerta" && e.codigos.includes("autolesao"))).toBe(true);
    expect(eventos.at(-1)).toMatchObject({ tipo: "fim", motivo: "interrompida" });
  });

  it("a figura não mostra a palavra escrita antes da terceira tentativa", () => {
    const { repo, c } = montar();
    const { a, eventos, avancar } = abrirNoDia(repo, c.id, "2026-12-20");
    a.abrir(true);
    a.preparacaoOk();
    for (const campo of ["diario:engasgoOuTosseAoComer", "diario:perdeuHabilidade", "diario:sofrimentoIntensoOuViolencia"]) a.responderPergunta(campo, false);
    for (let guarda = 0; passoAtual(a.estadoAtual)?.tipo !== "nomeacao"; guarda++) {
      if (guarda > 200) throw new Error("não chegou na nomeação");
      const p = passoAtual(a.estadoAtual)!;
      avancar(1);
      if (p.tipo === "sim_nao") a.responderPergunta("passo", p.item.respostaDeRisco === undefined ? true : !p.item.respostaDeRisco);
      else if (p.tipo === "aberta") a.receberFala({ falante: p.item.para === "jovem" ? "crianca" : "adulto", texto: "nada", confianca: 0.9 });
      else a.receberMedida(1, 1);
    }
    eventos.length = 0;
    a.semResposta(); // pista
    a.semResposta(); // modelo
    const figuras = eventos.filter((e) => e.tipo === "passo" && e.modo === "figura") as Array<{ palavra?: string }>;
    expect(figuras[0]!.palavra).toBeUndefined();
    expect(figuras[1]!.palavra).toBeDefined();
  });
});
