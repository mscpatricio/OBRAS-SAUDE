/**
 * Canal A no servidor: transforma a fala gravada no celular em texto.
 *
 * O celular grava Opus em baixa taxa (≈ 2 kB por segundo) e manda a fala
 * inteira quando a pessoa termina. Aqui o áudio é decodificado e transcrito
 * **em memória** e descartado: nada vai para disco nem para terceiros
 * (`docs/conformidade/ripd.md`, §4.3).
 *
 * Whisper "conserta" a pronúncia: o texto serve para entender a conversa e
 * para o semáforo, nunca para julgar a fala do jovem. Julgar é do canal B.
 */
import { spawn } from "node:child_process";

export interface Transcricao {
  texto: string;
  /**
   * Confiança da transcrição (canal A), não da pronúncia. O pipeline não
   * devolve uma medida própria: valor fixo quando há texto, zero quando não há.
   */
  confianca: number;
  ms: number;
}

export interface Transcritor {
  transcrever(audio: Buffer): Promise<Transcricao>;
}

/** Limites: uma fala, não uma gravação longa. */
export const MAX_SEGUNDOS = 30;
export const MAX_BYTES = 256 * 1024;
const TAXA = 16_000;

export class ErroDeAudio extends Error {}

/** Decodifica qualquer formato que o ffmpeg conheça para PCM mono 16 kHz, sem tocar no disco. */
export function decodificar(audio: Buffer): Promise<Float32Array> {
  if (audio.length === 0) return Promise.reject(new ErroDeAudio("áudio vazio"));
  if (audio.length > MAX_BYTES) return Promise.reject(new ErroDeAudio("áudio grande demais"));
  return new Promise((ok, falha) => {
    const p = spawn("ffmpeg", ["-loglevel", "error", "-i", "pipe:0", "-t", String(MAX_SEGUNDOS), "-f", "f32le", "-ar", String(TAXA), "-ac", "1", "pipe:1"], {
      stdio: ["pipe", "pipe", "pipe"],
    });
    const partes: Buffer[] = [];
    let erro = "";
    p.stdout.on("data", (d: Buffer) => partes.push(d));
    p.stderr.on("data", (d: Buffer) => (erro += d.toString()));
    p.on("error", (e) => falha(new ErroDeAudio(`ffmpeg indisponível: ${e.message}`)));
    p.on("close", (codigo) => {
      if (codigo !== 0) return falha(new ErroDeAudio(`não consegui ler o áudio: ${erro.slice(0, 200)}`));
      const pcm = Buffer.concat(partes);
      // cópia alinhada: o Buffer pode não começar num múltiplo de 4
      ok(new Float32Array(pcm.buffer.slice(pcm.byteOffset, pcm.byteOffset + pcm.byteLength - (pcm.byteLength % 4))));
    });
    p.stdin.on("error", () => {}); // ffmpeg pode fechar a entrada antes do fim
    p.stdin.end(audio);
  });
}

/** Energia média: fala sem voz não vai para o modelo (Whisper inventa texto no silêncio). */
export function temVoz(pcm: Float32Array, limiar = 0.005): boolean {
  if (pcm.length < TAXA * 0.2) return false;
  let soma = 0;
  for (const x of pcm) soma += x * x;
  return Math.sqrt(soma / pcm.length) >= limiar;
}

/** Frases que o Whisper costuma inventar em silêncio ou ruído. */
const ALUCINACOES = [/legendas? (pela|por)/i, /obrigad[oa] por assistir/i, /inscreva-se/i, /^[\s.…]*$/];

type Pipeline = (audio: Float32Array, opcoes: Record<string, unknown>) => Promise<{ text: string } | Array<{ text: string }>>;

/**
 * Whisper rodando no próprio servidor (transformers.js + ONNX). O modelo é
 * baixado uma vez para `TUI_MODELOS_DIR` e fica em cache.
 * Uma transcrição por vez; as outras esperam na fila.
 */
export class WhisperLocal implements Transcritor {
  private carregando?: Promise<Pipeline>;
  private fila: Promise<unknown> = Promise.resolve();

  constructor(
    private readonly modelo = process.env.TUI_STT_MODELO ?? "onnx-community/whisper-small",
    private readonly pastaModelos = process.env.TUI_MODELOS_DIR,
  ) {}

  /** Carrega antes do primeiro uso, para a primeira fala não esperar. */
  aquecer(): Promise<unknown> {
    return this.pipeline();
  }

  private pipeline(): Promise<Pipeline> {
    this.carregando ??= (async () => {
      const t = await import("@huggingface/transformers");
      if (this.pastaModelos) t.env.cacheDir = this.pastaModelos;
      return (await t.pipeline("automatic-speech-recognition", this.modelo, { dtype: "q8" })) as unknown as Pipeline;
    })();
    return this.carregando;
  }

  transcrever(audio: Buffer): Promise<Transcricao> {
    const tarefa = this.fila.then(async () => {
      const inicio = Date.now();
      const pcm = await decodificar(audio);
      if (!temVoz(pcm)) return { texto: "", confianca: 0, ms: Date.now() - inicio };
      const asr = await this.pipeline();
      const r = await asr(pcm, { language: "portuguese", task: "transcribe" });
      let texto = (Array.isArray(r) ? r.map((x) => x.text).join(" ") : r.text).trim();
      if (ALUCINACOES.some((a) => a.test(texto))) texto = "";
      return { texto, confianca: texto ? 0.8 : 0, ms: Date.now() - inicio };
    });
    this.fila = tarefa.catch(() => undefined);
    return tarefa;
  }
}
