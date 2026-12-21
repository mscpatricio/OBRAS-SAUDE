/** Retaguarda humana: sinal vermelho de família que aceitou vai para a fila do município. */
import { describe, it, expect } from "vitest";
import { Repositorio } from "../src/armazenamento/repositorio.js";
import { Cadastro, lerTelefone, FRASE_AVISO_A_REDE } from "../src/consulta/cadastro.js";
import { filaDaRetaguarda, contatoNoPrazo, PedidoDeAcao } from "../src/retaguarda/fila.js";
import { CONDUTAS, type Alerta } from "../src/clinica/semaforo.js";
import { calcularPainel } from "../src/painel/indicadores.js";

const RESPOSTAS = ["vamos", "Ana", "março de 2013", "Maria", "sou a avó", "Macapá no Amapá", "sim, autorizo", "topo, sim", "pode sim"];

function alerta(codigo: Alerta["codigo"], cor: Alerta["cor"]): Alerta {
  return { codigo, cor, urgencia: "agora", fonte: "fala", evidencia: "frase do adulto", fala: CONDUTAS[codigo].fala, encaminharPara: ["CAPS IJ"], restricoes: [], regrasVersao: "t" };
}

function cadastrar(repo: Repositorio, telefone?: string) {
  const cad = new Cadastro(repo);
  const falas: string[] = [...cad.comecar().falas];
  let ultimo;
  for (const r of [...RESPOSTAS, ...(repo.retaguardaLigada ? [telefone ?? "não"] : [])]) {
    ultimo = cad.responder(r);
    falas.push(...ultimo.falas);
  }
  return { criancaId: ultimo!.criancaId!, passo: ultimo!.passo, falas: falas.join(" ") };
}

describe("Cadastro com a retaguarda", () => {
  it("desligada: o termo não fala em aviso à rede e não pede telefone", () => {
    const repo = new Repositorio();
    const r = cadastrar(repo);
    expect(r.passo).toBe("fim");
    expect(r.falas).not.toContain(FRASE_AVISO_A_REDE);
    expect(r.falas).not.toMatch(/telefone/);
    expect(repo.temConsentimento(r.criancaId, "aviso_a_rede")).toBe(false);
    expect(repo.crianca(r.criancaId)?.municipio).toBe("Macapá no Amapá");
  });

  it("ligada: o termo e o assentimento avisam antes, e o telefone fica guardado", () => {
    const repo = new Repositorio();
    repo.retaguardaLigada = true;
    const r = cadastrar(repo, "96, 9 8123 4567");
    expect(r.passo).toBe("fim");
    expect(r.falas).toContain(FRASE_AVISO_A_REDE);
    expect(r.falas).toContain("um profissional da saúde da sua cidade vai ser avisado");
    expect(repo.temConsentimento(r.criancaId, "aviso_a_rede")).toBe(true);
    expect(repo.cuidadores(r.criancaId)[0]?.telefone).toBe("96981234567");
  });

  it("o telefone é opcional", () => {
    const repo = new Repositorio();
    repo.retaguardaLigada = true;
    const r = cadastrar(repo, "não, prefiro não");
    expect(r.passo).toBe("fim");
    expect(repo.cuidadores(r.criancaId)[0]?.telefone).toBeUndefined();
  });

  it("lê telefones falados e recusa números incompletos", () => {
    expect(lerTelefone("(96) 98123-4567")).toBe("96981234567");
    expect(lerTelefone("+55 96 3222-1111")).toBe("9632221111");
    expect(lerTelefone("123")).toBeNull();
  });
});

describe("Fila da retaguarda", () => {
  function montar(aceitou: boolean) {
    const repo = new Repositorio();
    repo.retaguardaLigada = true;
    const c = repo.criarCrianca({ apelido: "Lia", nascimento: "2012-03", falar: "geral", linguasDaCasa: [], municipio: "Macapá" });
    const u = repo.criarCuidador({ criancaId: c.id, nome: "Rosa", relacao: "avó", telefone: "96981234567" });
    if (aceitou) repo.registrarConsentimento({ criancaId: c.id, cuidadorId: u.id, tipo: "aviso_a_rede", concedido: true, textoLido: "x", respostaTranscrita: "sim" });
    return { repo, c };
  }

  it("só sinais vermelhos, e só de quem aceitou", () => {
    const sim = montar(true);
    sim.repo.registrarAlertas(sim.c.id, [alerta("protecao", "vermelho"), alerta("bullying", "amarelo")]);
    const fila = filaDaRetaguarda(sim.repo);
    expect(fila).toHaveLength(1);
    expect(fila[0]).toMatchObject({ codigo: "protecao", estado: "aguardando", jovem: { apelido: "Lia", municipio: "Macapá" } });
    expect(fila[0]?.adultos[0]?.telefone).toBe("96981234567");
    expect(fila[0]?.orientacaoDada).toBe(CONDUTAS.protecao.fala.replaceAll("{nome}", "Lia"));
    expect(fila[0]?.orientacaoDada).not.toContain("{nome}");

    const nao = montar(false);
    nao.repo.registrarAlertas(nao.c.id, [alerta("protecao", "vermelho")]);
    expect(filaDaRetaguarda(nao.repo)).toHaveLength(0);
  });

  it("com o servidor desligado, nada vai para a fila mesmo com consentimento", () => {
    const { repo, c } = montar(true);
    repo.retaguardaLigada = false;
    repo.registrarAlertas(c.id, [alerta("autolesao", "vermelho")]);
    expect(filaDaRetaguarda(repo)).toHaveLength(0);
  });

  it("registra contato, marca atraso depois de 24 h e conclui", () => {
    const { repo, c } = montar(true);
    repo.registrarAlertas(c.id, [alerta("autolesao", "vermelho")]);
    const [item] = filaDaRetaguarda(repo);
    const depois = new Date(Date.parse(item!.em) + 30 * 3_600_000);
    expect(filaDaRetaguarda(repo, depois)[0]?.atrasado).toBe(true);

    expect(repo.registrarAcaoDaRetaguarda(item!.alertaId, "sem_contato", "Ana Souza", undefined, depois)).toBe(true);
    expect(filaDaRetaguarda(repo, depois)[0]).toMatchObject({ estado: "aguardando", atrasado: true });
    repo.registrarAcaoDaRetaguarda(item!.alertaId, "contato_feito", "Ana Souza", "Família vai ao CAPS IJ amanhã", depois);
    expect(filaDaRetaguarda(repo, depois)[0]).toMatchObject({ estado: "em_contato", atrasado: false });
    repo.registrarAcaoDaRetaguarda(item!.alertaId, "concluido", "Ana Souza", undefined, depois);
    expect(filaDaRetaguarda(repo, depois)[0]?.estado).toBe("concluido");
    expect(repo.auditoriaDe(c.id).filter((a) => a.tipo === "retaguarda_acao")).toHaveLength(3);
    expect(repo.registrarAcaoDaRetaguarda("nao-existe", "concluido", "Ana")).toBe(false);
  });

  it("mede contato em até 24 h e o painel só mostra com 5 casos ou mais", () => {
    const { repo, c } = montar(true);
    repo.registrarAlertas(c.id, [alerta("protecao", "vermelho")]);
    for (let i = 0; i < 5; i++) {
      const outro = repo.criarCrianca({ apelido: `J${i}`, nascimento: "2011-01", falar: "geral", linguasDaCasa: [] });
      const u = repo.criarCuidador({ criancaId: outro.id, nome: "M", relacao: "mãe" });
      repo.registrarConsentimento({ criancaId: outro.id, cuidadorId: u.id, tipo: "aviso_a_rede", concedido: true, textoLido: "x", respostaTranscrita: "sim" });
      repo.registrarAlertas(outro.id, [alerta("autolesao", "vermelho")]);
    }
    const fila = filaDaRetaguarda(repo);
    fila.forEach((it, i) => {
      const horas = i < 5 ? 2 : 40;
      repo.registrarAcaoDaRetaguarda(it.alertaId, "contato_feito", "Ana", undefined, new Date(Date.parse(it.em) + horas * 3_600_000));
    });
    expect(contatoNoPrazo(repo, () => true)).toEqual({ casos: 6, noPrazo: 5 });
    const dia = fila[0]!.em.slice(0, 10);
    // 5 de 6: a diferença (1) é pequena demais para mostrar
    expect(calcularPainel(repo, { de: dia, ate: dia }).seguranca.contatoEm24h).toEqual({ suprimido: true });
  });

  it("o pedido de ação exige nome do profissional e ação conhecida", () => {
    expect(PedidoDeAcao.safeParse({ alertaId: "a", acao: "contato_feito", profissional: "Ana" }).success).toBe(true);
    expect(PedidoDeAcao.safeParse({ alertaId: "a", acao: "apagar", profissional: "Ana" }).success).toBe(false);
    expect(PedidoDeAcao.safeParse({ alertaId: "a", acao: "concluido", profissional: " " }).success).toBe(false);
  });

  it("apagar os dados do jovem leva a fila e o telefone junto", () => {
    const { repo, c } = montar(true);
    repo.registrarAlertas(c.id, [alerta("protecao", "vermelho")]);
    repo.eliminarDadosDoJovem(c.id);
    expect(filaDaRetaguarda(repo)).toHaveLength(0);
    expect(JSON.stringify(repo.exportarDadosDoJovem(c.id) ?? {})).not.toContain("96981234567");
  });
});
