/**
 * Reavaliação de fim de ciclo (Seção 4.6) e regra de estagnação (Seção 7).
 *
 * Roda na abertura da primeira consulta depois que um ciclo de 4 semanas
 * termina. A decisão é do motor de regras (clinica/decisao.ts); aqui só se
 * juntam os dados, se aplica a decisão ao plano e se monta a fala fixa para
 * a família. Uma decisão por ciclo.
 */
import type { Repositorio, Crianca } from "../armazenamento/repositorio.js";
import { decidir, type Decisao } from "../clinica/decisao.js";
import { gerarPlano, type Plano, type Alvo } from "../clinica/plano.js";
import { idadeEmMeses } from "../clinica/faixa.js";
import { montarCiclos, ciclosConcluidos, type RegistrosDoJovem } from "./ciclo.js";

export interface ResultadoReavaliacao {
  decisao: Decisao;
  /** Plano novo, quando a decisão muda o plano. */
  planoNovo?: Plano;
  /** Fala fixa para a família e o jovem, sem nome de doença. */
  textoFamilia: string;
  /** A família deve receber a Carta de Encaminhamento agora. */
  gerarCarta: boolean;
}

function registros(repo: Repositorio, criancaId: string): RegistrosDoJovem {
  return {
    planos: repo.planos(criancaId),
    sessoes: repo.sessoes(criancaId),
    tentativas: repo.tentativasDoJovem(criancaId),
    tarefas: repo.tarefasDoJovem(criancaId),
  };
}

/** Que tipo de alvo responde a cada hipótese da avaliação (as que o app pode tratar). */
const TIPO_POR_HIPOTESE: Array<[RegExp, Alvo["tipo"][]]> = [
  [/^H-FON/, ["som", "processo"]],
  [/^H-(LIN|REC)/, ["linguagem"]],
  [/^H-FLU/, ["fluencia"]],
  [/^H-VOZ/, ["voz"]],
];

/**
 * O perfil só fica "dentro do esperado" quando todo achado da avaliação tem
 * um alvo correspondente no plano (e o motor confere que todos os alvos
 * atingiram o critério). Achado sem alvo impede a alta.
 */
function perfilCoberto(repo: Repositorio, criancaId: string, plano: Plano | undefined): boolean {
  const hip = repo.avaliacao(criancaId)?.consolidacao?.hipoteses ?? [];
  const tipos = new Set((plano?.alvos ?? []).map((a) => a.tipo));
  for (const h of hip) {
    const regra = TIPO_POR_HIPOTESE.find(([re]) => re.test(h.regra));
    if (regra && !regra[1].some((t) => tipos.has(t))) return false;
  }
  return true;
}

function replanejar(repo: Repositorio, c: Crianca, hoje: Date, excluir: string[]): Plano {
  const cons = repo.avaliacao(c.id)?.consolidacao;
  const restricoes = [...new Set(repo.alertasAtivos(c.id).flatMap((a) => a.restricoes))];
  return gerarPlano({
    idadeMeses: idadeEmMeses(c.nascimento, hoje),
    mapa: cons && !cons.hipoteses.some((h) => h.regra === "H-DADOS-01") ? cons.mapa : undefined,
    estimulaveis: cons?.estimulaveis,
    emeP: cons && cons.linguagem.enunciados >= 20 ? cons.linguagem.emeP : undefined,
    compreensao: cons?.compreensao,
    turnosPorMinuto: cons?.interacao.turnosPorMinuto || undefined,
    restricoes,
    excluir,
  });
}

/** Decide o ciclo recém-terminado, se ainda não foi decidido. Grava decisão e plano novo. */
export function reavaliarSeFimDeCiclo(repo: Repositorio, criancaId: string, hoje: Date): ResultadoReavaliacao | null {
  const c = repo.crianca(criancaId);
  if (!c) return null;
  const hojeISO = hoje.toISOString().slice(0, 10);
  const r = registros(repo, criancaId);
  const n = ciclosConcluidos(r, hojeISO);
  if (n === 0) return null;
  if (repo.decisoes(criancaId).some((d) => d.ciclo === n)) return null;

  const plano = repo.planoAtual(criancaId);
  const ciclos = montarCiclos(r, hojeISO);
  const decisao: Decisao = {
    ...decidir({ ciclos, alertasAtivos: repo.alertasAtivos(criancaId), perfilDentroDoEsperado: perfilCoberto(repo, criancaId, plano) }),
    ciclo: n,
  };
  repo.salvarDecisao(criancaId, decisao, hoje);
  repo.auditar({ criancaId, tipo: "decisao_de_ciclo", detalhe: { ciclo: n, tipo: decisao.tipo, justificativa: decisao.justificativa } });

  const nome = c.apelido;
  const atuais = (plano?.alvos ?? []).map((a) => a.id);
  let planoNovo: Plano | undefined;
  let textoFamilia: string;
  let gerarCarta = false;

  switch (decisao.tipo) {
    case "avancar": {
      planoNovo = replanejar(repo, c, hoje, decisao.alvosQueAvancam);
      const feitos = (plano?.alvos ?? []).filter((a) => decisao.alvosQueAvancam.includes(a.id)).map((a) => a.descricao.toLowerCase());
      textoFamilia = `${nome} chegou na meta de ${feitos.join(" e ")}. Agora vamos para o próximo passo.`;
      break;
    }
    case "mudar_estrategia": {
      planoNovo = replanejar(repo, c, hoje, atuais);
      // não há outro alvo possível: mantém o plano e muda só o jeito de treinar
      if (planoNovo.alvos.every((a) => a.id === "manutencao")) planoNovo = plano ? { ...plano, explicacao: [...plano.explicacao, "Sem outro alvo possível: mesmo alvo, outro jeito de treinar."] } : planoNovo;
      textoFamilia = "Nestas quatro semanas, a fala não mudou como a gente esperava. Isso acontece. Vou mudar o jeito de treinar e medir de novo.";
      break;
    }
    case "encerrar_com_manutencao":
      planoNovo = replanejar(repo, c, hoje, atuais);
      textoFamilia = `${nome} alcançou as metas do plano. Agora é manter: uma tarefa curta por dia. Daqui a quatro semanas eu meço de novo para ter certeza.`;
      break;
    case "encaminhar":
      gerarCarta = true;
      textoFamilia =
        repo.alertasAtivos(criancaId).length > 0
          ? "Ainda há um sinal que precisa de atendimento presencial. Preparei a carta de novo para levar à Unidade Básica de Saúde."
          : `${nome} se dedicou, e a família também. Mesmo assim, a fala não mudou em oito semanas. Isso mostra que ${nome} precisa de um atendimento que o aplicativo não consegue dar. Preparei uma carta para levar à Unidade Básica de Saúde. Enquanto isso, a gente continua treinando.`;
      break;
    case "manter":
    default:
      textoFamilia = decisao.dados.ciclos.at(-1)?.dadosSuficientes === false
        ? "Fechamos mais quatro semanas. Ainda não tenho medidas seguras para dizer quanto a fala mudou, então vamos continuar com o mesmo plano e medir de novo."
        : "Fechamos mais quatro semanas. Vamos continuar com o mesmo plano.";
  }
  if (planoNovo && planoNovo !== plano) repo.salvarPlano(criancaId, planoNovo, hoje);
  return { decisao, planoNovo, textoFamilia, gerarCarta };
}
