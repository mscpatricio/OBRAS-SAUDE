import { describe, it, expect } from "vitest";
import { segmentar, compararPalavra, calcularPCC, mapear, FALARES, type Producao } from "../src/clinica/fonologia.js";
import { extensaoMediaEnunciado, indiceInteracao, medirFluencia, type Enunciado } from "../src/clinica/linguagem.js";
import { gerarPlano } from "../src/clinica/plano.js";
import { decidir, type Ciclo } from "../src/clinica/decisao.js";
import { avaliarSemaforo } from "../src/clinica/semaforo.js";

const p = (alvo: string, produzido: string, confianca = 0.9): Producao => ({ alvo, produzido, confianca });

describe("Fonologia", () => {
  it("segmenta africadas e marca distorção", () => {
    expect(segmentar("tʃiva")).toEqual(["tʃ", "i", "v", "a"]);
    expect(segmentar("s*apu")).toEqual(["s*", "a", "p", "u"]);
  });

  it("frontalização de velares: casa → tasa", () => {
    const c = compararPalavra(p("kaza", "taza"));
    expect(c[0]).toMatchObject({ alvo: "k", produzido: "t", resultado: "substituido", processo: "frontalizacao_de_velares" });
    expect(c[1]).toMatchObject({ alvo: "z", resultado: "correto" });
  });

  it("redução de encontro: prato → pato", () => {
    const c = compararPalavra(p("pɾatu", "patu"));
    const r = c.find((x) => x.alvo === "ɾ");
    expect(r).toMatchObject({ resultado: "omitido", processo: "reducao_de_encontro_consonantal", posicao: "onset_complexo" });
  });

  it("sotaque não é erro: S chiado em coda no falar nortista", () => {
    const geral = compararPalavra(p("pasta", "paʃta"), FALARES.geral);
    const norte = compararPalavra(p("pasta", "paʃta"), FALARES.nortista);
    expect(geral[1]?.resultado).toBe("substituido");
    expect(norte[1]?.resultado).toBe("variacao");
  });

  it("R final apagado e R forte regional contam como variação", () => {
    expect(compararPalavra(p("falaɾ", "fala")).at(-1)?.resultado).toBe("variacao");
    expect(compararPalavra(p("ʁatu", "hatu"))[0]?.resultado).toBe("variacao");
  });

  it("PCC conta distorção como erro e PCC-R como acerto", () => {
    const r = calcularPCC([p("sapu", "s*apu")]);
    expect(r.total).toBe(2);
    expect(r.pcc).toBe(50);
    expect(r.pccR).toBe(100);
  });

  it("humildade: produção com confiança baixa não entra no índice", () => {
    const r = calcularPCC([p("kaza", "taza", 0.4), p("bola", "bola")]);
    expect(r.descartadas).toBe(1);
    expect(r.pcc).toBe(100);
  });

  it("mapa marca processo atípico e som com poucas tentativas como incerto", () => {
    const m = mapear([p("tatu", "kaku"), p("dadu", "gagu"), p("tela", "kela"), p("ʎa", "ʎa")], 60);
    const post = m.processos.find((x) => x.processo === "posteriorizacao");
    expect(post?.atipico).toBe(true);
    expect(m.inventario.find((i) => i.som === "ʎ")?.status).toBe("incerto");
  });
});

describe("Linguagem e interação", () => {
  const e = (falante: "adulto" | "crianca", texto: string, ini: number, fim: number): Enunciado => ({ falante, texto, inicioSeg: ini, fimSeg: fim, confianca: 0.9 });

  it("EME-p ignora imitação imediata e 'sim' isolado", () => {
    const r = extensaoMediaEnunciado([
      e("adulto", "olha o carro", 0, 1),
      e("crianca", "olha o carro", 1.5, 2.5),
      e("crianca", "carro azul grande", 3, 4),
      e("crianca", "sim", 5, 5.3),
      e("crianca", "mamãe vem", 6, 7),
    ]);
    expect(r.enunciados).toBe(2);
    expect(r.emeP).toBe(2.5);
  });

  it("conta turnos e espera do adulto", () => {
    const r = indiceInteracao([e("adulto", "o que é isso", 0, 1), e("crianca", "bola", 2, 2.5), e("adulto", "bola vermelha", 6, 7)]);
    expect(r.turnosDeConversa).toBe(2);
    expect(r.esperaMedianaAdultoSeg).toBe(3.5);
  });

  it("fluência separa gagueira de disfluência comum", () => {
    const r = medirFluencia(100, [
      { tipo: "repeticao_de_silaba", tensao: true, confianca: 0.9 },
      { tipo: "bloqueio", tensao: true, confianca: 0.9 },
      { tipo: "interjeicao", tensao: false, confianca: 0.9 },
      { tipo: "prolongamento", tensao: false, confianca: 0.3 },
    ]);
    expect(r.percentualSilabasGaguejadas).toBe(2);
    expect(r.percentualDisfluenciasComuns).toBe(1);
    expect(r.tensaoObservada).toBe(true);
  });
});

describe("Motor de plano (casos-teste simulados)", () => {
  it("criança de 5 anos com frontalização de velares: contraste fonológico", () => {
    const prods = ["kaza", "kopu", "kama", "boka", "faka", "gatu", "gola"].map((w) => p(w, w.replace(/k/g, "t").replace(/g/g, "d")));
    const plano = gerarPlano({ idadeMeses: 60, mapa: mapear(prods, 60), estimulaveis: ["k"], restricoes: [] });
    expect(plano.abordagem).toBe("contraste_fonologico");
    expect(plano.alvos[0]?.processo).toBe("frontalizacao_de_velares");
    expect(plano.alvos[0]?.motivo).toMatch(/ocorrências/);
  });

  it("frontalização aos 2 anos e meio é esperada: não vira alvo", () => {
    const prods = ["kaza", "kopu", "kama", "boka"].map((w) => p(w, w.replace(/k/g, "t")));
    const plano = gerarPlano({ idadeMeses: 30, mapa: mapear(prods, 30), restricoes: [] });
    expect(plano.alvos.some((a) => a.tipo === "processo")).toBe(false);
  });

  it("criança de 2 anos com frases curtas: Modo Ponto e expansão", () => {
    const plano = gerarPlano({ idadeMeses: 30, emeP: 1, turnosPorMinuto: 1, restricoes: [] });
    expect(plano.abordagem).toBe("modo_ponto_estimulacao_de_linguagem");
    expect(plano.alvos.map((a) => a.id)).toEqual(expect.arrayContaining(["linguagem-expansao", "interacao-espera"]));
    expect(plano.proporcaoAdultoBrincando).toBeGreaterThanOrEqual(0.7);
  });

  it("jovem de 12 anos com troca de sons: contraste e mais tentativas; adulto como apoio", () => {
    const prods = ["kaza", "kopu", "kama", "boka", "faka", "gatu", "gola"].map((w) => p(w, w.replace(/k/g, "t").replace(/g/g, "d")));
    const plano = gerarPlano({ idadeMeses: 144, mapa: mapear(prods, 144), estimulaveis: ["k"], restricoes: [] });
    expect(plano.abordagem).toBe("contraste_fonologico");
    expect(plano.proporcaoAdultoBrincando).toBeLessThanOrEqual(0.1);
    expect(plano.explicacao.join(" ")).toMatch(/10 a 17 anos/);
  });

  it("jovem com narrativa curta e compreensão baixa: linguagem e narrativa, sem Modo Ponto", () => {
    const plano = gerarPlano({ idadeMeses: 150, emeP: 3, compreensao: 0.4, turnosPorMinuto: 1, restricoes: [] });
    expect(plano.abordagem).toBe("linguagem_e_narrativa");
    expect(plano.alvos.map((a) => a.id)).toEqual(["linguagem-narrativa", "linguagem-compreensao"]);
    expect(plano.alvos.map((a) => a.descricao).join(" ")).not.toMatch(/criança/);
  });

  it("jovem com fala travando e sofrimento: só orientação, sem técnica direta", () => {
    const plano = gerarPlano({ idadeMeses: 160, restricoes: ["sem_tecnica_direta_de_fluencia"] });
    expect(plano.abordagem).toBe("orientacao_ambiental_de_fluencia");
    expect(plano.alvos[0]?.descricao).toMatch(/ninguém completa as frases/);
  });

  it("restrição de audição bloqueia treino de sons", () => {
    const sem = avaliarSemaforo({ respostas: { naoReageASons: true } });
    const prods = ["kaza", "kopu", "kama", "boka"].map((w) => p(w, w.replace(/k/g, "t")));
    const plano = gerarPlano({ idadeMeses: 60, mapa: mapear(prods, 60), restricoes: sem.restricoes });
    expect(plano.alvos.some((a) => a.tipo === "som" || a.tipo === "processo")).toBe(false);
    expect(plano.abordagem).toBe("estimulacao_geral_e_orientacao_familiar");
  });

  it("rouquidão persistente: só higiene vocal", () => {
    const plano = gerarPlano({ idadeMeses: 84, restricoes: ["so_higiene_vocal"] });
    expect(plano.abordagem).toBe("higiene_vocal");
    expect(plano.alvos).toHaveLength(1);
  });

  it("som estimulável começa na sílaba; não estimulável no som isolado", () => {
    const prods = ["sapu", "suku", "sinu", "sopa"].map((w) => p(w, w.replace(/s/g, "t")));
    const a = gerarPlano({ idadeMeses: 72, mapa: mapear(prods, 72), estimulaveis: ["s"], restricoes: [] });
    const b = gerarPlano({ idadeMeses: 72, mapa: mapear(prods, 72), restricoes: [] });
    expect(a.alvos[0]?.processo).toBe("plosivacao");
    expect(a.alvos.find((x) => x.som === "s")?.degrauInicial).toBe("silaba");
    expect(b.alvos.find((x) => x.som === "s")?.degrauInicial).toBe("som_isolado");
  });
});

describe("Decisão e regra de estagnação", () => {
  const ciclo = (n: number, sondas: number[], feitas = 26): Ciclo => ({
    numero: n, consultasPrevistas: 28, consultasFeitas: feitas, tarefasPrevistas: 56, tarefasFeitas: Math.round(feitas * 1.8),
    alvos: [{ alvoId: "som-s-onset", sondas }],
  });

  it("avança quando o alvo fica em 80% em duas sondas", () => {
    const d = decidir({ ciclos: [ciclo(1, [30, 60, 85, 90])], alertasAtivos: [], perfilDentroDoEsperado: false });
    expect(d.tipo).toBe("avancar");
    expect(d.alvosQueAvancam).toEqual(["som-s-onset"]);
  });

  it("encerra com manutenção quando tudo atingiu o critério e o perfil está no esperado", () => {
    const d = decidir({ ciclos: [ciclo(1, [70, 85, 90])], alertasAtivos: [], perfilDentroDoEsperado: true });
    expect(d.tipo).toBe("encerrar_com_manutencao");
  });

  it("mantém com progresso", () => {
    expect(decidir({ ciclos: [ciclo(1, [20, 30, 40])], alertasAtivos: [], perfilDentroDoEsperado: false }).tipo).toBe("manter");
  });

  it("um ciclo sem progresso com boa adesão: muda de estratégia", () => {
    expect(decidir({ ciclos: [ciclo(1, [20, 22, 21])], alertasAtivos: [], perfilDentroDoEsperado: false }).tipo).toBe("mudar_estrategia");
  });

  it("dois ciclos sem progresso com boa adesão: encaminha (estagnação)", () => {
    const d = decidir({ ciclos: [ciclo(1, [20, 22, 21]), ciclo(2, [21, 23, 22])], alertasAtivos: [], perfilDentroDoEsperado: false });
    expect(d.tipo).toBe("encaminhar");
    expect(d.justificativa.join(" ")).toMatch(/mais do que o aplicativo/);
  });

  it("sem progresso mas com adesão baixa não é estagnação", () => {
    const d = decidir({ ciclos: [ciclo(1, [20, 22], 8), ciclo(2, [21, 22], 9)], alertasAtivos: [], perfilDentroDoEsperado: false });
    expect(d.tipo).toBe("manter");
  });

  it("alerta ativo sempre encaminha", () => {
    const alertas = avaliarSemaforo({ respostas: { naoReageASons: true } }).alertas;
    expect(decidir({ ciclos: [ciclo(1, [80, 90])], alertasAtivos: alertas, perfilDentroDoEsperado: true }).tipo).toBe("encaminhar");
  });
});
