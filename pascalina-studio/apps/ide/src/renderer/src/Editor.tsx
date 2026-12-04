import { useEffect, useRef } from 'react';
import { modeloDe, monaco } from './editor';

export interface Alvo {
  linha: number;
  coluna: number;
  /** Muda a cada pedido, para repetir o salto mesmo quando a posicao e a mesma. */
  seq: number;
}

interface Props {
  /** Arquivo em edicao; o modelo ja deve existir. */
  arquivo: string;
  alvo: Alvo | null;
  aoSalvar: () => void;
  aoIrParaDeclaracao: (identificador: string, linhaAtual: number) => void;
  aoMoverCursor: (linha: number, coluna: number) => void;
}

/** Um unico editor Monaco; trocar de aba troca o modelo e preserva cursor e rolagem de cada arquivo. */
export function Editor({ arquivo, alvo, aoSalvar, aoIrParaDeclaracao, aoMoverCursor }: Props) {
  const caixa = useRef<HTMLDivElement>(null);
  const editor = useRef<monaco.editor.IStandaloneCodeEditor | null>(null);
  const visoes = useRef(new Map<string, monaco.editor.ICodeEditorViewState | null>());
  const arquivoAtual = useRef<string | null>(null);
  // as acoes do Monaco sao registradas uma vez; os callbacks mais novos ficam aqui
  const acoes = useRef({ aoSalvar, aoIrParaDeclaracao, aoMoverCursor });
  acoes.current = { aoSalvar, aoIrParaDeclaracao, aoMoverCursor };

  useEffect(() => {
    const ed = monaco.editor.create(caixa.current!, {
      model: null,
      theme: 'pascalina',
      automaticLayout: true,
      fontSize: 13,
      fontFamily: "ui-monospace, 'Cascadia Mono', 'JetBrains Mono', Menlo, Consolas, monospace",
      tabSize: 2,
      insertSpaces: true,
      minimap: { enabled: false },
      scrollBeyondLastLine: false,
      renderWhitespace: 'selection',
      folding: true,
      // dobra por indentacao: funciona para begin..end, class..end e object..end do .lfm
      foldingStrategy: 'indentation',
      fixedOverflowWidgets: true,
    });
    editor.current = ed;

    ed.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.KeyS, () => acoes.current.aoSalvar());
    ed.addAction({
      id: 'pascalina.irParaDeclaracao',
      label: 'Ir para declaração',
      keybindings: [monaco.KeyCode.F12],
      contextMenuGroupId: 'navigation',
      contextMenuOrder: 1,
      run: (e) => {
        const posicao = e.getPosition();
        const palavra = posicao && e.getModel()?.getWordAtPosition(posicao);
        if (posicao && palavra) acoes.current.aoIrParaDeclaracao(palavra.word, posicao.lineNumber);
      },
    });
    ed.onDidChangeCursorPosition((e) => acoes.current.aoMoverCursor(e.position.lineNumber, e.position.column));

    return () => {
      ed.dispose();
      editor.current = null;
    };
  }, []);

  // troca de arquivo
  useEffect(() => {
    const ed = editor.current;
    if (!ed) return;
    if (arquivoAtual.current) visoes.current.set(arquivoAtual.current, ed.saveViewState());
    ed.setModel(modeloDe(arquivo));
    const visao = visoes.current.get(arquivo);
    if (visao) ed.restoreViewState(visao);
    arquivoAtual.current = arquivo;
    ed.focus();
    const p = ed.getPosition();
    if (p) acoes.current.aoMoverCursor(p.lineNumber, p.column);
  }, [arquivo]);

  // salto para a linha do erro ou da declaracao
  useEffect(() => {
    const ed = editor.current;
    if (!ed || !alvo) return;
    const posicao = { lineNumber: alvo.linha, column: alvo.coluna };
    ed.setPosition(posicao);
    ed.revealPositionInCenter(posicao);
    ed.focus();
  }, [arquivo, alvo]);

  return <div className="editor" ref={caixa} />;
}
