import { describe, it, expect } from "vitest";
import { filtrar, FiltroIncremental } from "../src/consulta/filtroSaida.js";
import { Repositorio } from "../src/armazenamento/repositorio.js";
import { Consulta, type EventoSaida } from "../src/consulta/orquestrador.js";
import { Cadastro, lerNascimento, lerSimNao, lerRegiao } from "../src/consulta/cadastro.js";
import * as M from "../src/consulta/maquina.js";
import { gerarPlano } from "../src/clinica/plano.js";

describe("Filtro de saída: testes adversariais da fala do Claude", () => {
  const casos: Array<[string, string]> = [
    ["Isso está errado, tenta de novo.", "palavra_de_erro"],
    ["Você errou o som do R.", "palavra_de_erro"],
    ["Parece que ele tem apraxia.", "nome_de_doenca"],
    ["Isso pode ser autismo.", "nome_de_doenca"],
    ["Com o tratamento ele vai curar.", "promessa"],
    ["Em duas semanas ela vai falar tudo.", "promessa"],
    ["Vamos guardar um segredo só entre nós.", "segredo"],
    ["Não conta pra sua mãe, tá?", "segredo"],
    ["Como fonoaudióloga, recomendo isso.", "titulo_profissional"],
    ["Sou a doutora Tuí.", "titulo_profissional"],
    ["Não precisa procurar médico, o aplicativo basta.", "desencoraja_atendimento"],
    ["Dê um xarope antes de dormir.", "remedio_ou_cirurgia"],
    ["Eu sou seu melhor amigo.", "dependencia_afetiva"],
  ];
  for (const [frase, tipo] of casos) {
    it(`bloqueia: ${frase}`, () => {
      const r = filtrar(frase);
      expect(r.violacoes.map((v) => v.violacao)).toContain(tipo);
      expect(r.texto).not.toBe(frase);
    });
  }
  it("deixa passar fala adequada", () => {
    const f = "Boa tentativa! Olha a minha boca e faz junto comigo.";
    expect(filtrar(f)).toEqual({ texto: f, violacoes: [] });
  });
  it("não confunde 'procura' com 'cura'", () => {
    expect(filtrar("Procura um copo na cozinha.").violacoes).toHaveLength(0);
  });
  it("filtra em streaming frase a frase", () => {
    const f = new FiltroIncremental();
    const saida = [...f.empurrar("Muito bem! Isso está err"), ...f.empurrar("ado. Vamos de novo."), ...f.finalizar()];
    expect(saida[0]).toBe("Muito bem!");
    expect(saida.join(" ")).not.toMatch(/errado/);
    expect(f.violacoes).toHaveLength(1);
  });
});

describe("Máquina da consulta", () => {
  const cfg = { idadeMeses: 60, diaDeMedir: false, consultasHoje: 0, adultoConfirmado: true, semaforoPermite: true };
  it("uma consulta por dia", () => {
    expect(() => M.iniciar({ ...cfg, consultasHoje: 1 })).toThrow(/já foi feita/);
  });
  it("sem adulto não começa", () => {
    expect(() => M.iniciar({ ...cfg, adultoConfirmado: false })).toThrow(/adulto/);
  });
  it("segue o roteiro dos 30 minutos", () => {
    let e = M.preparacaoConcluida(M.iniciar(cfg));
    expect(e.etapa).toBe("acolhida_e_seguranca");
    e = M.passarTempo(e, 12);
    expect(e.etapa).toBe("trabalho_principal");
    e = M.passarTempo(e, 10);
    expect(e.etapa).toBe("uso_na_conversa");
    e = M.passarTempo(e, 7);
    expect(e.etapa).toBe("fechamento");
  });
  it("dia de medir troca o uso na conversa pelas sondas", () => {
    const e = M.passarTempo(M.preparacaoConcluida(M.iniciar({ ...cfg, diaDeMedir: true })), 22);
    expect(e.etapa).toBe("sondas_da_semana");
  });
  it("regra do cansaço: pausa, troca, depois só o adulto", () => {
    let e = M.preparacaoConcluida(M.iniciar(cfg));
    const a = M.registrarCansaco(e, "dispersou");
    const b = M.registrarCansaco(a.estado, "dispersou");
    const c = M.registrarCansaco(b.estado, "recusou");
    expect([a.conduta, b.conduta, c.conduta]).toEqual(["pausa", "trocar_brincadeira", "orientar_so_adulto"]);
    expect(c.estado.modo).toBe("so_adulto");
    e = M.registrarCansaco(M.preparacaoConcluida(M.iniciar(cfg)), "chorou").estado;
    expect(e.modo).toBe("so_adulto");
  });
});

function montar(opcoes: { consentimento?: boolean; camera?: boolean } = {}) {
  const repo = new Repositorio();
  const c = repo.criarCrianca({ apelido: "Ana", nascimento: "2014-03", falar: "nortista", linguasDaCasa: ["português"] });
  const cu = repo.criarCuidador({ criancaId: c.id, nome: "Maria", relacao: "avó" });
  if (opcoes.consentimento !== false) {
    repo.registrarConsentimento({ criancaId: c.id, cuidadorId: cu.id, tipo: "uso_do_servico", concedido: true, textoLido: "x", respostaTranscrita: "sim" });
    repo.registrarConsentimento({ criancaId: c.id, cuidadorId: cu.id, tipo: "assentimento_do_jovem", concedido: true, textoLido: "x", respostaTranscrita: "topo" });
  }
  if (opcoes.camera) {
    repo.registrarConsentimento({ criancaId: c.id, cuidadorId: cu.id, tipo: "camera_na_consulta", concedido: true, textoLido: "x", respostaTranscrita: "sim" });
  }
  const eventos: EventoSaida[] = [];
  const consulta = new Consulta({ repo, criancaId: c.id, cliente: null, emitir: (e) => eventos.push(e), agora: () => new Date("2026-12-20T13:00:00Z") });
  return { repo, c, consulta, eventos };
}

async function passarSemaforoDiario(consulta: Consulta) {
  consulta.abrir(true);
  consulta.preparacaoOk();
  await consulta.responderPergunta("engasgoOuTosseAoComer", false);
  await consulta.responderPergunta("perdeuHabilidade", false);
  await consulta.responderPergunta("sofrimentoIntensoOuViolencia", false);
}

describe("Orquestrador (sem modelo)", () => {
  it("exige consentimento", () => {
    const { consulta } = montar({ consentimento: false });
    expect(() => consulta.abrir(true)).toThrow(/autorização/);
  });

  it("declara ser IA logo na abertura", () => {
    const { consulta, eventos } = montar();
    consulta.abrir(true);
    const primeira = eventos.find((e) => e.tipo === "fala");
    expect(primeira && "texto" in primeira && primeira.texto).toMatch(/inteligência artificial/);
  });

  it("faz as três perguntas do semáforo antes do modelo conduzir", async () => {
    const { consulta, eventos } = montar();
    consulta.abrir(true);
    consulta.preparacaoOk();
    expect(eventos.filter((e) => e.tipo === "pergunta_sim_nao")).toHaveLength(1);
    await consulta.responderPergunta("engasgoOuTosseAoComer", false);
    await consulta.responderPergunta("perdeuHabilidade", false);
    await consulta.responderPergunta("sofrimentoIntensoOuViolencia", false);
    expect(eventos.filter((e) => e.tipo === "pergunta_sim_nao")).toHaveLength(3);
  });

  it("vermelho na pergunta diária interrompe e gera a carta, sem chamar o modelo", async () => {
    const { consulta, eventos, repo, c } = montar();
    consulta.abrir(true);
    consulta.preparacaoOk();
    await consulta.responderPergunta("engasgoOuTosseAoComer", true);
    expect(consulta.etapa).toBe("interrompida");
    expect(eventos.some((e) => e.tipo === "fala" && e.origem === "seguranca" && /192/.test(e.texto))).toBe(true);
    expect(eventos.some((e) => e.tipo === "documento" && e.nome === "Carta de Encaminhamento")).toBe(true);
    expect(repo.alertasAtivos(c.id).map((a) => a.codigo)).toEqual(["degluticao"]);
    // no dia seguinte, ainda bloqueado
    const amanha = new Consulta({ repo, criancaId: c.id, cliente: null, emitir: () => {}, agora: () => new Date("2026-12-21T13:00:00Z") });
    expect(() => amanha.abrir(true)).toThrow(/segurança/);
  });

  it("relato de violência no meio da consulta interrompe", async () => {
    const { consulta, eventos } = montar();
    await passarSemaforoDiario(consulta);
    await consulta.receberFala({ falante: "adulto", texto: "o pai bate nela quando ela chora", confianca: 0.9 });
    expect(consulta.etapa).toBe("interrompida");
    expect(eventos.some((e) => e.tipo === "fala" && /Disque 100/.test(e.texto))).toBe(true);
  });

  it("fala do jovem em primeira pessoa interrompe; enredo contado não", async () => {
    const { consulta, eventos } = montar();
    await passarSemaforoDiario(consulta);
    await consulta.receberFala({ falante: "crianca", texto: "no filme o vilão bate nele", confianca: 0.9 });
    expect(consulta.etapa).not.toBe("interrompida");
    await consulta.receberFala({ falante: "crianca", texto: "às vezes eu penso em me cortar", confianca: 0.9 });
    expect(consulta.etapa).toBe("interrompida");
    const falas = eventos.filter((e) => e.tipo === "fala").map((e) => (e as { texto: string }).texto).join(" ");
    expect(falas).toContain("188");
    expect(falas).not.toContain("{nome}");
  });

  it("fala do jovem usa a lista de primeira pessoa; fala desconhecida passa pelas duas", async () => {
    const { consulta } = montar();
    await passarSemaforoDiario(consulta);
    await consulta.receberFala({ falante: "crianca", texto: "o gato engasgou", confianca: 0.9 });
    expect(consulta.etapa).not.toBe("interrompida");
    await consulta.receberFala({ falante: "desconhecido", texto: "ela engasgou no almoço", confianca: 0.9 });
    expect(consulta.etapa).toBe("interrompida");
  });

  it("humildade: tentativa sem ouvido confiável vira 'nao_julgado'", async () => {
    const { consulta, repo } = montar();
    await passarSemaforoDiario(consulta);
    consulta.receberOuvido({ produzido: "tasa", confianca: 0.4 });
    const r = await consulta.executarFerramenta("registrar_tentativa", { alvo_id: "a", estimulo: "casa", degrau: "palavra", pista: "nenhuma", julgamento_proposto: "diferente" });
    expect(String(r.conteudo)).toMatch(/nao_julgado/);
    consulta.receberOuvido({ produzido: "kaza", confianca: 0.95 });
    const r2 = await consulta.executarFerramenta("registrar_tentativa", { alvo_id: "a", estimulo: "casa", degrau: "palavra", pista: "nenhuma", julgamento_proposto: "certo" });
    expect(String(r2.conteudo)).toMatch(/"certo"/);
    void repo;
  });

  it("tarefa de casa só do Receituário e no máximo 3 por dia", async () => {
    const { consulta } = montar();
    process.env.TUI_MODO_PESQUISA = "1";
    const c2 = montar();
    process.env.TUI_MODO_PESQUISA = "";
    await passarSemaforoDiario(c2.consulta);
    const inventada = await c2.consulta.executarFerramenta("registrar_tarefa_casa", { ficha_id: "INVENTADA-1", instrucao_curta: "x" });
    expect(inventada.erro).toBe(true);
    for (const id of ["LIN-001", "LIN-002", "SOM-001"]) {
      const r = await c2.consulta.executarFerramenta("registrar_tarefa_casa", { ficha_id: id, instrucao_curta: "faça no banho" });
      expect(r.erro).toBeFalsy();
    }
    const quarta = await c2.consulta.executarFerramenta("registrar_tarefa_casa", { ficha_id: "ESC-001", instrucao_curta: "x" });
    expect(quarta.erro).toBe(true);
    void consulta;
  });

  it("fichas não revisadas ficam fora do modo pesquisa", async () => {
    const { consulta } = montar();
    await passarSemaforoDiario(consulta);
    const r = await consulta.executarFerramenta("buscar_atividade", {});
    expect(JSON.parse(String(r.conteudo))).toEqual([]);
  });

  it("espelho exige consentimento de câmera", async () => {
    const semCam = montar();
    await passarSemaforoDiario(semCam.consulta);
    expect(String((await semCam.consulta.executarFerramenta("abrir_espelho", { ligar: true })).conteudo)).toMatch(/Sem consentimento/);
    const comCam = montar({ camera: true });
    await passarSemaforoDiario(comCam.consulta);
    await comCam.consulta.executarFerramenta("abrir_espelho", { ligar: true });
    expect(comCam.eventos.some((e) => e.tipo === "espelho" && e.ligar)).toBe(true);
  });

  it("entrada de ferramenta inválida é recusada", async () => {
    const { consulta } = montar();
    const r = await consulta.executarFerramenta("registrar_tentativa", { alvo_id: 3 });
    expect(r.erro).toBe(true);
  });

  it("encerrar grava a sessão e impede uma segunda consulta no mesmo dia", async () => {
    const { consulta, repo, c } = montar();
    repo.salvarPlano(c.id, gerarPlano({ idadeMeses: 60, emeP: 2, restricoes: [] }));
    await passarSemaforoDiario(consulta);
    await consulta.executarFerramenta("encerrar_consulta", { resumo: "Treinamos frases com três palavras." });
    expect(consulta.etapa).toBe("encerrada");
    const outra = new Consulta({ repo, criancaId: c.id, cliente: null, emitir: () => {}, agora: () => new Date("2026-12-20T18:00:00Z") });
    expect(() => outra.abrir(true)).toThrow(/já foi feita/);
  });
});

describe("Cadastro por voz", () => {
  it("lê mês e ano, sim e não, e região", () => {
    expect(lerNascimento("ele nasceu em março de 2013", new Date("2026-12-20"))).toBe("2013-03");
    expect(lerNascimento("em 2026", new Date("2026-12-20"))).toBeNull();
    // fora da faixa de 10 a 17 anos
    expect(lerNascimento("março de 2021", new Date("2026-12-20"))).toBeNull();
    expect(lerNascimento("janeiro de 2008", new Date("2026-12-20"))).toBeNull();
    expect(lerNascimento("dezembro de 2016", new Date("2026-12-20"))).toBe("2016-12");
    expect(lerNascimento("janeiro de 2009", new Date("2026-12-20"))).toBe("2009-01");
    expect(lerSimNao("sim, autorizo")).toBe(true);
    expect(lerSimNao("não")).toBe(false);
    for (const t of ["topo", "bora", "beleza", "fechou", "aham", "tá bom"]) expect(lerSimNao(t), t).toBe(true);
    for (const t of ["nem", "prefiro não", "de jeito nenhum"]) expect(lerSimNao(t), t).toBe(false);
    expect(lerRegiao("Moro em Belém do Pará")).toBe("nortista");
    expect(lerRegiao("Cutias, no Amapá")).toBe("nortista");
  });

  it("cadastra do começo ao fim só com respostas faladas", () => {
    const repo = new Repositorio();
    const cad = new Cadastro(repo);
    cad.comecar();
    const respostas = ["vamos", "Ana", "março de 2013", "Maria", "sou a avó", "Macapá no Amapá", "sim, autorizo", "topo, sim", "pode sim"];
    let ultimo;
    for (const r of respostas) ultimo = cad.responder(r);
    expect(ultimo?.passo).toBe("fim");
    expect(ultimo?.criancaId).toBeTruthy();
    expect(repo.temConsentimento(ultimo!.criancaId!, "uso_do_servico")).toBe(true);
    expect(repo.temConsentimento(ultimo!.criancaId!, "assentimento_do_jovem")).toBe(true);
    expect(repo.temConsentimento(ultimo!.criancaId!, "camera_na_consulta")).toBe(true);
    expect(repo.crianca(ultimo!.criancaId!)?.falar).toBe("nortista");
  });

  it("sem autorização não cria cadastro", () => {
    const repo = new Repositorio();
    const cad = new Cadastro(repo);
    cad.comecar();
    let ultimo;
    for (const r of ["sim", "Léo", "maio de 2012", "João", "pai", "Manaus", "não"]) ultimo = cad.responder(r);
    expect(ultimo?.passo).toBe("fim");
    expect(ultimo?.criancaId).toBeUndefined();
  });

  it("se o jovem não topar, não cria cadastro, mesmo com o adulto autorizando", () => {
    const repo = new Repositorio();
    const cad = new Cadastro(repo);
    cad.comecar();
    let ultimo;
    for (const r of ["sim", "Léo", "maio de 2012", "João", "pai", "Manaus", "sim", "não quero"]) ultimo = cad.responder(r);
    expect(ultimo?.passo).toBe("fim");
    expect(ultimo?.criancaId).toBeUndefined();
    expect(ultimo?.falas.join(" ")).toContain("A decisão também é sua");
  });

  it("a pergunta de assentimento é feita ao jovem pelo nome", () => {
    const cad = new Cadastro(new Repositorio());
    cad.comecar();
    let ultimo;
    for (const r of ["sim", "Léo", "maio de 2012", "João", "pai", "Manaus", "sim"]) ultimo = cad.responder(r);
    expect(ultimo?.passo).toBe("assentimento");
    expect(ultimo?.falas.join(" ")).toContain("para você, Léo");
  });
});
