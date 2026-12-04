import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import type {
  DescricaoModelo,
  EstadoToolchain,
  LinhaConsole,
  MensagemCompilador,
  ProjetoAberto,
  ResumoBuild,
} from '../../comum/api';

import { Chat } from './Chat';
import { Designer } from './Designer';
import { Editor, type Alvo } from './Editor';
import { aplicarMensagens, arquivosSujos, criarModelo, estaSujo, fecharModelo, fecharTodos, marcarSalvo, modeloDe, recarregar } from './editor';

const api = window.pascalina;
const LIMITE_LINHAS = 4000;

const ehFormulario = (nome: string): boolean => /\.lfm$/i.test(nome);
/** Unit que acompanha o formulario: uFrmX.lfm -> uFrmX.pas. */
const unitDe = (lfm: string): string => lfm.replace(/\.lfm$/i, '.pas');

type Aba = 'saida' | 'problemas';

const ROTULO_ORIGEM: Record<string, string> = {
  embarcada: 'embarcada na IDE',
  configurada: 'apontada por você',
  sistema: 'Lazarus do sistema',
};

const ROTULO_NIVEL: Record<MensagemCompilador['nivel'], string> = {
  fatal: 'Fatal',
  erro: 'Erro',
  aviso: 'Aviso',
  dica: 'Dica',
  nota: 'Nota',
};

export function App() {
  const [toolchain, setToolchain] = useState<EstadoToolchain | null>(null);
  const [modelos, setModelos] = useState<DescricaoModelo[]>([]);
  const [pastaProjetos, setPastaProjetos] = useState('');
  const [projeto, setProjeto] = useState<ProjetoAberto | null>(null);
  /** Arquivos abertos em abas; cada um tem um modelo do Monaco. */
  const [abas, setAbas] = useState<string[]>([]);
  const [ativo, setAtivo] = useState<string | null>(null);
  const [sujos, setSujos] = useState<string[]>([]);
  const [alvo, setAlvo] = useState<Alvo | null>(null);
  const [cursor, setCursor] = useState({ linha: 1, coluna: 1 });
  const seqAlvo = useRef(0);
  /** Formularios que a pessoa pediu para ver como texto; os demais abrem no designer. */
  const [comoTexto, setComoTexto] = useState<string[]>([]);
  /** Formulario cuja unit ja esta carregada (o designer precisa dos dois arquivos). */
  const [parPronto, setParPronto] = useState<string | null>(null);
  const [linhas, setLinhas] = useState<LinhaConsole[]>([]);
  const [build, setBuild] = useState<ResumoBuild | null>(null);
  const [compilando, setCompilando] = useState(false);
  const [rodando, setRodando] = useState(false);
  const [aba, setAba] = useState<Aba>('saida');
  /** O agente esta trabalhando no projeto: compilar e executar ficam com ele. */
  const [agente, setAgente] = useState(false);

  const avisar = useCallback((texto: string, erro = false) => {
    setLinhas((atual) => [...atual, { origem: 'ide', texto, erro }]);
  }, []);

  useEffect(() => {
    void api.verificarToolchain().then(setToolchain);
    void api.listarModelos().then(setModelos);
    void api.pastaDeProjetos().then(setPastaProjetos);
    const pararLinhas = api.aoReceberLinha((linha) =>
      setLinhas((atual) => (atual.length >= LIMITE_LINHAS ? [...atual.slice(-LIMITE_LINHAS + 1), linha] : [...atual, linha])),
    );
    const pararPrograma = api.aoEncerrarPrograma(() => setRodando(false));
    return () => {
      pararLinhas();
      pararPrograma();
    };
  }, []);

  const atualizarSujos = useCallback(() => {
    const agora = arquivosSujos();
    setSujos((antes) => (antes.join('\n') === agora.join('\n') ? antes : agora));
  }, []);

  /** Carrega o arquivo em um modelo do editor, sem abrir aba. */
  const carregar = useCallback(
    async (nome: string, silencioso = false): Promise<boolean> => {
      if (modeloDe(nome)) return true;
      const r = await api.lerArquivo(nome);
      if (!r.ok) {
        if (!silencioso) avisar(`Não foi possível abrir ${nome}: ${r.erro}`, true);
        return false;
      }
      // outra chamada pode ter criado o modelo enquanto o arquivo era lido
      if (!modeloDe(nome)) criarModelo(nome, r.valor).onDidChangeContent(atualizarSujos);
      return true;
    },
    [avisar, atualizarSujos],
  );

  const abrirArquivo = useCallback(
    async (nome: string, linha: number | null = null, coluna: number | null = null) => {
      if (!(await carregar(nome))) return;
      setAbas((atual) => (atual.includes(nome) ? atual : [...atual, nome]));
      setAtivo(nome);
      setAlvo(linha ? { linha, coluna: coluna ?? 1, seq: ++seqAlvo.current } : null);
    },
    [carregar],
  );

  const salvar = useCallback(
    async (nome: string): Promise<boolean> => {
      const modelo = modeloDe(nome);
      if (!modelo || !estaSujo(nome)) return true;
      const versao = modelo.getAlternativeVersionId();
      const r = await api.gravarArquivo(nome, modelo.getValue());
      if (!r.ok) {
        avisar(`Não foi possível salvar ${nome}: ${r.erro}`, true);
        return false;
      }
      marcarSalvo(nome, versao);
      atualizarSujos();
      return true;
    },
    [avisar, atualizarSujos],
  );

  const salvarTudo = useCallback(async (): Promise<boolean> => {
    for (const nome of arquivosSujos()) {
      if (!(await salvar(nome))) return false;
    }
    return true;
  }, [salvar]);

  /** O agente criou ou alterou um arquivo: atualiza a lista e o que estiver aberto no editor. */
  const aoAgenteMudarArquivo = useCallback(
    async (nome: string) => {
      const p = await api.atualizarProjeto();
      if (p) setProjeto(p);
      if (!modeloDe(nome)) return;
      const r = await api.lerArquivo(nome);
      if (r.ok) recarregar(nome, r.valor);
      atualizarSujos();
    },
    [atualizarSujos],
  );

  const aoAgenteCompilar = useCallback((b: { ok: boolean; erros: number; duracaoMs: number }) => {
    aplicarMensagens([]);
    setBuild({ ok: b.ok, cancelado: false, duracaoMs: b.duracaoMs, totalErros: b.erros, mensagens: [], executavel: null });
  }, []);

  const aoAgenteTerminar = useCallback(async () => {
    const p = await api.atualizarProjeto();
    if (p) setProjeto(p);
  }, []);

  // o designer edita o .lfm e a unit juntos: carrega a unit quando um formulario fica ativo
  useEffect(() => {
    if (!ativo || !ehFormulario(ativo)) return;
    let cancelado = false;
    void carregar(unitDe(ativo), true).then((ok) => {
      if (cancelado) return;
      setParPronto(ok ? ativo : null);
      if (!ok) setComoTexto((atual) => (atual.includes(ativo) ? atual : [...atual, ativo]));
    });
    return () => {
      cancelado = true;
    };
  }, [ativo, carregar]);

  const noDesigner = ativo !== null && ehFormulario(ativo) && !comoTexto.includes(ativo) && parPronto === ativo;
  /** Arquivos que o botao Salvar grava: no designer, o formulario e a unit. */
  const alvosDeSalvar = ativo ? (noDesigner ? [ativo, unitDe(ativo)] : [ativo]) : [];

  const salvarAtivo = async () => {
    for (const nome of alvosDeSalvar) await salvar(nome);
  };

  const fecharAba = (nome: string) => {
    const restantesAbertos = abas.filter((a) => a !== nome);
    // unit de um formulario aberto: sai a aba, mas o modelo fica porque o designer depende dele
    const emUsoPeloDesigner = restantesAbertos.some((a) => ehFormulario(a) && unitDe(a) === nome);
    // fechar o formulario leva junto a unit carregada so para o designer
    const junto = ehFormulario(nome) && !restantesAbertos.includes(unitDe(nome)) && modeloDe(unitDe(nome)) ? [unitDe(nome)] : [];
    if (!emUsoPeloDesigner) {
      const alterados = [nome, ...junto].filter(estaSujo);
      if (alterados.length > 0 && !window.confirm(`${alterados.join(' e ')}: há alterações não salvas. Fechar mesmo assim?`)) return;
      for (const n of [nome, ...junto]) fecharModelo(n);
    }
    const restantes = abas.filter((a) => a !== nome);
    setAbas(restantes);
    if (ativo === nome) setAtivo(restantes[Math.min(abas.indexOf(nome), restantes.length - 1)] ?? null);
    atualizarSujos();
  };

  const limparEditor = useCallback(() => {
    fecharTodos();
    setAbas([]);
    setAtivo(null);
    setSujos([]);
    setAlvo(null);
    setComoTexto([]);
    setParPronto(null);
    setBuild(null);
    setRodando(false);
  }, []);

  const receberProjeto = useCallback(
    (p: ProjetoAberto) => {
      limparEditor();
      setProjeto(p);
      const principal = p.arquivos.find((a) => a.endsWith('.pas')) ?? p.arquivos[0];
      if (principal) void abrirArquivo(principal);
    },
    [abrirArquivo, limparEditor],
  );

  const abrirProjeto = async () => {
    const r = await api.abrirProjeto();
    if (!r) return;
    if (r.ok) receberProjeto(r.valor);
    else avisar(r.erro, true);
  };

  const fecharProjeto = async () => {
    if (sujos.length > 0 && !window.confirm('Há alterações não salvas. Fechar o projeto mesmo assim?')) return;
    limparEditor();
    setProjeto(null);
    await api.fecharProjeto();
  };

  const compilar = async (reconstruir: boolean) => {
    // o compilador le do disco: salva tudo antes
    if (!(await salvarTudo())) return;
    setCompilando(true);
    setAba('saida');
    const r = await api.compilar(reconstruir);
    setCompilando(false);
    if (!r.ok) {
      avisar(r.erro, true);
      return;
    }
    setBuild(r.valor);
    aplicarMensagens(r.valor.mensagens);
    const erros = r.valor.mensagens.filter((m) => m.nivel === 'erro' || m.nivel === 'fatal');
    if (erros.length > 0) setAba('problemas');
    const comPosicao = erros.find((m) => m.arquivo && m.linha);
    if (comPosicao?.arquivo) void abrirArquivo(comPosicao.arquivo, comPosicao.linha, comPosicao.coluna);
  };

  const irParaDeclaracao = async (identificador: string, linhaAtual: number) => {
    const locais = await api.procurarDeclaracao(identificador);
    // se o cursor ja esta numa declaracao, vai para a proxima (ex.: do corpo do metodo para o cabecalho)
    const destino = locais.find((l) => !(l.arquivo === ativo && l.linha === linhaAtual));
    if (destino) void abrirArquivo(destino.arquivo, destino.linha, destino.coluna);
    else avisar(`Declaração de "${identificador}" não encontrada nos arquivos salvos do projeto.`);
  };

  const executar = async () => {
    const r = await api.executar();
    if (r.ok) setRodando(true);
    else avisar(r.erro, true);
  };

  const problemas = build?.mensagens ?? [];
  const totalErros = build?.totalErros ?? 0;
  const semToolchain = toolchain !== null && !toolchain.encontrada;

  return (
    <div className="ide">
      <header className="barra">
        <div className="marca">
          PASCAL<span>INA</span> Studio
        </div>
        <div className="nome-projeto">{projeto ? projeto.nome : 'nenhum projeto aberto'}</div>
        {projeto && (
          <>
            <button className="botao" onClick={() => void fecharProjeto()} disabled={compilando || rodando || agente}>
              Fechar projeto
            </button>
            <button className="botao" onClick={() => void api.mostrarPasta()}>
              Abrir pasta
            </button>
            <button className="botao" onClick={() => void salvarAtivo()} disabled={!alvosDeSalvar.some((n) => sujos.includes(n))}>
              Salvar
            </button>
            {compilando ? (
              <button className="botao perigo" onClick={() => void api.cancelarBuild()}>
                Cancelar build
              </button>
            ) : (
              <>
                <button className="botao" onClick={() => void compilar(true)} disabled={semToolchain || rodando || agente}>
                  Reconstruir
                </button>
                <button className="botao primario" onClick={() => void compilar(false)} disabled={semToolchain || rodando || agente}>
                  Compilar
                </button>
              </>
            )}
            {rodando ? (
              <button className="botao perigo" onClick={() => void api.pararPrograma()}>
                Parar
              </button>
            ) : (
              <button className="botao" onClick={() => void executar()} disabled={compilando || agente || !build?.ok}>
                Executar
              </button>
            )}
          </>
        )}
      </header>

      <div className="corpo">
        <nav className="lateral" aria-label="Arquivos do projeto">
          <h2>Projeto</h2>
          {projeto ? (
            projeto.arquivos.map((nome) => (
              <button
                key={nome}
                className={`arquivo${ativo === nome ? ' ativo' : ''}`}
                onClick={() => void abrirArquivo(nome)}
                title={nome}
              >
                {nome}
                {sujos.includes(nome) && <span className="sujo" aria-label="não salvo" />}
              </button>
            ))
          ) : (
            <div className="vazio">Crie ou abra um projeto.</div>
          )}
        </nav>

        <div className="centro">
          {projeto ? (
            <div
              className="area-editor"
              onKeyDown={(e) => {
                // Ctrl+S tambem vale no designer (no editor de texto o proprio Monaco trata)
                if (noDesigner && (e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
                  e.preventDefault();
                  void salvarAtivo();
                }
              }}
            >
              <div className="abas" role="tablist">
                {abas.map((nome) => (
                  <div key={nome} className={`aba-arquivo${ativo === nome ? ' ativa' : ''}`}>
                    <button role="tab" aria-selected={ativo === nome} className="nome" onClick={() => void abrirArquivo(nome)}>
                      {nome}
                      {sujos.includes(nome) && <span className="sujo" aria-label="não salvo" />}
                    </button>
                    <button className="fechar" aria-label={`Fechar ${nome}`} onClick={() => fecharAba(nome)}>
                      ×
                    </button>
                  </div>
                ))}
                {ativo && ehFormulario(ativo) && parPronto === ativo && (
                  <div className="modo-lfm" role="group" aria-label="Como ver o formulário">
                    <button className={`aba${noDesigner ? ' ativa' : ''}`} onClick={() => setComoTexto((atual) => atual.filter((a) => a !== ativo))}>
                      Formulário
                    </button>
                    <button className={`aba${noDesigner ? '' : ' ativa'}`} onClick={() => setComoTexto((atual) => [...atual.filter((a) => a !== ativo), ativo])}>
                      Texto
                    </button>
                  </div>
                )}
              </div>
              {ativo && noDesigner ? (
                <Designer
                  arquivoLfm={ativo}
                  arquivoPas={unitDe(ativo)}
                  aoAbrirCodigo={(arquivo, linha, coluna) => void abrirArquivo(arquivo, linha, coluna)}
                  aoVerTexto={() => setComoTexto((atual) => [...atual.filter((a) => a !== ativo), ativo])}
                />
              ) : ativo ? (
                <Editor
                  arquivo={ativo}
                  alvo={alvo}
                  aoSalvar={() => void salvar(ativo)}
                  aoIrParaDeclaracao={(id, linha) => void irParaDeclaracao(id, linha)}
                  aoMoverCursor={(linha, coluna) => setCursor({ linha, coluna })}
                />
              ) : (
                <div className="vazio" style={{ padding: 24 }}>
                  Escolha um arquivo ao lado.
                </div>
              )}
            </div>
          ) : (
            <Inicio
              toolchain={toolchain}
              modelos={modelos}
              pastaProjetos={pastaProjetos}
              aoCriar={receberProjeto}
              aoAbrir={() => void abrirProjeto()}
              aoEscolherToolchain={async () => {
                const novo = await api.escolherToolchain();
                if (novo) setToolchain(novo);
              }}
            />
          )}

          <section className="console" aria-label="Console de build">
            <header>
              <button className={`aba${aba === 'saida' ? ' ativa' : ''}`} onClick={() => setAba('saida')}>
                Saída
              </button>
              <button className={`aba${aba === 'problemas' ? ' ativa' : ''}`} onClick={() => setAba('problemas')}>
                Problemas
                {totalErros > 0 && <span className="conta">{totalErros}</span>}
              </button>
              <button className="botao" onClick={() => setLinhas([])} disabled={linhas.length === 0}>
                Limpar
              </button>
            </header>
            {aba === 'saida' ? (
              <Saida linhas={linhas} />
            ) : (
              <div className="problemas">
                {problemas.length === 0 ? (
                  <div className="vazio" style={{ paddingTop: 10 }}>
                    {build ? 'Nenhuma mensagem do compilador.' : 'Compile o projeto para ver as mensagens do compilador.'}
                  </div>
                ) : (
                  problemas.map((m, i) => (
                    <button
                      key={i}
                      className="problema"
                      disabled={!m.arquivo || !m.linha}
                      onClick={() => m.arquivo && void abrirArquivo(m.arquivo, m.linha, m.coluna)}
                    >
                      <span className={`nivel ${m.nivel}`}>{ROTULO_NIVEL[m.nivel]}</span>
                      <span className="onde">{m.arquivo ? `${m.arquivo}${m.linha ? `:${m.linha}:${m.coluna}` : ''}` : '—'}</span>
                      <span>{m.mensagem}</span>
                    </button>
                  ))
                )}
              </div>
            )}
          </section>
        </div>

        <Chat
          projeto={projeto?.dir ?? null}
          ocupado={compilando || rodando}
          aoPreparar={salvarTudo}
          aoTrabalhar={setAgente}
          aoMudarArquivo={(nome) => void aoAgenteMudarArquivo(nome)}
          aoCompilar={aoAgenteCompilar}
          aoTerminar={() => void aoAgenteTerminar()}
        />
      </div>

      <footer className="rodape">
        {toolchain === null ? (
          <span>Verificando toolchain…</span>
        ) : toolchain.encontrada ? (
          <span className="ok">
            FPC {toolchain.versaoFpc ?? '?'} · Lazarus {toolchain.versaoLazarus ?? '?'} ({ROTULO_ORIGEM[toolchain.origem ?? 'sistema']})
          </span>
        ) : (
          <span className="falta">Toolchain não encontrada</span>
        )}
        {compilando && <span>Compilando…</span>}
        {rodando && <span>Programa em execução</span>}
        {agente && <span>Agente trabalhando…</span>}
        {build && !compilando && (
          <span className={build.ok ? 'ok' : 'falta'}>
            {build.ok ? `Último build: ok em ${(build.duracaoMs / 1000).toFixed(1)} s` : `Último build: ${totalErros} erro(s)`}
          </span>
        )}
        <span className="direita">
          {ativo && !noDesigner && `Ln ${cursor.linha}, Col ${cursor.coluna} · `}Fase 3 · Agente
        </span>
      </footer>
    </div>
  );
}

function Saida({ linhas }: { linhas: LinhaConsole[] }) {
  const caixa = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = caixa.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [linhas]);
  return (
    <div className="saida" ref={caixa} role="log">
      {linhas.length === 0 && <div style={{ color: 'var(--texto-2)' }}>A saída do compilador e do programa aparece aqui.</div>}
      {linhas.map((l, i) => (
        <div key={i} className={`${l.origem}${l.erro ? ' erro' : ''}`}>
          {l.origem === 'ide' ? `› ${l.texto}` : l.texto}
        </div>
      ))}
    </div>
  );
}

function Inicio(props: {
  toolchain: EstadoToolchain | null;
  modelos: DescricaoModelo[];
  pastaProjetos: string;
  aoCriar: (p: ProjetoAberto) => void;
  aoAbrir: () => void;
  aoEscolherToolchain: () => Promise<void>;
}) {
  const { toolchain, modelos, pastaProjetos } = props;
  const [modelo, setModelo] = useState('');
  const [nome, setNome] = useState('');
  const [erro, setErro] = useState<string | null>(null);
  const [criando, setCriando] = useState(false);
  const modeloAtual = modelos.find((m) => m.id === modelo) ?? modelos[0];

  const criar = async (e: FormEvent) => {
    e.preventDefault();
    if (!modeloAtual) return;
    setCriando(true);
    setErro(null);
    const r = await api.novoProjeto(modeloAtual.id, nome.trim());
    setCriando(false);
    if (r.ok) props.aoCriar(r.valor);
    else setErro(r.erro);
  };

  return (
    <div className="inicio">
      <h1>Comece um sistema em Object Pascal</h1>
      <p>
        Crie um projeto a partir de um modelo, compile com o Free Pascal e rode o executável nativo sem sair da IDE. O projeto é
        um projeto Lazarus comum: abre também no Lazarus.
      </p>
      <div className="cartoes">
        <form className="cartao" onSubmit={(e) => void criar(e)}>
          <h3>Novo projeto</h3>
          <div className="campo">
            <label htmlFor="modelo">Modelo</label>
            <select id="modelo" value={modeloAtual?.id ?? ''} onChange={(e) => setModelo(e.target.value)}>
              {modelos.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.titulo}
                </option>
              ))}
            </select>
          </div>
          {modeloAtual && <p>{modeloAtual.descricao}</p>}
          <div className="campo">
            <label htmlFor="nome">Nome do projeto</label>
            <input
              id="nome"
              value={nome}
              onChange={(e) => setNome(e.target.value)}
              placeholder="CadastroClientes"
              spellCheck={false}
              autoFocus
            />
          </div>
          {erro ? (
            <div className="erro-form" role="alert">
              {erro}
            </div>
          ) : (
            <div className="dica">Será criado em {pastaProjetos}</div>
          )}
          <div className="acoes">
            <button className="botao primario" type="submit" disabled={criando || nome.trim() === '' || !modeloAtual}>
              Criar projeto
            </button>
            <button className="botao" type="button" onClick={props.aoAbrir}>
              Abrir projeto existente…
            </button>
          </div>
        </form>

        <div className="cartao">
          <h3>Compilador</h3>
          {toolchain === null ? (
            <p>Verificando…</p>
          ) : toolchain.encontrada ? (
            <>
              <div className="selo ok">Pronto para compilar</div>
              <dl className="fatos">
                <dt>Free Pascal</dt>
                <dd>{toolchain.versaoFpc ?? 'versão não identificada'}</dd>
                <dt>Lazarus</dt>
                <dd>{toolchain.versaoLazarus ?? 'versão não identificada'}</dd>
                <dt>Origem</dt>
                <dd>{ROTULO_ORIGEM[toolchain.origem ?? 'sistema']}</dd>
                <dt>lazbuild</dt>
                <dd>{toolchain.lazbuild}</dd>
              </dl>
            </>
          ) : (
            <>
              <div className="selo falta">Lazarus não encontrado</div>
              <p>
                A IDE procura o lazbuild na toolchain embarcada e no sistema. Instale o Lazarus ou aponte a pasta onde ele está.
              </p>
            </>
          )}
          {toolchain !== null && (
            <div className="acoes">
              <button className="botao" onClick={() => void props.aoEscolherToolchain()}>
                Apontar pasta do Lazarus…
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
