import { createRequire } from "node:module";
import { Repositorio } from "/home/user/OBRAS-SAUDE/tui/src/armazenamento/repositorio.ts";
import { Cadastro } from "/home/user/OBRAS-SAUDE/tui/src/consulta/cadastro.ts";
import { CONDUTAS, personalizar } from "/home/user/OBRAS-SAUDE/tui/src/clinica/semaforo.ts";
import { FICHAS } from "/home/user/OBRAS-SAUDE/tui/src/receituario/fichas.ts";
import { DICAS } from "/home/user/OBRAS-SAUDE/tui/src/ponto/dicas.ts";
import { PERMISSOES_OPCIONAIS } from "/home/user/OBRAS-SAUDE/tui/src/titular/direitos.ts";
const require = createRequire("/home/user/OBRAS-SAUDE/tui/package.json");
const { chromium, devices } = require("playwright");
const OUT = process.argv[2] ?? "/tmp/tui-telas"; // depois: converter para JPEG 640 px em docs/manual-telas
const URL0 = "http://localhost:8799/";

const b = await chromium.launch({ args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"] });
const ctx = await b.newContext({ ...devices["Pixel 7"], permissions: ["microphone", "camera"] });
// sem voz sintetizada: a fala aparece na tela na hora
await ctx.addInitScript(() => { Object.defineProperty(window, "speechSynthesis", { value: undefined }); });
let ws: any = null;
await ctx.routeWebSocket(/\/ws|:8799/, (w: any) => { ws = w; w.onMessage(() => {}); });
const p = await ctx.newPage();
const send = async (...evs: any[]) => { for (const e of evs) ws.send(JSON.stringify(e)); await p.waitForTimeout(250); };
const foto = async (nome: string) => { await p.waitForTimeout(400); await p.screenshot({ path: `${OUT}/${nome}.png` }); console.log("foto", nome); };
const esperarWs = async () => { for (let i = 0; i < 50 && !ws; i++) await p.waitForTimeout(100); };

// 1. início sem cadastro
await p.goto(URL0);
await foto("01-inicio-novo");

// 2. cadastro
await p.click("#bt-cadastro"); await esperarWs();
const cad = new Cadastro(new Repositorio());
const f0 = cad.comecar().falas; const f1 = cad.responder("vamos").falas;
await send({ tipo: "fala", texto: f0.at(-1) }, { tipo: "fala", texto: f1.at(-1) });
await foto("02-cadastro");
for (const r of ["Lia", "março de 2013", "Rosa", "sou a avó", "Macapá"]) cad.responder(r);
await send({ tipo: "fala", texto: (cad as any).pergunta("consentimento") });
await foto("03-termo");

// 3. início com cadastro
ws = null;
await p.evaluate(() => { localStorage.setItem("tui:criancaId", "x"); localStorage.setItem("tui:nome", "Lia"); localStorage.setItem("tui:chave", "k"); });
await p.goto(URL0);
await foto("04-inicio-cadastrado");

// 4. avaliação
await p.click("#bt-consulta"); await esperarWs();
await send({ tipo: "modo", modo: "avaliacao" }, { tipo: "fala", texto: "Vou falar uma palavra. Toque na figura certa: bicicleta." },
  { tipo: "passo", modo: "escolha", opcoes: [{ palavra: "bicicleta", figura: "🚲" }, { palavra: "bola", figura: "⚽" }, { palavra: "barco", figura: "⛵" }, { palavra: "bolo", figura: "🎂" }], dia: 1, progresso: 0.2 });
await p.waitForTimeout(2500);
await foto("05-avaliacao-escolha");
await send({ tipo: "fala", texto: "Que figura é esta? Toque em Jovem fala e diga o nome." }, { tipo: "passo", modo: "figura", figura: "🦒", dia: 1, progresso: 0.35 });
await foto("06-avaliacao-nomear");
await send({ tipo: "fala", texto: "Agora me conta, por uns três minutos, como foi o último fim de semana. Quando terminar, o adulto toca em Terminei de contar." }, { tipo: "passo", modo: "amostra", minutos: 3, dia: 2, progresso: 0.6 });
await foto("07-avaliacao-historia");
await send({ tipo: "fim", motivo: "avaliacao_concluida" }, { tipo: "perfil", texto: "Lia entende bem o que ouve e conta histórias com começo, meio e fim. O som do R entre vogais (como em 'caro') ainda sai como L. Vamos treinar esse som primeiro, com palavras dos assuntos de que ela gosta. Este perfil não é um diagnóstico." },
  { tipo: "fala", texto: "Pronto, terminamos de nos conhecer. Este é o perfil de comunicação da Lia." });
await foto("08-perfil");

// 5. consulta do dia
await p.click("#bt-sair"); ws = null; await p.waitForTimeout(300);
await p.click("#bt-consulta"); await esperarWs(); await p.waitForTimeout(2500);
await send({ tipo: "modo", modo: "consulta" }, { tipo: "estado", etapa: "trabalho_principal", minuto: 12 }, { tipo: "modelo_de_boca", som: "aberta" },
  { tipo: "fala", texto: "Boa! Agora fala 'caro', devagar, encostando a ponta da língua atrás dos dentes de cima." });
await foto("09-consulta");
await send({ tipo: "pausa", ativa: true, motivo: "adulto_ausente" }, { tipo: "fala", texto: "Vamos dar uma pausa até um adulto voltar. Quando ele chegar, é só dizer: voltei." });
await foto("10-pausa");
await send({ tipo: "pausa", ativa: false, motivo: "adulto_ausente" }, { tipo: "estado", etapa: "orientacao_a_familia", minuto: 26 });
for (const ficha of FICHAS.slice(0, 2)) await send({ tipo: "cartao_tarefa", fichaId: ficha.id, titulo: ficha.titulo, passos: ficha.passos, instrucao: "5 minutos por dia" });
await send({ tipo: "fala", texto: "Tarefa de casa para hoje: duas coisas rápidas. Estão nos cartões." });
await p.locator("#cartoes").scrollIntoViewIfNeeded(); await p.evaluate(() => document.querySelector("#cartoes")!.scrollIntoView({ block: "start" })); await foto("11-tarefas");

// 6. sinal de perigo
await p.click("#bt-sair"); ws = null; await p.waitForTimeout(300);
await p.click("#bt-consulta"); await esperarWs(); await p.waitForTimeout(2500);
await send({ tipo: "modo", modo: "consulta" }, { tipo: "estado", etapa: "acolhida_e_seguranca", minuto: 2 }, { tipo: "alerta", cor: "vermelho", codigos: ["protecao"] },
  { tipo: "fala", texto: personalizar(CONDUTAS.protecao.fala, "Lia") },
  { tipo: "documento", nome: "Carta de Encaminhamento", html: "<h1>Carta</h1>" }, { tipo: "fim", motivo: "alerta" });
await foto("12-sinal-de-perigo");

// 7. conversar com dicas
await p.click("#bt-sair"); ws = null; await p.waitForTimeout(300);
await p.click("#bt-ponto"); await esperarWs();
await send({ tipo: "fala", texto: "Podem conversar. As dicas aparecem só aqui na tela." }, { tipo: "dica", ...DICAS.esperar });
await foto("13-dicas");

// 8. dados e permissões
await p.click("#bt-sair"); ws = null; await p.waitForTimeout(300);
await p.click("#bt-dados"); await esperarWs();
await send({ tipo: "dados_situacao", permissoes: PERMISSOES_OPCIONAIS.map((x, i) => ({ ...x, ligada: i !== 1 })) });
await foto("14-dados");
await p.click("#bt-gerar-codigo"); await send({ tipo: "vinculo_codigo", codigo: "482915", minutos: 10 });
await p.locator("#codigo-vinculo").scrollIntoViewIfNeeded(); await foto("15-codigo");
await p.click("#bt-apagar"); await p.locator("#confirmar-apagar").scrollIntoViewIfNeeded(); await foto("16-apagar");

// 9. outro celular
await p.evaluate(() => localStorage.clear()); ws = null; await p.goto(URL0);
await p.click("#bt-ja-tenho"); await p.fill("input", "482915").catch(() => {});
await foto("17-vincular");
await b.close();
