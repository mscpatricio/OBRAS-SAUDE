/**
 * Sessão do Modo Ponto: brincadeira livre em casa com o celular na mão do adulto.
 * Sem modelo generativo: semáforo (sempre primeiro) + regras de dica.
 */
import { avaliarSemaforo } from "../clinica/semaforo.js";
import type { Repositorio } from "../armazenamento/repositorio.js";
import { ErroConsulta } from "../consulta/maquina.js";
import { palavrasDeTreino } from "../consulta/orquestrador.js";
import { ModoPonto } from "./dicas.js";

export const MINUTOS_PONTO = 15;

export type EventoPonto =
  | { tipo: "fala"; texto: string; origem: "seguranca" | "roteiro" }
  | { tipo: "dica"; id: string; texto: string; corretiva: boolean }
  | { tipo: "alerta"; cor: string; codigos: string[] }
  | { tipo: "fim"; motivo: "encerrada" | "interrompida" };

export class SessaoPonto {
  private ponto: ModoPonto;
  private inicioMs = 0;
  private fim = false;

  constructor(
    private readonly o: { repo: Repositorio; criancaId: string; emitir: (e: EventoPonto) => void; relogio?: () => number },
  ) {
    const alvo = o.repo.planoAtual(o.criancaId)?.alvos.find((a) => a.som);
    this.ponto = new ModoPonto({ palavrasPermitidas: alvo?.som ? palavrasDeTreino(alvo.som) : undefined });
  }

  private agora() {
    return (this.o.relogio ?? Date.now)();
  }

  abrir() {
    const repo = this.o.repo;
    if (!repo.crianca(this.o.criancaId)) throw new Error("criança não encontrada");
    if (!repo.temConsentimento(this.o.criancaId, "uso_do_servico")) {
      throw new ErroConsulta("Antes, preciso da autorização de um adulto responsável.");
    }
    const bloqueio = repo.alertasAtivos(this.o.criancaId).some((a) => a.restricoes.includes("interromper_consulta"));
    if (bloqueio) throw new ErroConsulta("Hoje não vamos brincar com dicas. Siga a orientação de segurança que eu li.");
    this.inicioMs = this.agora();
    repo.auditar({ criancaId: this.o.criancaId, tipo: "ponto_aberto", detalhe: {} });
    this.o.emitir({
      tipo: "fala",
      origem: "roteiro",
      texto: "Brinquem do jeito de sempre. Eu fico escutando e, de vez em quando, mostro uma dica para o adulto. Toquem no botão de quem vai falar.",
    });
  }

  receberFala(f: { falante: "adulto" | "crianca" | "desconhecido"; texto: string; confianca: number }) {
    if (this.fim) return;
    if (f.falante !== "crianca") {
      const r = avaliarSemaforo({ falasDoAdulto: [f.texto] });
      if (r.alertas.length) {
        this.o.repo.registrarAlertas(this.o.criancaId, r.alertas);
        this.o.emitir({ tipo: "alerta", cor: r.cor, codigos: r.alertas.map((a) => a.codigo) });
        for (const a of r.alertas) this.o.emitir({ tipo: "fala", texto: a.fala, origem: "seguranca" });
        if (!r.podeConduzirConsulta) return this.encerrar("interrompida");
      } else if (r.confirmar.length) {
        // no Modo Ponto não há roteiro de perguntas: registra para a próxima consulta confirmar
        this.o.repo.auditar({ criancaId: this.o.criancaId, tipo: "confirmar_na_proxima_consulta", detalhe: r.confirmar });
      }
    }
    const t = (this.agora() - this.inicioMs) / 1000;
    const dur = Math.max(0.5, f.texto.split(/\s+/).length * 0.4);
    const dica = this.ponto.receber({ falante: f.falante === "crianca" ? "crianca" : "adulto", texto: f.texto, inicioSeg: Math.max(0, t - dur), fimSeg: t, confianca: f.confianca });
    if (dica) this.o.emitir({ tipo: "dica", ...dica });
    if (t / 60 >= MINUTOS_PONTO) {
      this.o.emitir({ tipo: "fala", origem: "roteiro", texto: "Já brincamos bastante por hoje. Muito bem!" });
      this.encerrar("encerrada");
    }
  }

  encerrar(motivo: "encerrada" | "interrompida" = "encerrada") {
    if (this.fim) return;
    this.fim = true;
    this.o.repo.registrarPonto(this.o.criancaId, this.ponto.resumo());
    this.o.emitir({ tipo: "fim", motivo });
  }
}
