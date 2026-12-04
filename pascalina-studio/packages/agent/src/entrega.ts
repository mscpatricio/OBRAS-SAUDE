// Entrega: copia o executavel para dist/ e escreve o LEIA-ME.txt de quem vai usar o programa.

import { copyFile, mkdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { registrarCommit } from './git';
import { listarArquivos, type ConfigAgente } from './projeto';

async function usaSqlite(dir: string): Promise<boolean> {
  for (const arquivo of await listarArquivos(dir)) {
    if (/\.(pas|pp|lpr)$/i.test(arquivo) && /\bsqlite3conn\b/i.test(await readFile(path.join(dir, arquivo), 'utf8'))) return true;
  }
  return false;
}

export async function entregar(dir: string, executavel: string, config: ConfigAgente): Promise<{ executavel: string; leiame: string }> {
  const dist = path.join(dir, 'dist');
  await mkdir(dist, { recursive: true });
  const nome = path.basename(executavel);
  await copyFile(executavel, path.join(dist, nome));

  const sqlite = await usaSqlite(dir);
  const plano = config.plano;
  const linhas = [
    config.nome,
    '='.repeat(config.nome.length),
    '',
    plano?.resumo ?? config.descricao ?? '',
    '',
    'Como usar',
    '---------',
    `Abra o arquivo ${nome} desta pasta. Não é preciso instalar nada além dos requisitos abaixo.`,
    ...(plano && plano.formularios.length > 0
      ? ['', 'Telas', '-----', ...plano.formularios.map((f) => `- ${f.titulo || f.nome}: ${f.descricao}`)]
      : []),
    '',
    'Requisitos',
    '----------',
    ...(sqlite
      ? [
          '- Windows: o arquivo sqlite3.dll precisa estar na mesma pasta do executável.',
          '- Linux: bibliotecas GTK2 e SQLite 3 (pacotes libgtk2.0-0 e libsqlite3-0).',
          '- O banco de dados é um arquivo criado na primeira execução, ao lado do executável. Copie esse arquivo para fazer backup.',
        ]
      : ['- Linux: biblioteca GTK2 (pacote libgtk2.0-0). Windows: nenhum.']),
    '',
    `Gerado pelo PASCALINA Studio em ${new Date().toLocaleDateString('pt-BR')}. Código-fonte em Object Pascal (Free Pascal/Lazarus), na pasta acima desta.`,
    '',
  ];
  await writeFile(path.join(dist, 'LEIA-ME.txt'), linhas.join('\n'), 'utf8');
  await registrarCommit(dir, 'agente: build limpo e entrega em dist/');
  return { executavel: `dist/${nome}`, leiame: 'dist/LEIA-ME.txt' };
}
