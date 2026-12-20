/**
 * Travas de acesso comuns à consulta, à avaliação e ao Modo Ponto.
 * Lança ErroConsulta com a frase para a família.
 */
import type { Repositorio, Crianca } from "../armazenamento/repositorio.js";
import { dentroDaFaixa, idadeEmMeses, FAIXA_TEXTO } from "../clinica/faixa.js";
import { ErroConsulta } from "./maquina.js";

export function verificarAcesso(repo: Repositorio, crianca: Crianca, hoje: Date) {
  if (!repo.temConsentimento(crianca.id, "uso_do_servico")) {
    throw new ErroConsulta("Antes da primeira consulta, preciso da autorização de um adulto responsável.");
  }
  if (!repo.temConsentimento(crianca.id, "assentimento_do_jovem")) {
    throw new ErroConsulta(`Antes de começar, ${crianca.apelido} também precisa dizer se topa participar.`);
  }
  if (!dentroDaFaixa(idadeEmMeses(crianca.nascimento, hoje))) {
    throw new ErroConsulta(`O Tuí atende jovens ${FAIXA_TEXTO}. Para outras idades, procure a Unidade Básica de Saúde.`);
  }
}
