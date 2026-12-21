/**
 * Retaguarda humana do município: a fila de sinais vermelhos que um
 * profissional da rede precisa ver e tratar.
 *
 * Só entram alertas vermelhos de famílias que aceitaram o aviso à rede no
 * cadastro (consentimento "aviso_a_rede"), e só quando o servidor liga a
 * retaguarda. O profissional vê o mínimo para ligar e acolher: apelido, idade,
 * cidade, nome e telefone do adulto, o sinal e a orientação fixa que a família
 * já recebeu. Cada abertura da fila fica na auditoria.
 */
import { z } from "zod";
import type { Repositorio, EstadoRetaguarda } from "../armazenamento/repositorio.js";
import { idadeEmMeses } from "../clinica/faixa.js";
import { personalizar } from "../clinica/semaforo.js";
import { NOMES_DOS_SINAIS } from "./nomes.js";

export const PRAZO_CONTATO_HORAS = 24;

export interface ItemDaFila {
  alertaId: string;
  sinal: string;
  codigo: string;
  em: string;
  horasDesde: number;
  atrasado: boolean;
  estado: EstadoRetaguarda;
  acoes: Array<{ em: string; acao: string; profissional: string; nota?: string }>;
  jovem: { apelido: string; idadeAnos: number; municipio: string | null };
  adultos: Array<{ nome: string; relacao: string; telefone: string | null }>;
  orientacaoDada: string;
  encaminharPara: string[];
  evidencia: string;
}

export function filaDaRetaguarda(repo: Repositorio, agora = new Date()): ItemDaFila[] {
  const itens = repo.alertasDaRetaguarda().flatMap((a): ItemDaFila[] => {
    const c = repo.crianca(a.criancaId);
    if (!c || !a.retaguarda) return [];
    const horas = (agora.getTime() - Date.parse(a.em)) / 3_600_000;
    const teveContato = a.retaguarda.acoes.some((x) => x.acao === "contato_feito");
    return [
      {
        alertaId: a.id,
        sinal: NOMES_DOS_SINAIS[a.codigo] ?? a.codigo,
        codigo: a.codigo,
        em: a.em,
        horasDesde: Math.floor(horas),
        atrasado: !teveContato && a.retaguarda.estado !== "concluido" && horas > PRAZO_CONTATO_HORAS,
        estado: a.retaguarda.estado,
        acoes: a.retaguarda.acoes,
        jovem: { apelido: c.apelido, idadeAnos: Math.floor(idadeEmMeses(c.nascimento, agora) / 12), municipio: c.municipio ?? null },
        adultos: repo.cuidadores(c.id).map((u) => ({ nome: u.nome, relacao: u.relacao, telefone: u.telefone ?? null })),
        orientacaoDada: personalizar(a.fala, c.apelido),
        encaminharPara: a.encaminharPara,
        evidencia: a.evidencia,
      },
    ];
  });
  // abertos primeiro, os mais antigos no topo; concluídos no fim, os mais recentes no topo
  const ordem: Record<EstadoRetaguarda, number> = { aguardando: 0, em_contato: 1, concluido: 2 };
  return itens.sort((x, y) => ordem[x.estado] - ordem[y.estado] || (x.estado === "concluido" ? y.em.localeCompare(x.em) : x.em.localeCompare(y.em)));
}

export const PedidoDeAcao = z.object({
  alertaId: z.string().min(1).max(64),
  acao: z.enum(["contato_feito", "sem_contato", "concluido"]),
  profissional: z.string().trim().min(2).max(80),
  nota: z.string().trim().max(500).optional(),
});

/** Primeiro contato feito em até 24 h, entre os sinais que foram para a retaguarda. */
export function contatoNoPrazo(repo: Repositorio, noPeriodo: (dia: string) => boolean) {
  const casos = repo.alertasDaRetaguarda().filter((a) => noPeriodo(a.em.slice(0, 10)));
  const noPrazo = casos.filter((a) => {
    const primeiro = a.retaguarda!.acoes.find((x) => x.acao === "contato_feito");
    return primeiro && Date.parse(primeiro.em) - Date.parse(a.em) <= PRAZO_CONTATO_HORAS * 3_600_000;
  });
  return { casos: casos.length, noPrazo: noPrazo.length };
}
