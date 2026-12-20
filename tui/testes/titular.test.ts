/** Direitos do titular (LGPD art. 18): cópia, permissões opcionais e eliminação. */
import { describe, it, expect } from "vitest";
import { Repositorio } from "../src/armazenamento/repositorio.js";
import { situacao, pacoteDeExportacao, revogarOpcional, apagarTudo } from "../src/titular/direitos.js";

function montar() {
  const repo = new Repositorio();
  const jovens = ["Lia Maria", "Caio"].map((apelido) => {
    const c = repo.criarCrianca({ apelido, nascimento: "2013-01", falar: "geral", linguasDaCasa: [] });
    const cu = repo.criarCuidador({ criancaId: c.id, nome: "Rosa", relacao: "avó" });
    for (const tipo of ["uso_do_servico", "assentimento_do_jovem", "camera_na_consulta"] as const) {
      repo.registrarConsentimento({ criancaId: c.id, cuidadorId: cu.id, tipo, concedido: true, textoLido: "x", respostaTranscrita: "sim" });
    }
    const s = repo.abrirSessao({ criancaId: c.id, data: "2026-12-01", diaDeMedir: false });
    repo.registrarTentativa({ sessaoId: s.id, alvoId: "a", estimulo: "rato", degrau: "palavra", pista: "nenhuma", julgamento: "nao_julgado" });
    repo.registrarTarefa({ criancaId: c.id, sessaoId: s.id, fichaId: "LIN-001", instrucao: "x", data: "2026-12-01" });
    repo.auditar({ criancaId: c.id, tipo: "consulta_aberta", detalhe: {} });
    return c;
  });
  return { repo, lia: jovens[0]!, caio: jovens[1]! };
}

describe("Direitos do titular", () => {
  it("a cópia traz tudo do jovem e nada de outro", () => {
    const { repo, lia, caio } = montar();
    const p = pacoteDeExportacao(repo, lia.id, new Date("2026-12-20T10:00:00Z"))!;
    expect(p.arquivo).toBe("tui-dados-lia-maria-2026-12-20.json");
    const d = JSON.parse(p.conteudo);
    expect(d.sobre).toMatch(/não guarda áudio nem vídeo/);
    expect(d.crianca.id).toBe(lia.id);
    expect(d.tentativas).toHaveLength(1);
    expect(d.tarefas).toHaveLength(1);
    expect(d.consentimentos).toHaveLength(3);
    expect(p.conteudo).not.toContain(caio.id);
  });

  it("desliga só permissões opcionais", () => {
    const { repo, lia } = montar();
    expect(revogarOpcional(repo, lia.id, "camera_na_consulta")).toMatch(/^Pronto/);
    expect(repo.temConsentimento(lia.id, "camera_na_consulta")).toBe(false);
    expect(revogarOpcional(repo, lia.id, "camera_na_consulta")).toMatch(/já estava desligada/);
    expect(revogarOpcional(repo, lia.id, "uso_do_servico")).toMatch(/não pode ser desligada/);
    expect(repo.temConsentimento(lia.id, "uso_do_servico")).toBe(true);
    const sit = situacao(repo, lia.id)!;
    expect(sit.permissoes.find((x) => x.tipo === "camera_na_consulta")?.ligada).toBe(false);
  });

  it("apagar elimina tudo do jovem, preserva os outros e deixa só um registro sem identificação", () => {
    const { repo, lia, caio } = montar();
    expect(apagarTudo(repo, lia.id)).toMatch(/Apaguei tudo sobre Lia Maria/);
    expect(repo.crianca(lia.id)).toBeUndefined();
    expect(repo.exportarDadosDoJovem(lia.id)).toBeUndefined();
    expect(repo.auditoriaDe(lia.id)).toEqual([]);
    const tudo = JSON.stringify(repo.dadosAgregaveis());
    expect(tudo).not.toContain(lia.id);
    expect(tudo).not.toContain("Lia Maria");
    expect(repo.exportarDadosDoJovem(caio.id)?.tentativas).toHaveLength(1);
    expect(apagarTudo(repo, lia.id)).toMatch(/Não encontrei/);
  });
});
