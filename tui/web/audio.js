// Medidas de áudio da avaliação, feitas no aparelho (nada de áudio sai do celular).
// São medidas de triagem com confiança declarada; ambiente ruim → confiança baixa → o servidor
// marca para repetir em vez de julgar.

const QUADRO_MS = 20;

async function gravar(segundos) {
  const s = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
  const ac = new AudioContext();
  const an = ac.createAnalyser();
  an.fftSize = 2048;
  ac.createMediaStreamSource(s).connect(an);
  const buf = new Float32Array(an.fftSize);
  const quadros = []; // { rms, zcr, pico }
  const fim = performance.now() + segundos * 1000;
  while (performance.now() < fim) {
    an.getFloatTimeDomainData(buf);
    let soma = 0, cruz = 0, pico = 0;
    for (let i = 0; i < buf.length; i++) {
      const x = buf[i];
      soma += x * x;
      if (i && (x >= 0) !== (buf[i - 1] >= 0)) cruz++;
      if (Math.abs(x) > pico) pico = Math.abs(x);
    }
    quadros.push({ rms: Math.sqrt(soma / buf.length), zcr: cruz / buf.length, pico });
    await new Promise((r) => setTimeout(r, QUADRO_MS));
  }
  s.getTracks().forEach((t) => t.stop());
  ac.close();
  return quadros;
}

const mediana = (xs) => {
  const o = [...xs].sort((a, b) => a - b);
  return o.length ? o[Math.floor(o.length / 2)] : 0;
};

/** Ruído de fundo (RMS) com a sala em silêncio. Valor = RMS; confiança cai com o ruído. */
async function qualidade(segundos) {
  const q = await gravar(segundos);
  const ruido = mediana(q.map((x) => x.rms));
  const confianca = ruido < 0.01 ? 0.95 : ruido < 0.03 ? 0.75 : 0.4;
  localStorage.setItem("tui:ruido", String(ruido));
  return { valor: Math.round(ruido * 10000) / 10000, confianca };
}

/** Tempo máximo de fonação: maior trecho contínuo de voz (energia alta e poucas passagens por zero). */
async function tmf(segundos) {
  const q = await gravar(segundos);
  const ruido = Number(localStorage.getItem("tui:ruido") || 0.01);
  const limiar = Math.max(ruido * 3, 0.02);
  let melhor = 0, atual = 0, lacuna = 0;
  for (const x of q) {
    const voz = x.rms > limiar && x.zcr < 0.15;
    if (voz) { atual += 1 + lacuna; lacuna = 0; }
    else if (atual && lacuna < 7) lacuna++; // tolera ~150 ms de falha
    else { melhor = Math.max(melhor, atual); atual = 0; lacuna = 0; }
  }
  melhor = Math.max(melhor, atual);
  const seg = (melhor * QUADRO_MS) / 1000;
  const estourou = q.filter((x) => x.pico > 0.99).length / q.length > 0.01;
  const confianca = seg < 0.5 ? 0.3 : estourou ? 0.5 : ruido < 0.01 ? 0.85 : 0.6;
  return { valor: Math.round(seg * 10) / 10, confianca };
}

/** Diadococinesia: sílabas por segundo, contando subidas do envelope de energia. */
async function ddk(segundos) {
  const q = await gravar(segundos);
  const ruido = Number(localStorage.getItem("tui:ruido") || 0.01);
  const limiar = Math.max(ruido * 4, 0.025);
  let silabas = 0, abaixo = 3, primeiro = -1, ultimo = -1;
  q.forEach((x, i) => {
    if (x.rms > limiar) {
      if (abaixo >= 2) { silabas++; if (primeiro < 0) primeiro = i; ultimo = i; }
      abaixo = 0;
    } else abaixo++;
  });
  const dur = primeiro >= 0 ? ((ultimo - primeiro + 1) * QUADRO_MS) / 1000 : 0;
  const taxa = dur > 1 ? silabas / dur : 0;
  const confianca = silabas < 6 ? 0.3 : ruido < 0.01 ? 0.7 : 0.5;
  return { valor: Math.round(taxa * 10) / 10, confianca };
}

export async function medirAudio(medida, segundos) {
  try {
    if (medida === "qualidade") return await qualidade(segundos);
    if (medida === "tmf") return await tmf(segundos);
    return await ddk(segundos);
  } catch {
    // sem microfone: medida sem confiança (vira "repetir", nunca "alterado")
    return { valor: 0, confianca: 0 };
  }
}
