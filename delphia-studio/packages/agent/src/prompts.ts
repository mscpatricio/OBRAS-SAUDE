// Prompts de sistema: uma base comum (convencoes e fatos do Free Pascal) mais o texto do modo.

import base from './prompts/base.md?raw';
import arquiteto from './prompts/arquiteto.md?raw';
import construtor from './prompts/construtor.md?raw';
import corretor from './prompts/corretor.md?raw';
import revisor from './prompts/revisor.md?raw';
import professor from './prompts/professor.md?raw';
import type { Modo } from './tipos';

const POR_MODO: Record<Modo, string> = { arquiteto, construtor, corretor, revisor, professor };

export function sistemaDe(modo: Modo): string {
  return `${base.trim()}\n\n${POR_MODO[modo].trim()}\n`;
}
