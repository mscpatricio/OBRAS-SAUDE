// Tuí — cliente web leve. Voz primeiro: tudo que aparece na tela também é falado.
// Protótipo: transcrição e voz usam a Web Speech API do navegador (pt-BR).
import { medirAudio } from "./audio.js";

const $ = (id) => document.getElementById(id);
const estado = {
  ws: null,
  modo: "inicio", // inicio | cadastro | consulta
  criancaId: localStorage.getItem("tui:criancaId"),
  chave: localStorage.getItem("tui:chave"),
  nome: localStorage.getItem("tui:nome") || "",
  perguntaAtual: null,
  stream: null,
  falando: false,
  filaVoz: [],
  avaliacao: false,
  medidaPendente: null,
  timerAmostra: null,
};

/* ------------------------------ voz (TTS) ------------------------------ */
const sintese = window.speechSynthesis;
function vozPt() {
  return sintese?.getVoices().find((v) => v.lang?.toLowerCase().startsWith("pt-br")) ||
    sintese?.getVoices().find((v) => v.lang?.toLowerCase().startsWith("pt"));
}
function falar(texto) {
  $("fala-tui").textContent = texto;
  if (!sintese) return Promise.resolve();
  return new Promise((ok) => {
    const u = new SpeechSynthesisUtterance(texto);
    u.lang = "pt-BR";
    u.rate = 0.95;
    const v = vozPt();
    if (v) u.voice = v;
    u.onend = u.onerror = () => ok();
    sintese.speak(u);
  });
}

/* ------------------------------ escuta (STT) ------------------------------ */
// Padrão: o celular grava a fala em Opus e o servidor do Tuí transcreve (nada vai a terceiros).
// "navegador": Web Speech API, só para demonstração; no Chrome o áudio vai ao fornecedor do navegador.
const Reconhecimento = window.SpeechRecognition || window.webkitSpeechRecognition;
estado.stt = "servidor";
const pedidosDeTranscricao = new Map();
let proximoPedido = 1;

function ouvirUmaVez() {
  if (estado.stt === "navegador") return ouvirNoNavegador();
  return gravarFala().then(transcreverNoServidor).catch(() => null);
}

function ouvirNoNavegador() {
  return new Promise((ok) => {
    if (!Reconhecimento) {
      const t = window.prompt("Este navegador não reconhece voz. Escreva o que foi dito:");
      return ok(t ? { texto: t, confianca: 1 } : null);
    }
    sintese?.cancel(); // o jovem pode interromper o Tuí
    const r = new Reconhecimento();
    r.lang = "pt-BR";
    r.interimResults = false;
    r.maxAlternatives = 1;
    let resultado = null;
    r.onresult = (e) => {
      const alt = e.results[0][0];
      resultado = { texto: alt.transcript, confianca: alt.confidence || 0.8 };
    };
    r.onend = () => ok(resultado);
    r.onerror = () => ok(null);
    r.start();
  });
}

const FORMATOS = ["audio/webm;codecs=opus", "audio/ogg;codecs=opus", "audio/mp4"];

/**
 * Grava uma fala: começa no toque, termina sozinha depois de 1,2 s de silêncio
 * (ou no segundo toque, ou em 15 s). Sem voz em 5 s, desiste.
 */
async function gravarFala() {
  sintese?.cancel();
  const s = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
  const mimeType = FORMATOS.find((f) => window.MediaRecorder?.isTypeSupported(f));
  const rec = new MediaRecorder(s, { ...(mimeType ? { mimeType } : {}), audioBitsPerSecond: 16000 });
  const partes = [];
  rec.ondataavailable = (e) => e.data.size && partes.push(e.data);

  const ac = new AudioContext();
  const an = ac.createAnalyser();
  an.fftSize = 1024;
  ac.createMediaStreamSource(s).connect(an);
  const buf = new Float32Array(an.fftSize);
  const limiar = Math.max(Number(localStorage.getItem("tui:ruido") || 0.01) * 3, 0.02);

  const fim = new Promise((ok) => (rec.onstop = ok));
  rec.start(250);
  $("ouvi").textContent = "Ouvindo…";
  const inicio = performance.now();
  let falou = false;
  let ultimoSom = inicio;
  let parar = false;
  estado.pararGravacao = () => (parar = true);
  while (!parar) {
    await new Promise((r) => setTimeout(r, 50));
    an.getFloatTimeDomainData(buf);
    let soma = 0;
    for (const x of buf) soma += x * x;
    const agora = performance.now();
    if (Math.sqrt(soma / buf.length) > limiar) {
      falou = true;
      ultimoSom = agora;
    }
    if (falou && agora - ultimoSom > 1200) break;
    if (!falou && agora - inicio > 5000) break;
    if (agora - inicio > 15000) break;
  }
  estado.pararGravacao = null;
  rec.stop();
  await fim;
  s.getTracks().forEach((t) => t.stop());
  ac.close();
  if (!falou && !parar) return null;
  return new Blob(partes, { type: rec.mimeType });
}

async function transcreverNoServidor(blob) {
  if (!blob || !blob.size) return null;
  $("ouvi").textContent = "Entendendo…";
  const bytes = new Uint8Array(await blob.arrayBuffer());
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  await conectar();
  const id = proximoPedido++;
  const resposta = new Promise((ok) => {
    pedidosDeTranscricao.set(id, ok);
    setTimeout(() => pedidosDeTranscricao.delete(id) && ok(null), 30000);
  });
  enviar({ tipo: "transcrever", id, audio: btoa(bin) });
  const r = await resposta;
  return r && !r.erro && r.texto ? { texto: r.texto, confianca: r.confianca } : null;
}

async function botaoFalar(falante, botao) {
  if (estado.falando) return estado.pararGravacao?.(); // segundo toque termina a fala
  estado.falando = true;
  botao.setAttribute("aria-pressed", "true");
  const r = await ouvirUmaVez();
  botao.setAttribute("aria-pressed", "false");
  estado.falando = false;
  if (!r || !r.texto.trim()) {
    $("ouvi").textContent = "Não ouvi nada. Toque e fale de novo.";
    return;
  }
  $("ouvi").textContent = `Ouvi: “${r.texto}”`;
  if (estado.modo === "cadastro") {
    enviar({ tipo: "cadastro_resposta", texto: r.texto });
  } else if (estado.perguntaAtual && falante === "adulto" && /\b(sim|não|nao)\b/i.test(r.texto)) {
    responder(/\bsim\b/i.test(r.texto) && !/\bn[ãa]o\b/i.test(r.texto));
  } else {
    enviar({ tipo: "fala", falante, texto: r.texto, confianca: r.confianca });
  }
}

/* ------------------------------ conexão ------------------------------ */
function conectar() {
  return new Promise((ok) => {
    if (estado.ws && estado.ws.readyState === WebSocket.OPEN) return ok();
    const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
    estado.ws = ws;
    ws.onopen = () => ok();
    ws.onmessage = (ev) => tratar(JSON.parse(ev.data));
    ws.onclose = () => {
      if (estado.modo === "consulta") $("ouvi").textContent = "A internet caiu. Tentando voltar…";
      setTimeout(() => estado.modo !== "inicio" && conectar(), 2000);
    };
  });
}
function enviar(obj) {
  if (obj.criancaId) obj = { ...obj, chave: estado.chave };
  estado.ws?.readyState === WebSocket.OPEN && estado.ws.send(JSON.stringify(obj));
}

/* ------------------------------ eventos do servidor ------------------------------ */
const NOMES_ETAPA = {
  preparacao: "Arrumando o celular",
  acolhida_e_seguranca: "Chegada",
  retorno_das_tarefas: "Como foi ontem",
  aquecimento: "Aquecimento",
  trabalho_principal: "Treino principal",
  uso_na_conversa: "Usando na conversa",
  sondas_da_semana: "Dia de medir",
  orientacao_a_familia: "Tarefa de casa",
  fechamento: "Até amanhã",
};

let correnteVoz = Promise.resolve();
function tratar(e) {
  switch (e.tipo) {
    case "ola":
      estado.stt = e.stt === "navegador" ? "navegador" : "servidor";
      break;
    case "transcricao": {
      const ok = pedidosDeTranscricao.get(e.id);
      pedidosDeTranscricao.delete(e.id);
      ok?.(e);
      break;
    }
    case "fala":
      correnteVoz = correnteVoz.then(() => falar(e.texto));
      if (estado.medidaPendente) {
        // mede só depois que o Tuí terminar de falar a instrução
        const m = estado.medidaPendente;
        estado.medidaPendente = null;
        correnteVoz = correnteVoz.then(() => medir(m));
      }
      break;
    case "modo":
      estado.avaliacao = e.modo === "avaliacao";
      $("acoes-avaliacao").hidden = !estado.avaliacao;
      if (estado.avaliacao) {
        $("etapa").hidden = false;
        $("etapa-nome").textContent = "Conhecendo você";
        $("etapa-min").textContent = "";
        $("etapa").querySelector(".relogio").lastChild.textContent = "";
      }
      break;
    case "passo":
      mostrarPasso(e);
      break;
    case "dica":
      mostrarDica(e);
      break;
    case "perfil":
      limparPalco();
      $("perfil-texto").textContent = e.texto;
      $("perfil").hidden = false;
      break;
    case "estado":
      $("etapa").hidden = false;
      $("etapa-nome").textContent = NOMES_ETAPA[e.etapa] || e.etapa;
      $("etapa-min").textContent = String(e.minuto);
      break;
    case "pergunta_sim_nao":
      estado.perguntaAtual = e.campo;
      if (e.para) $("ouvi").textContent = e.para === "jovem" ? "Esta é para você responder." : "Esta é para o adulto responder.";
      $("sim-nao").hidden = false;
      break;
    case "cadastro_passo":
      if (e.criancaId) {
        estado.criancaId = e.criancaId;
        localStorage.setItem("tui:criancaId", e.criancaId);
      }
      if (e.chave) {
        estado.chave = e.chave;
        localStorage.setItem("tui:chave", e.chave);
      }
      if (e.apelido) {
        estado.nome = e.apelido;
        localStorage.setItem("tui:nome", e.apelido);
        $("nome-crianca").textContent = e.apelido;
      }
      if (e.passo === "fim") correnteVoz.then(() => irPara("inicio"));
      break;
    case "modelo_de_boca":
      mostrarBoca(e.som);
      break;
    case "espelho":
      e.ligar ? ligarCamera(true) : ($("espelho").hidden = true);
      break;
    case "cartao_tarefa":
      guardarTarefa(e);
      desenharCartao(e);
      break;
    case "documento":
      adicionarDocumento(e.nome, e.html);
      break;
    case "dados_situacao":
      desenharPermissoes(e.permissoes);
      break;
    case "dados_exportados": {
      const url = URL.createObjectURL(new Blob([e.conteudo], { type: "application/json" }));
      const a = Object.assign(document.createElement("a"), { href: url, download: e.arquivo });
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      correnteVoz = correnteVoz.then(() => falar("Pronto. O arquivo com todos os dados foi baixado no celular."));
      break;
    }
    case "nao_autorizado":
    case "dados_apagados":
      for (const k of ["tui:criancaId", "tui:nome", "tui:tarefas", "tui:chave"]) localStorage.removeItem(k);
      estado.criancaId = estado.chave = null;
      if (e.texto) correnteVoz = correnteVoz.then(() => falar(e.texto));
      estado.nome = "";
      $("nome-crianca").textContent = "hoje";
      correnteVoz.then(() => irPara("inicio"));
      break;
    case "vinculo_codigo": {
      $("codigo-numeros").textContent = `${e.codigo.slice(0, 3)} ${e.codigo.slice(3)}`;
      $("codigo-vinculo").hidden = false;
      correnteVoz = correnteVoz.then(() => falar(`O código é ${e.codigo.split("").join(", ")}. Vale por ${e.minutos} minutos.`));
      break;
    }
    case "vinculo_erro":
      $("erro-vincular").textContent = e.texto;
      falar(e.texto);
      break;
    case "vinculo_ok":
      estado.criancaId = e.criancaId;
      estado.chave = e.chave;
      estado.nome = e.apelido;
      localStorage.setItem("tui:criancaId", e.criancaId);
      localStorage.setItem("tui:chave", e.chave);
      localStorage.setItem("tui:nome", e.apelido);
      $("nome-crianca").textContent = e.apelido;
      irPara("inicio");
      falar(`Pronto. Este celular agora também acompanha ${e.apelido}.`);
      break;
    case "pausa":
      $("ouvi").textContent = e.ativa ? "Pausa: esperando um adulto voltar. Quando ele chegar, é só dizer: voltei." : "";
      document.body.classList.toggle("em-pausa", e.ativa);
      break;
    case "alerta":
      document.body.classList.toggle("alerta-vermelho", e.cor === "vermelho");
      break;
    case "fim":
      desligarCamera();
      $("sim-nao").hidden = true;
      $("acoes-avaliacao").hidden = true;
      $("acoes-ponto").hidden = true;
      if (e.motivo !== "avaliacao_concluida") limparPalco();
      if (e.motivo === "dia_da_avaliacao_concluido" || e.motivo === "avaliacao_concluida") progressoAvaliacao(estado.diaAvaliacao || 3, 1);
      break;
    case "erro":
      correnteVoz = correnteVoz.then(() => falar(e.texto));
      break;
  }
}

function responder(sim) {
  if (!estado.perguntaAtual) return;
  enviar({ tipo: "resposta", campo: estado.perguntaAtual, sim });
  estado.perguntaAtual = null;
  $("sim-nao").hidden = true;
}

/* ------------------------------ avaliação ------------------------------ */
function limparPalco() {
  for (const id of ["figura", "escolha", "silaba", "amostra", "medindo", "perfil", "modelo-boca", "dica"]) $(id).hidden = true;
  clearInterval(estado.timerAmostra);
}

function mostrarPasso(p) {
  limparPalco();
  $("ouvi").textContent = "";
  $("etapa-nome").textContent = "Conhecendo você";
  progressoAvaliacao(p.dia, p.progresso);
  switch (p.modo) {
    case "figura":
      $("figura-emoji").textContent = p.figura;
      $("figura-palavra").textContent = p.palavra || "";
      $("figura").hidden = false;
      break;
    case "escolha": {
      const box = $("escolha");
      box.replaceChildren();
      for (const o of p.opcoes) {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "opcao";
        b.textContent = o.figura;
        b.setAttribute("aria-label", "Figura");
        b.onclick = () => {
          box.hidden = true;
          enviar({ tipo: "escolha", palavra: o.palavra });
        };
        box.append(b);
      }
      box.hidden = false;
      break;
    }
    case "aberta":
      $("ouvi").textContent = p.para === "jovem" ? "Esta é para você: toque em “Jovem fala” e responda." : "Esta é para o adulto: toque em “Adulto fala” e responda.";
      break;
    case "responder":
      $("ouvi").textContent = "Toque em “Jovem fala” e responda.";
      break;
    case "imitar":
      $("silaba").textContent = p.silaba;
      $("silaba").hidden = false;
      break;
    case "medir_audio":
      estado.medidaPendente = p;
      break;
    case "amostra": {
      $("amostra").hidden = false;
      const fim = Date.now() + p.minutos * 60_000;
      const tique = () => {
        const s = Math.max(0, Math.round((fim - Date.now()) / 1000));
        $("amostra-min").textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
        if (s === 0) terminarAmostra();
      };
      tique();
      estado.timerAmostra = setInterval(tique, 1000);
      break;
    }
  }
}

/* Modo Ponto: a dica aparece só na tela, com vibração curta. Sem voz: o jovem
   está na conversa e a dica é para o adulto, sem expor ninguém. */
let timerDica = null;
function mostrarDica(d) {
  $("dica-texto").textContent = d.texto;
  $("dica").hidden = false;
  $("dica").classList.toggle("reforco", !d.corretiva);
  navigator.vibrate?.(80);
  clearTimeout(timerDica);
  timerDica = setTimeout(() => ($("dica").hidden = true), 12_000);
}

function progressoAvaliacao(dia, fracao) {
  $("etapa-min").textContent = `Dia ${dia} de 3`;
  $("etapa").querySelector(".relogio").lastChild.textContent = ` · ${Math.round(fracao * 100)}%`;
  estado.diaAvaliacao = dia;
}

function terminarAmostra() {
  clearInterval(estado.timerAmostra);
  $("amostra").hidden = true;
  enviar({ tipo: "fim_amostra" });
}

async function medir(p) {
  $("medindo").hidden = false;
  const r = await medirAudio(p.medida, p.segundos);
  $("medindo").hidden = true;
  enviar({ tipo: "medida", valor: r.valor, confianca: r.confianca });
}

/* ------------------------------ câmera e preparação ------------------------------ */
async function ligarCamera(mostrarEspelho) {
  try {
    if (!estado.stream) {
      estado.stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user", width: { ideal: 320 }, height: { ideal: 240 }, frameRate: { ideal: 15 } },
        audio: false,
      });
      $("video").srcObject = estado.stream;
    }
    $("camera-ligada").hidden = false;
    $("espelho").hidden = !mostrarEspelho;
    return true;
  } catch {
    return false;
  }
}
function desligarCamera() {
  estado.stream?.getTracks().forEach((t) => t.stop());
  estado.stream = null;
  $("camera-ligada").hidden = true;
  $("espelho").hidden = true;
}

/** Luz: média de brilho e contraluz (bordas muito mais claras que o centro). */
function medirLuz() {
  const v = $("video");
  const c = document.createElement("canvas");
  c.width = 64;
  c.height = 48;
  const ctx = c.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(v, 0, 0, 64, 48);
  const d = ctx.getImageData(0, 0, 64, 48).data;
  let centro = 0, borda = 0, nc = 0, nb = 0;
  for (let y = 0; y < 48; y++) for (let x = 0; x < 64; x++) {
    const i = (y * 64 + x) * 4;
    const l = 0.2126 * d[i] + 0.7152 * d[i + 1] + 0.0722 * d[i + 2];
    if (x > 16 && x < 48 && y > 12 && y < 36) { centro += l; nc++; } else { borda += l; nb++; }
  }
  return { centro: centro / nc, borda: borda / nb };
}

/** Ruído: nível médio do microfone por 1,5 s. */
async function medirRuido() {
  try {
    const s = await navigator.mediaDevices.getUserMedia({ audio: true });
    const ac = new AudioContext();
    const an = ac.createAnalyser();
    ac.createMediaStreamSource(s).connect(an);
    const buf = new Float32Array(an.fftSize);
    let soma = 0, n = 0;
    const fim = performance.now() + 1500;
    while (performance.now() < fim) {
      an.getFloatTimeDomainData(buf);
      soma += Math.sqrt(buf.reduce((a, x) => a + x * x, 0) / buf.length);
      n++;
      await new Promise((r) => setTimeout(r, 100));
    }
    s.getTracks().forEach((t) => t.stop());
    ac.close();
    return soma / n;
  } catch {
    return null;
  }
}

async function preparar() {
  const temCamera = await ligarCamera(true);
  if (temCamera) {
    await new Promise((r) => setTimeout(r, 1200));
    for (let i = 0; i < 4; i++) {
      const { centro, borda } = medirLuz();
      if (centro < 50) await falar("Está escuro. Vira o celular para a janela ou acende uma luz.");
      else if (borda - centro > 60) await falar("A luz está atrás de você. Vira o celular para a luz ficar no rosto.");
      else break;
      await new Promise((r) => setTimeout(r, 2500));
    }
  }
  const ruido = await medirRuido();
  if (ruido !== null && ruido > 0.05) await falar("Está com barulho. Se puder, desliga a televisão.");
  $("espelho").hidden = true;
  // na avaliação nenhuma etapa usa a câmera: desliga logo depois de conferir a luz
  if (estado.avaliacao) desligarCamera();
  enviar({ tipo: "preparacao_ok" });
}

/* ------------------------------ boca animada ------------------------------ */
const BOCAS = {
  fechada: { d: "M30 40 Q60 44 90 40 Q60 46 30 40", txt: "Fecha os lábios e solta o som." },
  dentes_no_labio: { d: "M30 38 Q60 30 90 38 Q60 56 30 38", dentes: true, txt: "Os dentes de cima encostam no lábio de baixo." },
  sorriso: { d: "M26 38 Q60 30 94 38 Q60 54 26 38", dentes: true, txt: "Sorriso, dentes juntinhos, o ar sai pelo meio." },
  biquinho: { d: "M44 40 Q60 26 76 40 Q60 54 44 40", txt: "Faz biquinho e sopra devagar." },
  lingua_nos_dentes: { d: "M30 36 Q60 28 90 36 Q60 60 30 36", lingua: true, txt: "A ponta da língua bate atrás dos dentes de cima." },
  aberta: { d: "M34 32 Q60 22 86 32 Q60 70 34 32", txt: "Boca aberta. O som é lá no fundo: a câmera não vê, então escuta bem." },
};
const SOM_BOCA = {
  p: "fechada", b: "fechada", m: "fechada", f: "dentes_no_labio", v: "dentes_no_labio",
  s: "sorriso", z: "sorriso", "ʃ": "biquinho", "ʒ": "biquinho",
  t: "lingua_nos_dentes", d: "lingua_nos_dentes", n: "lingua_nos_dentes", l: "lingua_nos_dentes", "ɾ": "lingua_nos_dentes",
  k: "aberta", g: "aberta", "ʁ": "aberta",
};
function mostrarBoca(som) {
  const b = BOCAS[SOM_BOCA[som] || "aberta"];
  $("boca-svg").innerHTML =
    `<rect width="120" height="80" fill="none"/>` +
    `<path d="${b.d}" fill="#7a2c2c"/>` +
    (b.dentes ? `<rect x="44" y="32" width="32" height="6" rx="2" fill="#fff"/>` : "") +
    (b.lingua ? `<ellipse cx="60" cy="40" rx="12" ry="5" fill="#d9707a"/>` : "");
  $("boca-legenda").textContent = b.txt;
  $("modelo-boca").hidden = false;
}

/* ------------------------------ tarefas de casa (ficam no aparelho) ------------------------------ */
function guardarTarefa(t) {
  const hoje = new Date().toISOString().slice(0, 10);
  const todas = JSON.parse(localStorage.getItem("tui:tarefas") || "{}");
  todas[hoje] = [...(todas[hoje] || []).filter((x) => x.fichaId !== t.fichaId), t];
  localStorage.setItem("tui:tarefas", JSON.stringify(todas));
}
function desenharCartao(t) {
  const art = document.createElement("article");
  art.className = "cartao";
  const h = document.createElement("h2");
  h.textContent = t.titulo;
  const ol = document.createElement("ol");
  for (const p of t.passos) {
    const li = document.createElement("li");
    li.textContent = p;
    ol.append(li);
  }
  const bt = document.createElement("button");
  bt.type = "button";
  bt.textContent = "Ouvir de novo";
  bt.onclick = async () => {
    for (const p of [t.titulo, t.instrucao, ...t.passos]) await falar(p);
  };
  art.append(h, ol, bt);
  $("cartoes").append(art);
}
function adicionarDocumento(nome, html) {
  const url = URL.createObjectURL(new Blob([html], { type: "text/html" }));
  const li = document.createElement("li");
  const a = document.createElement("a");
  a.href = url;
  a.target = "_blank";
  a.rel = "noopener";
  a.textContent = `Abrir ${nome} para imprimir`;
  li.append(a);
  $("documentos").append(li);
}

/* ------------------------------ navegação ------------------------------ */
function irPara(tela) {
  estado.modo = tela;
  $("tela-inicio").hidden = tela !== "inicio";
  $("tela-dados").hidden = tela !== "dados";
  $("tela-vincular").hidden = tela !== "vincular";
  $("tela-conversa").hidden = ["inicio", "dados", "vincular"].includes(tela);
  if (tela === "inicio") {
    desligarCamera();
    sintese?.cancel();
    $("bt-consulta").hidden = !estado.criancaId;
    $("bt-ponto").hidden = !estado.criancaId;
    $("bt-dados").hidden = !estado.criancaId;
    $("bt-ja-tenho").hidden = !!estado.criancaId;
    $("acoes-ponto").hidden = true;
    $("etapa").hidden = true;
    $("cartoes").replaceChildren();
    $("documentos").replaceChildren();
    limparPalco();
    $("acoes-avaliacao").hidden = true;
    estado.avaliacao = false;
    $("etapa").querySelector(".relogio").lastChild.textContent = " de 30 min";
    document.body.classList.remove("alerta-vermelho");
  }
}

$("bt-cadastro").onclick = async () => {
  irPara("cadastro");
  await conectar();
  enviar({ tipo: "cadastro_comecar" });
};
$("bt-consulta").onclick = async () => {
  irPara("consulta");
  await conectar();
  enviar({ tipo: "abrir", criancaId: estado.criancaId, adultoPresente: true });
  await correnteVoz;
  await preparar();
};
$("bt-ponto").onclick = async () => {
  irPara("ponto");
  await conectar();
  $("acoes-ponto").hidden = false;
  enviar({ tipo: "ponto_comecar", criancaId: estado.criancaId });
};
$("bt-fim-ponto").onclick = () => enviar({ tipo: "ponto_fim" });
$("bt-tarefas").onclick = async () => {
  irPara("tarefas");
  const todas = JSON.parse(localStorage.getItem("tui:tarefas") || "{}");
  const dias = Object.keys(todas).sort();
  const ultimas = todas[dias[dias.length - 1]] || [];
  if (!ultimas.length) return falar("Ainda não tem tarefa de casa. Elas aparecem no fim de cada consulta.");
  ultimas.forEach(desenharCartao);
  await falar(`Tem ${ultimas.length === 1 ? "uma tarefa" : `${ultimas.length} tarefas`} para hoje.`);
};
$("bt-dados").onclick = async () => {
  irPara("dados");
  document.querySelectorAll(".nome-jovem").forEach((n) => (n.textContent = estado.nome || "o jovem"));
  fecharConfirmacao();
  $("codigo-vinculo").hidden = true;
  await conectar();
  enviar({ tipo: "dados_situacao", criancaId: estado.criancaId });
  falar(`Aqui você vê o que o Tuí guarda sobre ${estado.nome || "o jovem"}, baixa uma cópia, desliga permissões ou apaga tudo.`);
};
$("bt-baixar").onclick = () => enviar({ tipo: "dados_exportar", criancaId: estado.criancaId });
$("bt-apagar").onclick = () => {
  $("confirmar-apagar").hidden = false;
  $("bt-apagar").setAttribute("aria-expanded", "true");
  $("bt-nao-apagar").focus();
  falar("Tem certeza? Não dá para desfazer.");
};
function fecharConfirmacao() {
  $("confirmar-apagar").hidden = true;
  $("bt-apagar").setAttribute("aria-expanded", "false");
}
$("bt-nao-apagar").onclick = () => {
  fecharConfirmacao();
  $("bt-apagar").focus();
};
$("bt-sim-apagar").onclick = () => enviar({ tipo: "dados_apagar", criancaId: estado.criancaId, confirmado: true });
$("bt-dados-voltar").onclick = () => irPara("inicio");
$("bt-gerar-codigo").onclick = () => enviar({ tipo: "vinculo_gerar", criancaId: estado.criancaId });
$("bt-ja-tenho").onclick = async () => {
  irPara("vincular");
  $("erro-vincular").textContent = "";
  $("campo-codigo").value = "";
  $("campo-codigo").focus();
  await conectar();
  falar("No celular que já tem o cadastro, abra Dados e permissões e toque em Gerar código. Depois digite aqui os 6 números.");
};
$("form-vincular").onsubmit = (ev) => {
  ev.preventDefault();
  $("erro-vincular").textContent = "";
  enviar({ tipo: "vinculo_usar", codigo: $("campo-codigo").value });
};
$("bt-vincular-voltar").onclick = () => irPara("inicio");

function desenharPermissoes(lista) {
  $("permissoes").replaceChildren(
    ...lista.map((p) => {
      const li = document.createElement("li");
      li.className = "permissao";
      const nome = Object.assign(document.createElement("p"), { className: "permissao-nome", textContent: p.nome });
      const est = Object.assign(document.createElement("p"), { className: "permissao-estado", textContent: p.ligada ? "Ligada" : "Desligada" });
      li.append(nome, est);
      if (p.ligada) {
        const b = Object.assign(document.createElement("button"), { type: "button", className: "botao-secundario", textContent: "Desligar" });
        b.setAttribute("aria-label", `Desligar: ${p.nome}`);
        b.onclick = () => enviar({ tipo: "permissao_desligar", criancaId: estado.criancaId, permissao: p.tipo });
        li.append(b);
      }
      return li;
    }),
  );
}

$("bt-sair").onclick = () => {
  estado.ws?.close();
  estado.ws = null;
  irPara("inicio");
};
$("bt-sem-resposta").onclick = () => enviar({ tipo: "sem_resposta" });
$("bt-parar").onclick = () => enviar({ tipo: "parar_por_hoje" });
$("bt-fim-amostra").onclick = terminarAmostra;
$("bt-fala-adulto").onclick = (ev) => botaoFalar("adulto", ev.currentTarget);
$("bt-fala-crianca").onclick = (ev) => botaoFalar("crianca", ev.currentTarget);
document.querySelectorAll(".botao-resposta").forEach((b) => (b.onclick = () => responder(b.dataset.sim === "1")));

if (estado.nome) $("nome-crianca").textContent = estado.nome;
else $("nome-crianca").textContent = "hoje";
irPara("inicio");

if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
