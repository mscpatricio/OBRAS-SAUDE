// Ferramentas diagrama_classes e perguntar_pessoa.

import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { extrairClasses, type ClassePascal, type Visibilidade } from '@pascalina/pascal-parser';
import { listarArquivos } from '../projeto';
import type { Ferramenta } from '../tipos';

const SINAL: Record<Visibilidade, string> = { private: '-', protected: '#', public: '+', published: '+' };

/** Tipos genericos usam ~ no Mermaid: TObjectList<TCliente> -> TObjectList~TCliente~. */
const tipoMermaid = (tipo: string): string => tipo.replace(/</g, '~').replace(/>/g, '~').replace(/\s+/g, ' ');

/** Diagrama de classes em Mermaid a partir das classes lidas dos fontes. */
export function gerarDiagrama(classes: ClassePascal[]): string {
  const linhas = ['classDiagram'];
  const nomes = new Set(classes.map((c) => c.nome.toLowerCase()));
  for (const c of classes) {
    linhas.push(`  class ${c.nome} {`);
    if (c.especie === 'interface') linhas.push('    <<interface>>');
    for (const m of c.membros) {
      // componentes do formulario (published, sem prefixo F) poluem o diagrama: ficam de fora
      if (m.especie === 'campo' && m.visibilidade === 'published') continue;
      const tipo = m.tipo ? ` ${tipoMermaid(m.tipo)}` : '';
      linhas.push(`    ${SINAL[m.visibilidade]}${m.nome}${m.especie === 'metodo' ? '()' : ''}${tipo}`);
    }
    linhas.push('  }');
  }
  for (const c of classes) {
    if (c.pai) linhas.push(`  ${c.pai} <|-- ${c.nome}`);
    for (const i of c.interfaces) linhas.push(`  ${i} <|.. ${c.nome}`);
    // associacao: campo ou propriedade cujo tipo cita outra classe do projeto
    const citadas = new Set<string>();
    for (const m of c.membros) {
      if (m.especie === 'metodo') continue;
      for (const palavra of m.tipo.match(/[A-Za-z_]\w*/g) ?? []) {
        if (nomes.has(palavra.toLowerCase()) && palavra.toLowerCase() !== c.nome.toLowerCase()) citadas.add(palavra);
      }
    }
    for (const outra of citadas) linhas.push(`  ${c.nome} --> ${outra}`);
  }
  return linhas.join('\n');
}

export async function classesDoProjeto(dir: string): Promise<ClassePascal[]> {
  const classes: ClassePascal[] = [];
  for (const arquivo of await listarArquivos(dir)) {
    if (!/\.(pas|pp)$/i.test(arquivo)) continue;
    classes.push(...extrairClasses(await readFile(path.join(dir, arquivo), 'utf8')));
  }
  return classes;
}

export const diagramaClasses: Ferramenta = {
  nome: 'diagrama_classes',
  descricao:
    'Gera o diagrama de classes do projeto em Mermaid (classDiagram), lido das units .pas: classes, interfaces, herança, ' +
    'membros com visibilidade e associações entre classes do projeto.',
  esquema: { type: 'object', properties: {}, additionalProperties: false },
  somenteLeitura: true,
  resumir: () => 'Gerar o diagrama de classes',
  async executar(_entrada, ctx) {
    const classes = await classesDoProjeto(ctx.dir);
    return classes.length === 0 ? 'O projeto ainda não declara classes.' : gerarDiagrama(classes);
  },
};

export const perguntarPessoa: Ferramenta = {
  nome: 'perguntar_pessoa',
  descricao:
    'Faz uma pergunta à pessoa que está usando a IDE e espera a resposta. Use quando faltar uma decisão que só ela pode tomar ' +
    '(regra de negócio ambígua, escolha entre caminhos com consequências diferentes). Não use para confirmar o óbvio. ' +
    'Ofereça opções quando houver poucas respostas possíveis; a pessoa também pode responder com texto livre.',
  esquema: {
    type: 'object',
    properties: {
      pergunta: { type: 'string', description: 'A pergunta, em português, completa por si só' },
      opcoes: { type: 'array', items: { type: 'string' }, description: 'Até 4 respostas prontas. Opcional.' },
    },
    required: ['pergunta'],
    additionalProperties: false,
  },
  somenteLeitura: true,
  resumir: () => 'Perguntar à pessoa',
  async executar(entrada, ctx) {
    const opcoes = ((entrada.opcoes as string[] | undefined) ?? []).slice(0, 4);
    const resposta = await ctx.perguntar(entrada.pergunta as string, opcoes);
    return `Resposta da pessoa: ${resposta}`;
  },
};
