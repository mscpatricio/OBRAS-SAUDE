/**
 * Ferramentas que o Claude pode chamar durante a consulta (Seção 10).
 * Cada uma tem esquema Zod para validar a entrada antes de executar.
 */
import { z } from "zod";
import type Anthropic from "@anthropic-ai/sdk";

export const ESQUEMAS = {
  obter_plano: z.object({}).strict(),
  proximo_alvo: z.object({}).strict(),
  registrar_tentativa: z
    .object({
      alvo_id: z.string(),
      estimulo: z.string().describe("palavra, sílaba ou frase pedida"),
      degrau: z.enum(["som_isolado", "silaba", "palavra", "frase", "conversa"]),
      pista: z.string().describe("pista usada, ou 'nenhuma'"),
      julgamento_proposto: z.enum(["certo", "aproximado", "diferente", "nao_julgado"]),
    })
    .strict(),
  consultar_ouvido: z.object({}).strict(),
  consultar_visao: z.object({}).strict(),
  mostrar_modelo_de_boca: z.object({ som: z.string().describe("símbolo do som, ex.: s, ʃ, ɾ, k") }).strict(),
  abrir_espelho: z.object({ ligar: z.boolean() }).strict(),
  buscar_atividade: z
    .object({ foco: z.enum(["linguagem", "interacao", "som", "processo", "escuta", "voz", "fluencia", "motricidade"]).optional() })
    .strict(),
  checar_semaforo: z.object({ frase_do_adulto: z.string() }).strict(),
  registrar_cansaco: z.object({ sinal: z.enum(["dispersou", "chorou", "recusou"]) }).strict(),
  registrar_tarefa_casa: z.object({ ficha_id: z.string(), instrucao_curta: z.string() }).strict(),
  registrar_retorno_tarefa: z.object({ tarefa_id: z.string(), feita: z.boolean(), comentario: z.string().optional() }).strict(),
  encerrar_consulta: z.object({ resumo: z.string().describe("uma frase") }).strict(),
  gerar_encaminhamento: z.object({ motivo_relatado: z.string() }).strict(),
} as const;

export type NomeFerramenta = keyof typeof ESQUEMAS;

const DESCRICOES: Record<NomeFerramenta, string> = {
  obter_plano: "Devolve o plano atual da criança: alvos, abordagem, motivo de cada escolha e restrições de segurança.",
  proximo_alvo: "Devolve o alvo e o degrau de hoje, com palavras sugeridas para o treino.",
  registrar_tentativa:
    "Registra uma tentativa da criança. O sistema confere o julgamento com o ouvido clínico e a visão; abaixo do limiar de confiança grava 'nao_julgado'. Devolve o julgamento final que você deve seguir.",
  consultar_ouvido:
    "Devolve o que o ouvido clínico (modelo fonêmico de fala infantil) captou na última produção da criança: sons produzidos e confiança. Use antes de dar qualquer pista sobre pronúncia.",
  consultar_visao:
    "Devolve as medidas de lábios e mandíbula da câmera na última tentativa e, se houver, um quadro do rosto. A câmera não vê o fundo da boca.",
  mostrar_modelo_de_boca: "Mostra na tela a boca animada (de frente e de lado) fazendo o som, em câmera lenta.",
  abrir_espelho: "Liga ou desliga a tela dividida: modelo de um lado, rosto da criança ao vivo do outro.",
  buscar_atividade: "Busca fichas do Receituário compatíveis com a idade, o foco e as restrições de segurança. Só use fichas devolvidas aqui.",
  checar_semaforo: "Roda as regras fixas de segurança sobre uma frase do adulto. Se vier vermelho, pare: o sistema assume a fala.",
  registrar_cansaco: "Registra sinal de cansaço da criança e devolve a conduta: pausa, trocar de brincadeira ou orientar só o adulto.",
  registrar_tarefa_casa: "Registra uma tarefa de casa do Receituário para hoje (de 1 a 3 por dia). Gera o áudio e o cartão com figuras.",
  registrar_retorno_tarefa: "Registra se a tarefa de casa de ontem foi feita e o que o adulto contou.",
  encerrar_consulta: "Encerra a consulta de hoje com um resumo de uma frase.",
  gerar_encaminhamento: "Gera a Carta de Encaminhamento com o Passaporte da Criança e devolve onde a família pode procurar atendimento.",
};

/** Converte Zod em JSON Schema simples (só os tipos usados aqui). */
function paraJsonSchema(schema: z.ZodObject<z.ZodRawShape>): Anthropic.Tool.InputSchema {
  const json = z.toJSONSchema(schema) as Record<string, unknown>;
  delete json.$schema;
  return json as Anthropic.Tool.InputSchema;
}

export function definicoesDeFerramentas(): Anthropic.Tool[] {
  return (Object.keys(ESQUEMAS) as NomeFerramenta[]).map((nome) => ({
    name: nome,
    description: DESCRICOES[nome],
    input_schema: paraJsonSchema(ESQUEMAS[nome] as unknown as z.ZodObject<z.ZodRawShape>),
    eager_input_streaming: true,
  }));
}
