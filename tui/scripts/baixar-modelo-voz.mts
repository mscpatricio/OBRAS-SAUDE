// Baixa o modelo de transcrição para TUI_MODELOS_DIR (usado no Docker, para o primeiro uso não esperar).
import { WhisperLocal } from "../src/voz/transcricao.js";
await new WhisperLocal().aquecer();
console.log("modelo pronto:", process.env.TUI_STT_MODELO ?? "onnx-community/whisper-small");
