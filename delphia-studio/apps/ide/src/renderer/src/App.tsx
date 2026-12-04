import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import type {
  DescricaoModelo,
  EstadoToolchain,
  LinhaConsole,
  MensagemCompilador,
  ProjetoAberto,
  ResumoBuild,
} from '../../comum/api';

const api = window.delphia;
const LIMITE_LINHAS = 4000;

type Aba = 'saida' | 'problemas';

interface ArquivoAberto {
  nome: string;
  conteudo: string;
  /** Linha a destacar (erro do compilador). */
  linha: number | null;
}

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
  const [arquivo, setArquivo] = useState<ArquivoAberto | null>(null);
  const [linhas, setLinhas] = useState<LinhaConsole[]>([]);
  const [build, setBuild] = useState<ResumoBuild | null>(null);
  const [compilando, setCompilando] = useState(false);
  const [rodando, setRodando] = useState(false);
  const [aba, setAba] = useState<Aba>('saida');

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

  const abrirArquivo = useCallback(
    async (nome: string, linha: number | null = null) => {
      const r = await api.lerArquivo(nome);
      if (r.ok) setArquivo({ nome, conteudo: r.valor, linha });
      else avisar(`Não foi possível abrir ${nome}: ${r.erro}`, true);
    },
    [avisar],
  );

  const receberProjeto = useCallback(
    (p: ProjetoAberto) => {
      setProjeto(p);
      setBuild(null);
      setRodando(false);
      setArquivo(null);
      const principal = p.arquivos.find((a) => a.endsWith('.pas')) ?? p.arquivos[0];
      if (principal) void abrirArquivo(principal);
    },
    [abrirArquivo],
  );

  const abrirProjeto = async () => {
    const r = await api.abrirProjeto();
    if (!r) return;
    if (r.ok) receberProjeto(r.valor);
    else avisar(r.erro, true);
  };

  const compilar = async (reconstruir: boolean) => {
    setCompilando(true);
    setAba('saida');
    const r = await api.compilar(reconstruir);
    setCompilando(false);
    if (!r.ok) {
      avisar(r.erro, true);
      return;
    }
    setBuild(r.valor);
    const primeiroErro = r.valor.mensagens.find((m) => m.nivel === 'erro' || m.nivel === 'fatal');
    if (primeiroErro) {
      setAba('problemas');
      if (primeiroErro.arquivo && primeiroErro.linha) void abrirArquivo(primeiroErro.arquivo, primeiroErro.linha);
    } else if (arquivo) {
      // build limpo: tira o destaque de erro antigo
      setArquivo({ ...arquivo, linha: null });
    }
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
          DELPH<span>IA</span> Studio
        </div>
        <div className="nome-projeto">{projeto ? projeto.nome : 'nenhum projeto aberto'}</div>
        {projeto && (
          <>
            <button className="botao" onClick={() => setProjeto(null)} disabled={compilando || rodando}>
              Fechar projeto
            </button>
            <button className="botao" onClick={() => void api.mostrarPasta()}>
              Abrir pasta
            </button>
            {compilando ? (
              <button className="botao perigo" onClick={() => void api.cancelarBuild()}>
                Cancelar build
              </button>
            ) : (
              <>
                <button className="botao" onClick={() => void compilar(true)} disabled={semToolchain || rodando}>
                  Reconstruir
                </button>
                <button className="botao primario" onClick={() => void compilar(false)} disabled={semToolchain || rodando}>
                  Compilar
                </button>
              </>
            )}
            {rodando ? (
              <button className="botao perigo" onClick={() => void api.pararPrograma()}>
                Parar
              </button>
            ) : (
              <button className="botao" onClick={() => void executar()} disabled={compilando || !build?.ok}>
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
                className={`arquivo${arquivo?.nome === nome ? ' ativo' : ''}`}
                onClick={() => void abrirArquivo(nome)}
                title={nome}
              >
                {nome}
              </button>
            ))
          ) : (
            <div className="vazio">Crie ou abra um projeto.</div>
          )}
        </nav>

        <div className="centro">
          {projeto ? (
            <Codigo arquivo={arquivo} />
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
                      onClick={() => m.arquivo && void abrirArquivo(m.arquivo, m.linha)}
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
        {build && !compilando && (
          <span className={build.ok ? 'ok' : 'falta'}>
            {build.ok ? `Último build: ok em ${(build.duracaoMs / 1000).toFixed(1)} s` : `Último build: ${totalErros} erro(s)`}
          </span>
        )}
        <span className="direita">Fase 0 · Fundação</span>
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

function Codigo({ arquivo }: { arquivo: ArquivoAberto | null }) {
  const destaque = useRef<HTMLDivElement>(null);
  useEffect(() => {
    destaque.current?.scrollIntoView({ block: 'center' });
  }, [arquivo]);
  if (!arquivo) return <div className="codigo vazio" style={{ padding: 24 }}>Escolha um arquivo ao lado.</div>;
  const linhas = arquivo.conteudo.replace(/\r\n/g, '\n').split('\n');
  return (
    <div className="codigo">
      <div className="codigo-titulo">
        {arquivo.nome}
        <small>somente leitura — o editor chega na Fase 1</small>
      </div>
      <div className="linhas">
        {linhas.map((texto, i) => {
          const comErro = arquivo.linha === i + 1;
          return (
            <div key={i} className={`linha${comErro ? ' com-erro' : ''}`} ref={comErro ? destaque : undefined}>
              <span className="num">{i + 1}</span>
              <span className="txt">{texto || ' '}</span>
            </div>
          );
        })}
      </div>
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
