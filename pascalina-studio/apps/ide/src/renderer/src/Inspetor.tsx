import { useEffect, useState, type ReactNode } from 'react';
import {
  definir,
  descricaoDoObjeto,
  encontrar,
  gravarDoEditor,
  identDe,
  lerNoEditor,
  valorDe,
  type DescPropriedade,
  type ObjetoLfm,
  type ValorEditor,
} from '@pascalina/lfm';
import { adicionarComponente, desligarEvento, ligarEvento, nomePadraoDoMetodo, renomearComponente, type ParDeFontes } from '../../comum/designer';

interface Props {
  raiz: ObjetoLfm;
  selecao: ObjetoLfm | null;
  aoSelecionar: (nome: string) => void;
  aplicar: (acao: (par: ParDeFontes) => ParDeFontes) => boolean;
  editar: (mudar: (raiz: ObjetoLfm) => void) => boolean;
  aoExcluir: (nome: string) => void;
  aoAbrirCodigo: (linha: number, coluna: number) => void;
}

/** Campo de texto que so grava ao sair ou no Enter; Esc devolve o valor original. */
function Campo(props: { id: string; valor: string; tipo?: 'text' | 'number'; somenteLeitura?: boolean; aoGravar: (valor: string) => void }) {
  const [rascunho, setRascunho] = useState(props.valor);
  useEffect(() => setRascunho(props.valor), [props.valor]);
  const gravar = (): void => {
    if (rascunho !== props.valor) props.aoGravar(rascunho);
  };
  return (
    <input
      id={props.id}
      type={props.tipo ?? 'text'}
      value={rascunho}
      readOnly={props.somenteLeitura}
      spellCheck={false}
      onChange={(e) => setRascunho(e.target.value)}
      onBlur={gravar}
      onKeyDown={(e) => {
        if (e.key === 'Enter') e.currentTarget.blur();
        if (e.key === 'Escape') setRascunho(props.valor);
        e.stopPropagation();
      }}
    />
  );
}

function CampoLinhas(props: { id: string; linhas: string[]; aoGravar: (linhas: string[]) => void }) {
  const texto = props.linhas.join('\n');
  const [rascunho, setRascunho] = useState(texto);
  useEffect(() => setRascunho(texto), [texto]);
  return (
    <textarea
      id={props.id}
      rows={3}
      value={rascunho}
      spellCheck={false}
      placeholder="uma linha por item"
      onChange={(e) => setRascunho(e.target.value)}
      onBlur={() => {
        if (rascunho !== texto) props.aoGravar(rascunho === '' ? [] : rascunho.split('\n'));
      }}
      onKeyDown={(e) => e.stopPropagation()}
    />
  );
}

export function Inspetor({ raiz, selecao, aoSelecionar, aplicar, editar, aoExcluir, aoAbrirCodigo }: Props) {
  const [aba, setAba] = useState<'propriedades' | 'eventos'>('propriedades');
  const desc = selecao ? descricaoDoObjeto(raiz, selecao) : null;
  const ehRaiz = selecao === raiz;

  const arvore = (obj: ObjetoLfm, nivel: number): ReactNode => (
    <div key={obj.nome || obj.classe}>
      <button
        className={`insp-no${selecao === obj ? ' ativo' : ''}`}
        style={{ paddingLeft: 10 + nivel * 12 }}
        onClick={() => obj.nome && aoSelecionar(obj.nome)}
      >
        {obj.nome || '(sem nome)'} <small>{obj.classe}</small>
      </button>
      {obj.filhos.map((f) => arvore(f, nivel + 1))}
    </div>
  );

  const gravarPropriedade = (prop: DescPropriedade, valor: ValorEditor): void => {
    if (!selecao) return;
    const nome = selecao.nome;
    editar((nova) => {
      const obj = encontrar(nova, nome)?.obj;
      if (!obj) return;
      gravarDoEditor(obj, prop, valor);
      // no formulario, tamanho e area cliente andam juntos
      if (obj === nova && (prop.nome === 'Width' || prop.nome === 'Height') && valorDe(obj, `Client${prop.nome}`) !== undefined) {
        definir(obj, `Client${prop.nome}`, { t: 'inteiro', v: Number(valor) || 0 });
      }
    });
  };

  const editorDe = (prop: DescPropriedade): ReactNode => {
    if (!selecao) return null;
    const id = `prop-${prop.nome}`;
    const valor = lerNoEditor(selecao, prop);
    switch (prop.tipo) {
      case 'logico':
        return <input id={id} type="checkbox" checked={valor === true} onChange={(e) => gravarPropriedade(prop, e.target.checked)} />;
      case 'enum':
        return (
          <select id={id} value={String(valor)} onChange={(e) => gravarPropriedade(prop, e.target.value)}>
            {/* valor gravado no arquivo que o catalogo nao lista continua selecionavel */}
            {[...new Set([...(prop.opcoes ?? []), String(valor)])].filter(Boolean).map((o) => (
              <option key={o}>{o}</option>
            ))}
          </select>
        );
      case 'linhas':
        return <CampoLinhas id={id} linhas={valor as string[]} aoGravar={(linhas) => gravarPropriedade(prop, linhas)} />;
      case 'inteiro':
        return <Campo id={id} tipo="number" valor={String(valor)} aoGravar={(v) => gravarPropriedade(prop, Number(v) || 0)} />;
      default:
        return <Campo id={id} valor={String(valor)} aoGravar={(v) => gravarPropriedade(prop, v)} />;
    }
  };

  const criarEvento = (evento: string, metodo?: string): void => {
    if (!selecao) return;
    const nome = selecao.nome;
    const destino = { linha: 1, coluna: 1 };
    const ok = aplicar((par) => {
      const r = ligarEvento(par, nome, evento, metodo);
      destino.linha = r.linha;
      destino.coluna = r.coluna;
      return r.par;
    });
    if (ok) aoAbrirCodigo(destino.linha, destino.coluna);
  };

  const novoFilho = (): void => {
    if (!selecao || !desc?.filho) return;
    const pai = selecao.nome;
    const classe = desc.filho;
    const criado = { nome: '' };
    const ok = aplicar((par) => {
      const r = adicionarComponente(par, pai, classe, { left: 0, top: 0 });
      criado.nome = r.nome;
      return r.par;
    });
    if (ok) aoSelecionar(criado.nome);
  };

  return (
    <aside className="insp" aria-label="Inspetor de objetos">
      <h2>Estrutura</h2>
      <div className="insp-arvore">{arvore(raiz, 0)}</div>

      {!selecao ? (
        <div className="vazio" style={{ paddingTop: 12 }}>
          Clique em um componente do formulário para ver as propriedades.
        </div>
      ) : (
        <>
          <div className="insp-cabecalho">
            <label htmlFor="prop-nome">Nome</label>
            <Campo
              id="prop-nome"
              valor={selecao.nome}
              somenteLeitura={ehRaiz}
              aoGravar={(novo) => {
                const antigo = selecao.nome;
                if (aplicar((par) => renomearComponente(par, antigo, novo.trim()))) aoSelecionar(novo.trim());
              }}
            />
            <small>{ehRaiz ? `${selecao.classe} — o nome do formulário é o da classe` : selecao.classe}</small>
          </div>

          <div className="insp-acoes">
            {desc?.filho && (
              <button className="botao" onClick={novoFilho}>
                {desc.filho === 'TTabSheet' ? 'Nova página' : 'Novo item'}
              </button>
            )}
            {!ehRaiz && (
              <button className="botao perigo" onClick={() => aoExcluir(selecao.nome)}>
                Excluir
              </button>
            )}
          </div>

          {!desc ? (
            <p className="insp-nota">
              {selecao.classe} não está no catálogo do designer. O componente continua no arquivo sem alterações; edite as propriedades
              dele na visão de texto.
            </p>
          ) : (
            <>
              <div className="insp-abas">
                <button className={`aba${aba === 'propriedades' ? ' ativa' : ''}`} onClick={() => setAba('propriedades')}>
                  Propriedades
                </button>
                <button className={`aba${aba === 'eventos' ? ' ativa' : ''}`} onClick={() => setAba('eventos')}>
                  Eventos
                </button>
              </div>
              {aba === 'propriedades' ? (
                <div className="insp-grade">
                  {desc.propriedades.map((prop) => (
                    <div className="insp-linha" key={prop.nome}>
                      <label htmlFor={`prop-${prop.nome}`}>{prop.nome}</label>
                      {editorDe(prop)}
                    </div>
                  ))}
                </div>
              ) : desc.eventos.length === 0 ? (
                <p className="insp-nota">Este componente não tem eventos; os itens dele têm.</p>
              ) : (
                <div className="insp-grade">
                  {desc.eventos.map((evento) => {
                    const metodo = identDe(selecao, evento.nome);
                    return (
                      <div className="insp-linha insp-evento" key={evento.nome}>
                        <label htmlFor={`evt-${evento.nome}`}>{evento.nome}</label>
                        <Campo
                          id={`evt-${evento.nome}`}
                          valor={metodo}
                          aoGravar={(v) => {
                            const nome = selecao.nome;
                            if (v.trim() === '') aplicar((par) => ({ ...par, lfm: desligarEvento(par.lfm, nome, evento.nome) }));
                            else criarEvento(evento.nome, v);
                          }}
                        />
                        <button
                          className="botao"
                          title={metodo ? `Ir para ${metodo} no código` : `Criar ${nomePadraoDoMetodo(raiz, selecao, evento.nome)}`}
                          onClick={() => criarEvento(evento.nome)}
                        >
                          {metodo ? 'Ir' : 'Criar'}
                        </button>
                      </div>
                    );
                  })}
                </div>
              )}
              <p className="insp-nota">Propriedades fora desta lista ficam preservadas no arquivo e podem ser editadas na visão de texto.</p>
            </>
          )}
        </>
      )}
    </aside>
  );
}
