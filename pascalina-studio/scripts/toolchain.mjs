#!/usr/bin/env node
// Mostra a toolchain que a IDE vai usar e prepara a pasta resources/toolchain/.
//
//   node scripts/toolchain.mjs            mostra o que foi encontrado
//   node scripts/toolchain.mjs --vincular Linux/macOS: liga o Lazarus do sistema em resources/toolchain/lazarus
//   node scripts/toolchain.mjs --baixar   Windows: baixa o instalador oficial e instala em resources/toolchain/lazarus
//
// ATENCAO: --baixar ainda nao foi exercitado em Windows (ver docs/ESTADO.md).

import { execFileSync, spawnSync } from 'node:child_process';
import { createWriteStream, existsSync, mkdirSync, realpathSync, symlinkSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { Readable } from 'node:stream';
import { pipeline } from 'node:stream/promises';
import { fileURLToPath } from 'node:url';

const raiz = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const destino = path.join(raiz, 'resources', 'toolchain', 'lazarus');
const exe = process.platform === 'win32' ? '.exe' : '';
const URL_WINDOWS =
  process.env.PASCALINA_LAZARUS_URL ??
  'https://sourceforge.net/projects/lazarus/files/Lazarus%20Windows%2064%20bits/Lazarus%203.6/lazarus-3.6-fpc-3.2.2-win64.exe/download';

function noPath(nome) {
  const sep = process.platform === 'win32' ? ';' : ':';
  for (const pasta of (process.env.PATH ?? '').split(sep)) {
    const candidato = path.join(pasta, nome + exe);
    if (pasta && existsSync(candidato)) return candidato;
  }
  return null;
}

function mostrar() {
  const embarcado = path.join(destino, 'lazbuild' + exe);
  const lazbuild = existsSync(embarcado) ? embarcado : noPath('lazbuild');
  if (!lazbuild) {
    console.log('Toolchain não encontrada: instale o Lazarus ou rode este script com --vincular / --baixar.');
    return false;
  }
  console.log(`lazbuild: ${lazbuild} (${lazbuild === embarcado ? 'embarcada' : 'sistema'})`);
  const fpc = noPath('fpc');
  if (fpc) console.log(`fpc:      ${fpc} (versão ${execFileSync(fpc, ['-iV']).toString().trim()})`);
  return true;
}

function vincular() {
  const lazbuild = noPath('lazbuild');
  if (!lazbuild) throw new Error('lazbuild não está no PATH; instale o Lazarus primeiro.');
  const dirLazarus = path.dirname(realpathSync(lazbuild));
  if (!existsSync(path.join(dirLazarus, 'lcl'))) {
    throw new Error(`${dirLazarus} não parece uma pasta do Lazarus (falta lcl/).`);
  }
  if (existsSync(destino)) throw new Error(`${destino} já existe.`);
  mkdirSync(path.dirname(destino), { recursive: true });
  symlinkSync(dirLazarus, destino, 'dir');
  console.log(`${destino} -> ${dirLazarus}`);
}

async function baixar() {
  if (process.platform !== 'win32') throw new Error('--baixar é só para Windows; em Linux/macOS use --vincular.');
  if (existsSync(destino)) throw new Error(`${destino} já existe.`);
  const instalador = path.join(os.tmpdir(), 'lazarus-instalador.exe');
  console.log(`Baixando ${URL_WINDOWS}`);
  const resposta = await fetch(URL_WINDOWS, { redirect: 'follow' });
  if (!resposta.ok || !resposta.body) throw new Error(`Download falhou: HTTP ${resposta.status}`);
  await pipeline(Readable.fromWeb(resposta.body), createWriteStream(instalador));
  console.log(`Instalando em ${destino} (silencioso; pode levar alguns minutos)`);
  const r = spawnSync(instalador, ['/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/NOICONS', `/DIR=${destino}`], {
    stdio: 'inherit',
  });
  if (r.status !== 0) throw new Error(`Instalador terminou com código ${r.status}`);
}

try {
  if (process.argv.includes('--vincular')) vincular();
  else if (process.argv.includes('--baixar')) await baixar();
  process.exit(mostrar() ? 0 : 1);
} catch (e) {
  console.error(`Erro: ${e.message}`);
  process.exit(1);
}
