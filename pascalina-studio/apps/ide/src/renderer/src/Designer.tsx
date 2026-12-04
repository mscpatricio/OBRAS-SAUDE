import { useCallback, useEffect, useMemo, useRef, useState, type CSSProperties, type DragEvent, type KeyboardEvent, type PointerEvent, type ReactNode } from 'react';
import {
  ALTURA_ABAS,
  ALTURA_MENU,
  PALETA,
  definir,
  descricaoDe,
  descricaoDoObjeto,
  encontrar,
  ehVisual,
  identDe,
  inteiroDe,
  leiauteDosFilhos,
  lerLfm,
  linhasDe,
  logicoDe,
  paginaAtiva,
  textoDe as textoProp,
  valorDe,
  type ObjetoLfm,
  type Retangulo,
} from '@pascalina/lfm';
import { adicionarComponente, editarLfm, removerComponente, type ParDeFontes } from '../../comum/designer';
import { aoMudar, desfazer, refazer, substituirTexto, textoDe } from './editor';
import { Inspetor } from './Inspetor';

const GRADE = 8;
const TAMANHO_MINIMO = 8;
const TIPO_ARRASTE = 'application/x-pascalina-classe';

const naGrade = (v: number): number => Math.round(v / GRADE) * GRADE;
const semAtalho = (texto: string): string => texto.replace(/&(.)/g, '$1');
const igual = (a: string, b: string): boolean => a.toLowerCase() === b.toLowerCase();

type Alca = 'n' | 's' | 'l' | 'o' | 'ne' | 'no' | 'se' | 'so';

interface Arrasto {
  nome: string;
  tipo: 'mover' | Alca;
  x0: number;
  y0: number;
  dx: number;
  dy: number;
  inicial: Retangulo;
}

interface Props {
  arquivoLfm: string;
  arquivoPas: string;
  aoAbrirCodigo: (arquivo: string, linha: number, coluna: number) => void;
  aoVerTexto: () => void;
}

/** Retangulo durante um arrasto, ja com a grade aplicada. */
function retanguloArrastado(a: Arrasto): Retangulo {
  const r = { ...a.inicial };
  if (a.tipo === 'mover') {
    r.x = naGrade(r.x + a.dx);
    r.y = naGrade(r.y + a.dy);
    return r;
  }
  // lados: n(orte), s(ul), l(este), o(este); cantos: ne, no, se, so
  const leste = a.tipo === 'l' || a.tipo === 'ne' || a.tipo === 'se';
  const oeste = a.tipo === 'o' || a.tipo === 'no' || a.tipo === 'so';
  const norte = a.tipo.startsWith('n');
  const sul = a.tipo.startsWith('s');
  if (leste) r.l = Math.max(TAMANHO_MINIMO, naGrade(a.inicial.l + a.dx));
  if (sul) r.a = Math.max(TAMANHO_MINIMO, naGrade(a.inicial.a + a.dy));
  if (oeste) {
    const direita = a.inicial.x + a.inicial.l;
    r.x = Math.min(naGrade(a.inicial.x + a.dx), direita - TAMANHO_MINIMO);
    r.l = direita - r.x;
  }
  if (norte) {
    const base = a.inicial.y + a.inicial.a;
    r.y = Math.min(naGrade(a.inicial.y + a.dy), base - TAMANHO_MINIMO);
    r.a = base - r.y;
  }
  return r;
}

/** Designer visual de um .lfm. Le e grava o texto do proprio arquivo: nao ha estado paralelo do formulario. */
export function Designer({ arquivoLfm, arquivoPas, aoAbrirCodigo, aoVerTexto }: Props) {
  const [versao, setVersao] = useState(0);
  const [selecionado, setSelecionado] = useState<string | null>(null);
  const [ferramenta, setFerramenta] = useState<string | null>(null);
  const [arrasto, setArrasto] = useState<Arrasto | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const superficie = useRef<HTMLDivElement>(null);

  // redesenha sempre que o texto do .lfm muda (pelo designer, pelo editor de texto ou por desfazer)
  useEffect(() => aoMudar(arquivoLfm, () => setVersao((v) => v + 1)), [arquivoLfm]);
  useEffect(() => {
    setSelecionado(null);
    setFerramenta(null);
    setAviso(null);
  }, [arquivoLfm]);

  const leitura = useMemo(() => {
    try {
      return { raiz: lerLfm(textoDe(arquivoLfm) ?? '').raiz, erro: null };
    } catch (e) {
      return { raiz: null, erro: e instanceof Error ? e.message : String(e) };
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [arquivoLfm, versao]);
  const raiz = leitura.raiz;

  const fontes = useCallback(
    (): ParDeFontes => ({ lfm: textoDe(arquivoLfm) ?? '', pas: textoDe(arquivoPas) ?? '' }),
    [arquivoLfm, arquivoPas],
  );

  /** Executa uma acao do designer e grava o resultado nos dois arquivos; erro vira aviso na barra. */
  const aplicar = useCallback(
    (acao: (par: ParDeFontes) => ParDeFontes): boolean => {
      try {
        const novo = acao(fontes());
        substituirTexto(arquivoPas, novo.pas);
        substituirTexto(arquivoLfm, novo.lfm);
        setAviso(null);
        return true;
      } catch (e) {
        setAviso(e instanceof Error ? e.message : String(e));
        return false;
      }
    },
    [arquivoLfm, arquivoPas, fontes],
  );

  const editar = useCallback(
    (mudar: (raiz: ObjetoLfm) => void): boolean => aplicar((par) => ({ ...par, lfm: editarLfm(par.lfm, mudar) })),
    [aplicar],
  );

  if (!raiz) {
    return (
      <div className="dsg-erro">
        <strong>O formulário não pôde ser desenhado.</strong>
        <p>{leitura.erro}</p>
        <button className="botao" onClick={aoVerTexto}>
          Corrigir no texto
        </button>
      </div>
    );
  }

  const selecao = selecionado ? (encontrar(raiz, selecionado)?.obj ?? null) : null;
  const larguraCliente = inteiroDe(raiz, 'ClientWidth', inteiroDe(raiz, 'Width', 320));
  const alturaCliente = inteiroDe(raiz, 'ClientHeight', inteiroDe(raiz, 'Height', 240));
  const menu = raiz.filhos.find((f) => igual(f.classe, 'TMainMenu') && igual(f.nome, identDe(raiz, 'Menu', f.nome)));

  // ---------- colocar componente novo ----------

  const colocar = (classe: string, alvoEl: Element | null, clienteX: number, clienteY: number): void => {
    const desc = descricaoDe(classe);
    if (!desc) return;
    let el = alvoEl?.closest<HTMLElement>('[data-nome]') ?? null;
    let pai: ObjetoLfm = raiz;
    if (desc.visual) {
      // sobe ate o primeiro componente que aceita filhos; abas recebem na pagina visivel
      while (el) {
        const obj = encontrar(raiz, el.dataset.nome!)?.obj;
        if (obj && igual(obj.classe, 'TPageControl')) {
          const pagina = paginaAtiva(obj);
          const elPagina = pagina && superficie.current?.querySelector<HTMLElement>(`[data-nome="${pagina.nome}"]`);
          if (pagina && elPagina) {
            pai = pagina;
            el = elPagina;
            break;
          }
        }
        if (obj && descricaoDoObjeto(raiz, obj)?.recipiente) {
          pai = obj;
          break;
        }
        el = el.parentElement?.closest<HTMLElement>('[data-nome]') ?? null;
      }
    }
    if (pai === raiz) el = superficie.current?.querySelector<HTMLElement>(`[data-nome="${raiz.nome}"]`) ?? null;
    const origem = el?.getBoundingClientRect();
    const left = origem ? naGrade(clienteX - origem.left) : GRADE;
    const top = origem ? naGrade(clienteY - origem.top) : GRADE;
    const criado = { nome: '' };
    const nomePai = pai.nome;
    const ok = aplicar((par) => {
      const r = adicionarComponente(par, nomePai, classe, { left, top });
      criado.nome = r.nome;
      return r.par;
    });
    if (ok) setSelecionado(criado.nome);
    setFerramenta(null);
    superficie.current?.focus();
  };

  // ---------- ponteiro ----------

  const aoApertar = (e: PointerEvent<HTMLDivElement>): void => {
    if (e.button !== 0) return;
    const alvo = e.target as HTMLElement;
    if (ferramenta) {
      e.preventDefault();
      colocar(ferramenta, alvo, e.clientX, e.clientY);
      return;
    }
    const el = alvo.closest<HTMLElement>('[data-nome]');
    if (!el) {
      setSelecionado(null);
      return;
    }
    const nome = el.dataset.nome!;
    const achado = encontrar(raiz, nome);
    if (!achado) return;
    setSelecionado(nome);
    const alca = alvo.dataset.alca as Alca | undefined;
    const ehRaiz = achado.obj === raiz;
    const fixo = igual(achado.obj.classe, 'TTabSheet') || igual(achado.obj.classe, 'TMenuItem');
    // a aba clicada vira a pagina ativa em vez de iniciar um arrasto
    if (alvo.dataset.pagina) return;
    if (fixo || (ehRaiz && !alca)) return;
    const inicial: Retangulo = ehRaiz
      ? { x: 0, y: 0, l: larguraCliente, a: alturaCliente }
      : {
          x: inteiroDe(achado.obj, 'Left'),
          y: inteiroDe(achado.obj, 'Top'),
          l: inteiroDe(achado.obj, 'Width', 28),
          a: inteiroDe(achado.obj, 'Height', 28),
        };
    // componente alinhado nao se move: a posicao vem do alinhamento
    const alinhado = !igual(identDe(achado.obj, 'Align', 'alNone'), 'alNone');
    if (!alca && alinhado) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    setArrasto({ nome, tipo: alca ?? 'mover', x0: e.clientX, y0: e.clientY, dx: 0, dy: 0, inicial });
  };

  const aoMover = (e: PointerEvent<HTMLDivElement>): void => {
    if (arrasto) setArrasto({ ...arrasto, dx: e.clientX - arrasto.x0, dy: e.clientY - arrasto.y0 });
  };

  const aoSoltar = (): void => {
    if (!arrasto) return;
    const a = arrasto;
    setArrasto(null);
    if (Math.abs(a.dx) < 3 && Math.abs(a.dy) < 3) return;
    const r = retanguloArrastado(a);
    editar((arvore) => {
      const obj = encontrar(arvore, a.nome)?.obj;
      if (!obj) return;
      if (obj === arvore) {
        // no formulario, tamanho e area cliente andam juntos
        for (const [prop, v] of [['Width', r.l], ['ClientWidth', r.l], ['Height', r.a], ['ClientHeight', r.a]] as const) {
          if (valorDe(obj, prop) !== undefined || prop === 'Width' || prop === 'Height') definir(obj, prop, { t: 'inteiro', v });
        }
        return;
      }
      definir(obj, 'Left', { t: 'inteiro', v: Math.max(0, r.x) });
      definir(obj, 'Top', { t: 'inteiro', v: Math.max(0, r.y) });
      if (a.tipo !== 'mover') {
        definir(obj, 'Width', { t: 'inteiro', v: r.l });
        definir(obj, 'Height', { t: 'inteiro', v: r.a });
      }
    });
  };

  // ---------- teclado ----------

  const excluir = (nome: string): void => {
    if (igual(nome, raiz.nome)) return;
    const pai = encontrar(raiz, nome)?.pai;
    if (aplicar((par) => removerComponente(par, nome))) setSelecionado(pai?.nome ?? null);
  };

  const aoTeclar = (e: KeyboardEvent<HTMLDivElement>): void => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
      e.preventDefault();
      if (e.shiftKey) refazer(arquivoLfm);
      else desfazer(arquivoLfm);
      return;
    }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'y') {
      e.preventDefault();
      refazer(arquivoLfm);
      return;
    }
    if (e.key === 'Escape') {
      if (ferramenta) setFerramenta(null);
      else if (selecao) setSelecionado(encontrar(raiz, selecao.nome)?.pai?.nome ?? null);
      return;
    }
    if (!selecao || selecao === raiz) return;
    if (e.key === 'Delete' || e.key === 'Backspace') {
      e.preventDefault();
      excluir(selecao.nome);
      return;
    }
    const passo = e.shiftKey ? GRADE : 1;
    const delta: Record<string, [number, number]> = { ArrowLeft: [-passo, 0], ArrowRight: [passo, 0], ArrowUp: [0, -passo], ArrowDown: [0, passo] };
    const d = delta[e.key];
    if (!d || valorDe(selecao, 'Left') === undefined) return;
    e.preventDefault();
    const nome = selecao.nome;
    editar((arvore) => {
      const obj = encontrar(arvore, nome)?.obj;
      if (!obj) return;
      definir(obj, 'Left', { t: 'inteiro', v: Math.max(0, inteiroDe(obj, 'Left') + d[0]) });
      definir(obj, 'Top', { t: 'inteiro', v: Math.max(0, inteiroDe(obj, 'Top') + d[1]) });
    });
  };

  const aoSoltarDaPaleta = (e: DragEvent<HTMLDivElement>): void => {
    const classe = e.dataTransfer.getData(TIPO_ARRASTE);
    if (!classe) return;
    e.preventDefault();
    colocar(classe, e.target as Element, e.clientX, e.clientY);
  };

  // ---------- desenho ----------

  const alcas = (nome: string, soTamanho: boolean): ReactNode =>
    (soTamanho ? (['l', 's', 'se'] as Alca[]) : (['no', 'n', 'ne', 'l', 'se', 's', 'so', 'o'] as Alca[])).map((a) => (
      <span key={a} className={`dsg-alca dsg-alca-${a}`} data-alca={a} data-nome={nome} />
    ));

  const desenharFilhos = (pai: ObjetoLfm, largura: number, altura: number): ReactNode => {
    const mapa = leiauteDosFilhos(pai, largura, altura);
    return [...mapa.entries()].map(([filho, ret]) => desenhar(filho, ret));
  };

  const conteudo = (obj: ObjetoLfm, ret: Retangulo): ReactNode => {
    const legenda = semAtalho(textoProp(obj, 'Caption'));
    switch (obj.classe.toLowerCase()) {
      case 'tlabel':
        return <span className="dsg-texto">{legenda}</span>;
      case 'tedit': {
        const texto = textoProp(obj, 'Text');
        return <span className={`dsg-texto${texto ? '' : ' dsg-dica'}`}>{texto || textoProp(obj, 'TextHint')}</span>;
      }
      case 'tbutton':
        return <span className="dsg-texto">{legenda}</span>;
      case 'tcombobox': {
        const itens = linhasDe(obj, 'Items.Strings');
        return (
          <>
            <span className="dsg-texto">{textoProp(obj, 'Text') || itens[inteiroDe(obj, 'ItemIndex', -1)] || ''}</span>
            <span className="dsg-seta">▾</span>
          </>
        );
      }
      case 'tcheckbox':
        return (
          <>
            <span className="dsg-caixa">{logicoDe(obj, 'Checked') ? '✓' : ''}</span>
            <span className="dsg-texto">{legenda}</span>
          </>
        );
      case 'tmemo':
        return <span className="dsg-texto dsg-linhas">{linhasDe(obj, 'Lines.Strings').join('\n')}</span>;
      case 'tdbgrid': {
        const colunas = valorDe(obj, 'Columns');
        const titulos =
          colunas?.t === 'colecao'
            ? colunas.itens.map((item) => {
                const titulo = item.propriedades.find((p) => igual(p.nome, 'Title.Caption'))?.valor;
                const largura = item.propriedades.find((p) => igual(p.nome, 'Width'))?.valor;
                return { titulo: titulo?.t === 'texto' ? titulo.v : '', largura: largura?.t === 'inteiro' ? largura.v : 64 };
              })
            : [];
        return (
          <div className="dsg-cabecalho-grade">
            <span style={{ width: 12 }} />
            {titulos.map((c, i) => (
              <span key={i} style={{ width: c.largura }}>
                {c.titulo}
              </span>
            ))}
          </div>
        );
      }
      case 'tpanel':
        return (
          <>
            {legenda && <span className="dsg-texto dsg-centro">{legenda}</span>}
            {desenharFilhos(obj, ret.l, ret.a)}
          </>
        );
      case 'tpagecontrol': {
        const ativa = paginaAtiva(obj);
        return (
          <>
            <div className="dsg-abas" style={{ height: ALTURA_ABAS }}>
              {obj.filhos
                .filter((f) => igual(f.classe, 'TTabSheet'))
                .map((pagina) => (
                  <span
                    key={pagina.nome}
                    className={`dsg-aba${pagina === ativa ? ' ativa' : ''}`}
                    data-nome={pagina.nome}
                    data-pagina="1"
                    onPointerDown={() => {
                      if (pagina === ativa) return;
                      const dona = obj.nome;
                      const nomePagina = pagina.nome;
                      editar((arvore) => {
                        const abas = encontrar(arvore, dona)?.obj;
                        if (!abas) return;
                        definir(abas, 'ActivePage', { t: 'ident', v: nomePagina });
                        const indice = abas.filhos.filter((f) => igual(f.classe, 'TTabSheet')).findIndex((f) => igual(f.nome, nomePagina));
                        definir(abas, 'TabIndex', { t: 'inteiro', v: indice });
                      });
                    }}
                  >
                    {semAtalho(textoProp(pagina, 'Caption', pagina.nome))}
                  </span>
                ))}
            </div>
            {desenharFilhos(obj, ret.l, ret.a)}
          </>
        );
      }
      case 'ttabsheet':
        return desenharFilhos(obj, ret.l, ret.a);
      default:
        // fora do catalogo: caixa com o nome da classe; os filhos continuam visiveis
        return (
          <>
            <span className="dsg-texto dsg-centro dsg-dica">{obj.classe}</span>
            {desenharFilhos(obj, ret.l, ret.a)}
          </>
        );
    }
  };

  const desenhar = (obj: ObjetoLfm, ret: Retangulo): ReactNode => {
    const emArrasto = arrasto && igual(arrasto.nome, obj.nome) ? retanguloArrastado(arrasto) : null;
    const r = emArrasto ?? ret;
    const marcado = selecao === obj;
    const conhecido = descricaoDe(obj.classe) !== null;
    const estilo: CSSProperties = { left: r.x, top: r.y, width: r.l, height: r.a };
    const apagado = !logicoDe(obj, 'Enabled', true) || !logicoDe(obj, 'Visible', true);
    // rotulo da LCL cresce com o texto, a menos que AutoSize esteja desligado
    const autoTamanho = igual(obj.classe, 'TLabel') && logicoDe(obj, 'AutoSize', true);
    return (
      <div
        key={obj.nome || `${obj.classe}-${r.x}-${r.y}`}
        className={`dsg-peca dsg-${conhecido ? obj.classe.toLowerCase() : 'desconhecido'}${marcado ? ' marcada' : ''}${apagado ? ' apagada' : ''}${autoTamanho ? ' dsg-auto' : ''}`}
        style={estilo}
        data-nome={obj.nome}
        title={`${obj.nome}: ${obj.classe}`}
      >
        {conteudo(obj, r)}
        {marcado && !igual(obj.classe, 'TTabSheet') && alcas(obj.nome, false)}
      </div>
    );
  };

  const naoVisuais = raiz.filhos.filter((f) => !ehVisual(f) && !igual(f.classe, 'TMenuItem'));
  const tamanhoRaiz = arrasto && igual(arrasto.nome, raiz.nome) ? retanguloArrastado(arrasto) : { l: larguraCliente, a: alturaCliente };

  return (
    <div className="dsg">
      <div className="dsg-paleta" role="toolbar" aria-label="Paleta de componentes">
        <h2>Paleta</h2>
        {PALETA.map((c) => (
          <button
            key={c.classe}
            className={`dsg-item-paleta${ferramenta === c.classe ? ' armado' : ''}`}
            aria-pressed={ferramenta === c.classe}
            title={`${c.classe} — clique aqui e depois no formulário, ou arraste`}
            draggable
            onDragStart={(e) => {
              e.dataTransfer.setData(TIPO_ARRASTE, c.classe);
              e.dataTransfer.effectAllowed = 'copy';
            }}
            onClick={() => setFerramenta(ferramenta === c.classe ? null : c.classe)}
          >
            <span className="dsg-classe">{c.classe}</span>
            <span className="dsg-rotulo">{c.rotulo}</span>
          </button>
        ))}
      </div>

      <div
        className={`dsg-superficie${ferramenta ? ' colocando' : ''}`}
        ref={superficie}
        tabIndex={0}
        onPointerDown={aoApertar}
        onPointerMove={aoMover}
        onPointerUp={aoSoltar}
        onPointerCancel={() => setArrasto(null)}
        onKeyDown={aoTeclar}
        onDragOver={(e) => {
          if (e.dataTransfer.types.includes(TIPO_ARRASTE)) e.preventDefault();
        }}
        onDrop={aoSoltarDaPaleta}
      >
        {aviso && (
          <div className="dsg-aviso" role="alert">
            {aviso}
          </div>
        )}
        <div className="dsg-janela" style={{ width: tamanhoRaiz.l }}>
          <div className="dsg-titulo">{textoProp(raiz, 'Caption', raiz.nome)}</div>
          {menu && (
            <div className="dsg-menu" style={{ height: ALTURA_MENU }}>
              {menu.filhos.map((item) => (
                <span key={item.nome} className={`dsg-item-menu${selecao === item ? ' marcada' : ''}`} data-nome={item.nome}>
                  {semAtalho(textoProp(item, 'Caption', item.nome))}
                </span>
              ))}
              {menu.filhos.length === 0 && <span className="dsg-dica">menu sem itens</span>}
            </div>
          )}
          <div
            className={`dsg-cliente${selecao === raiz ? ' marcada' : ''}`}
            data-nome={raiz.nome}
            style={{ width: tamanhoRaiz.l, height: tamanhoRaiz.a }}
          >
            {desenharFilhos(raiz, tamanhoRaiz.l, tamanhoRaiz.a)}
            {naoVisuais.map((obj) => {
              const pos = arrasto && igual(arrasto.nome, obj.nome) ? retanguloArrastado(arrasto) : { x: inteiroDe(obj, 'Left'), y: inteiroDe(obj, 'Top') };
              return (
                <div
                  key={obj.nome}
                  className={`dsg-nao-visual${selecao === obj ? ' marcada' : ''}`}
                  style={{ left: pos.x, top: pos.y }}
                  data-nome={obj.nome}
                  title={`${obj.nome}: ${obj.classe} (não aparece no programa)`}
                >
                  {obj.classe.replace(/^T/, '').slice(0, 2)}
                </div>
              );
            })}
            {selecao === raiz && alcas(raiz.nome, true)}
          </div>
        </div>
      </div>

      <Inspetor
        raiz={raiz}
        selecao={selecao}
        aoSelecionar={setSelecionado}
        aplicar={aplicar}
        editar={editar}
        aoExcluir={excluir}
        aoAbrirCodigo={(linha, coluna) => aoAbrirCodigo(arquivoPas, linha, coluna)}
      />
    </div>
  );
}
