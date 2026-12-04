// Coerencia entre o .lfm e a unit do formulario. O compilador nao le o .lfm: um componente sem
// campo na classe ou um evento sem metodo so quebram quando o programa abre. Aqui isso vira erro de build.

import { existsSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { ErroLfm, lerLfm, manipuladoresDe, percorrer, type ObjetoLfm } from '@pascalina/lfm';
import { extrairClasses } from '@pascalina/pascal-parser';
import type { MensagemCompilador } from '@pascalina/build';
import { listarArquivos } from './projeto';

function erro(arquivo: string, mensagem: string, linha: number | null = null): MensagemCompilador {
  return { arquivo, linha, coluna: linha ? 1 : null, nivel: 'erro', codigo: null, mensagem };
}

/** Problemas de um par .lfm/.pas, ja no formato das mensagens do compilador. */
export function conferirFormulario(arquivoLfm: string, lfm: string, arquivoPas: string, pas: string): MensagemCompilador[] {
  let raiz: ObjetoLfm;
  try {
    raiz = lerLfm(lfm).raiz;
  } catch (e) {
    const linha = e instanceof ErroLfm ? e.linha : null;
    return [erro(arquivoLfm, `O formulário não pôde ser lido: ${e instanceof Error ? e.message : String(e)}`, linha)];
  }
  const problemas: MensagemCompilador[] = [];
  const classe = extrairClasses(pas).find((c) => c.nome.toLowerCase() === raiz.classe.toLowerCase());
  if (!classe) {
    return [erro(arquivoLfm, `O formulário é da classe ${raiz.classe}, mas ${arquivoPas} não declara essa classe.`)];
  }
  if (!/\{\$R\s+\*\.lfm\}/i.test(pas)) {
    problemas.push(erro(arquivoPas, 'Falta a diretiva {$R *.lfm} na seção implementation: sem ela o formulário não é carregado.'));
  }
  const membros = new Set(classe.membros.map((m) => m.nome.toLowerCase()));
  percorrer(raiz, (obj) => {
    if (obj === raiz || !obj.nome) return;
    if (!membros.has(obj.nome.toLowerCase())) {
      problemas.push(
        erro(arquivoPas, `O componente ${obj.nome}: ${obj.classe} está no ${arquivoLfm}, mas não é campo da classe ${classe.nome}.`, classe.linha),
      );
    }
  });
  for (const metodo of manipuladoresDe(raiz)) {
    if (!membros.has(metodo.toLowerCase())) {
      problemas.push(
        erro(arquivoPas, `O ${arquivoLfm} liga um evento ao método ${metodo}, que não existe na classe ${classe.nome}.`, classe.linha),
      );
    }
  }
  return problemas;
}

/** Confere todos os formularios do projeto. */
export async function conferirFormularios(dir: string): Promise<MensagemCompilador[]> {
  const problemas: MensagemCompilador[] = [];
  for (const arquivo of await listarArquivos(dir)) {
    if (!/\.lfm$/i.test(arquivo)) continue;
    const unit = arquivo.replace(/\.lfm$/i, '.pas');
    if (!existsSync(path.join(dir, unit))) {
      problemas.push(erro(arquivo, `O formulário não tem a unit ${unit} ao lado.`));
      continue;
    }
    problemas.push(
      ...conferirFormulario(arquivo, await readFile(path.join(dir, arquivo), 'utf8'), unit, await readFile(path.join(dir, unit), 'utf8')),
    );
  }
  return problemas;
}
