// Chat lateral do agente: a pessoa descreve o sistema, acompanha o trabalho e aprova o plano.

import { useCallback, useEffect, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode } from 'react';
import type { ConfigDoAgente, EventoDoChat, ModoAgente, NomeProvedor, Plano, Situacao } from '../../comum/api';

const api = window.pascalina;

type Item =
  | { tipo: 'pessoa'; texto: string }
  | { tipo: 'agente'; texto: string }
  | { tipo: 'modo'; modo: string }
  | { tipo: 'atividade'; id: string; resumo: string; estado: 'rodando' | 'ok' | 'falha'; detalhe: string }
  | { tipo: 'build'; ok: boolean; erros: number; tentativa: number; maximo: number }
  | { tipo: 'plano'; plano: Plano }
  | { tipo: 'pergunta'; id: number; pergunta: string; opcoes: string[]; resposta: string | null }
  | { tipo: 'entrega'; executavel: string; leiame: string }
  | { tipo: 'aviso'; texto: string; erro: boolean };

const MODOS: Array<{ id: ModoAgente; rotulo: string; dica: string }> = [
  { id: 'arquiteto', rotulo: 'Arquiteto', dica: 'Descreva o sistema; o agente devolve um plano para você aprovar.' },
  { id: 'construtor', rotulo: 'Construtor', dica: 'Escreve units e formulários, compila e corrige até rodar.' },
  { id: 'revisor', rotulo: 'Revisor', dica: 'Lê o projeto e aponta problemas, sem alterar nada.' },
  { id: 'professor', rotulo: 'Professor', dica: 'Explica o código do projeto, sem alterar nada.' },
];

const ROTULO_MODO: Record<string, string> = {
  arquiteto: 'Arquiteto',
  construtor: 'Construtor',
  corretor: 'Corretor',
  revisor: 'Revisor',
  professor: 'Professor',
};

const FIM: Record<Situacao, { texto: string; erro: boolean } | null> = {
  concluido: null,
  cancelado: { texto: 'Pedido cancelado.', erro: false },
  'limite-de-tentativas': { texto: 'As tentativas de build acabaram sem o projeto compilar. Veja os erros na aba Problemas.', erro: true },
  'parado-pela-pessoa': { texto: 'Parado a seu pedido.', erro: false },
  recusa: { texto: 'O modelo recusou este pedido.', erro: true },
  'limite-de-voltas': { texto: 'O agente atingiu o limite de passos deste pedido. Envie "continue" para seguir.', erro: true },
  erro: { texto: 'O agente parou por um erro.', erro: true },
};

const PEDIDO_DE_CONSTRUCAO = 'Construa o sistema conforme o plano aprovado.';

export interface PropsDoChat {
  projeto: string | null;
  /** A pessoa esta compilando ou rodando o programa pelos botoes da IDE. */
  ocupado: boolean;
  /** Salva o que esta aberto antes de o agente ler o disco; false cancela o envio. */
  aoPreparar(): Promise<boolean>;
  aoTrabalhar(trabalhando: boolean): void;
  aoMudarArquivo(arquivo: string): void;
  aoCompilar(build: { ok: boolean; erros: number; duracaoMs: number }): void;
  aoTerminar(): void;
}

export function Chat(props: PropsDoChat) {
  const { projeto, ocupado } = props;
  const [config, setConfig] = useState<ConfigDoAgente | null>(null);
  const [ajustes, setAjustes] = useState(false);
  const [modo, setModo] = useState<ModoAgente>('arquiteto');
  const [itens, setItens] = useState<Item[]>([]);
  const [texto, setTexto] = useState('');
  const [trabalhando, setTrabalhando] = useState(false);
  const [planoAprovado, setPlanoAprovado] = useState(false);
  const fim = useRef<HTMLDivElement>(null);
  const eventos = useRef(props);
  eventos.current = props;

  useEffect(() => {
    void api.agenteConfig().then(setConfig);
  }, []);

  // projeto novo, conversa nova
  useEffect(() => {
    setItens([]);
    setTrabalhando(false);
    setPlanoAprovado(false);
    if (!projeto) return;
    void api.agentePlano().then((e) => {
      setPlanoAprovado(e.aprovado);
      if (e.plano) {
        setItens([{ tipo: 'plano', plano: e.plano }]);
        if (e.aprovado) setModo('construtor');
      }
    });
  }, [projeto]);

  useEffect(
    () =>
      api.aoEventoDoAgente((e: EventoDoChat) => {
        if (e.tipo === 'arquivo') eventos.current.aoMudarArquivo(e.arquivo);
        if (e.tipo === 'build') eventos.current.aoCompilar(e);
        if (e.tipo === 'plano') setPlanoAprovado(false);
        setItens((atual) => aplicar(atual, e));
      }),
    [],
  );

  useEffect(() => {
    fim.current?.scrollIntoView({ block: 'end' });
  }, [itens]);

  const enviar = useCallback(async (modoDoPedido: ModoAgente, pedido: string) => {
    if (!(await eventos.current.aoPreparar())) return;
    setItens((atual) => [...atual, { tipo: 'pessoa', texto: pedido }]);
    setTrabalhando(true);
    eventos.current.aoTrabalhar(true);
    const r = await api.agenteEnviar(modoDoPedido, pedido);
    setTrabalhando(false);
    eventos.current.aoTrabalhar(false);
    eventos.current.aoTerminar();
    setItens((atual) => {
      // atividade que ficou sem resultado (cancelamento) nao pode continuar girando
      const fechados = atual.map((i): Item => (i.tipo === 'atividade' && i.estado === 'rodando' ? { ...i, estado: 'falha', detalhe: 'interrompido' } : i));
      if (!r.ok) return [...fechados, { tipo: 'aviso', texto: r.erro, erro: true }];
      const aviso = FIM[r.valor.situacao];
      if (!aviso) return fechados;
      return [...fechados, { tipo: 'aviso', texto: r.valor.erro ?? aviso.texto, erro: aviso.erro }];
    });
  }, []);

  const aoEnviar = (e?: FormEvent) => {
    e?.preventDefault();
    const pedido = texto.trim();
    if (pedido === '' || trabalhando || ocupado || !projeto) return;
    setTexto('');
    void enviar(modo, pedido);
  };

  const aoTeclar = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      aoEnviar();
    }
  };

  const aprovar = async () => {
    const r = await api.agenteAprovarPlano();
    if (!r.ok) {
      setItens((atual) => [...atual, { tipo: 'aviso', texto: r.erro, erro: true }]);
      return;
    }
    setPlanoAprovado(true);
    setModo('construtor');
    void enviar('construtor', PEDIDO_DE_CONSTRUCAO);
  };

  const responder = (id: number, resposta: string) => {
    if (resposta.trim() === '') return;
    void api.agenteResponder(id, resposta);
    setItens((atual) => atual.map((i) => (i.tipo === 'pergunta' && i.id === id ? { ...i, resposta } : i)));
  };

  const novaConversa = async () => {
    await api.agenteNovaConversa();
    setItens((atual) => atual.filter((i) => i.tipo === 'plano').slice(-1));
  };

  const semChave = config !== null && config.provedor === 'claude' && config.chave === 'nenhuma';
  const ultimoPlano = itens.reduce((ultimo, item, i) => (item.tipo === 'plano' ? i : ultimo), -1);
  const modoAtual = MODOS.find((m) => m.id === modo)!;

  return (
    <aside className="chat" aria-label="Agente">
      <header className="chat-topo">
        <h2>Agente</h2>
        <span className="chat-modelo" title="Provedor e modelo em uso">
          {config ? (config.provedor === 'claude' ? config.modeloClaude : `${config.modeloOllama} (local)`) : ''}
        </span>
        <button className="botao" onClick={() => void novaConversa()} disabled={trabalhando || itens.length === 0}>
          Nova conversa
        </button>
        <button className="botao" aria-expanded={ajustes} onClick={() => setAjustes((a) => !a)}>
          Ajustes
        </button>
      </header>

      {ajustes && config && <Ajustes config={config} aoMudar={setConfig} bloqueado={trabalhando} />}

      <div className="chat-modos" role="tablist" aria-label="Modo do agente">
        {MODOS.map((m) => (
          <button key={m.id} role="tab" aria-selected={modo === m.id} className={`aba${modo === m.id ? ' ativa' : ''}`} title={m.dica} disabled={trabalhando} onClick={() => setModo(m.id)}>
            {m.rotulo}
          </button>
        ))}
      </div>

      <div className="chat-conversa" role="log" aria-live="polite">
        {itens.length === 0 && (
          <div className="vazio">
            {projeto
              ? 'Descreva em português o sistema que você quer. Exemplo: “Um cadastro de clientes com nome, e-mail e telefone, guardado em SQLite, com busca por nome.”'
              : 'Crie ou abra um projeto para conversar com o agente.'}
          </div>
        )}
        {itens.map((item, i) => (
          <Linha
            key={i}
            item={item}
            planoAtual={i === ultimoPlano}
            planoAprovado={planoAprovado}
            bloqueado={trabalhando || ocupado}
            aoAprovar={() => void aprovar()}
            aoResponder={responder}
          />
        ))}
        {trabalhando && <div className="chat-trabalhando">Trabalhando…</div>}
        <div ref={fim} />
      </div>

      {semChave && !ajustes && (
        <div className="chat-alerta" role="status">
          Falta a chave da API da Anthropic.{' '}
          <button className="link" onClick={() => setAjustes(true)}>
            Informar a chave
          </button>{' '}
          ou escolher o Ollama local.
        </div>
      )}

      <form className="chat-entrada" onSubmit={aoEnviar}>
        <textarea
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
          onKeyDown={aoTeclar}
          placeholder={projeto ? modoAtual.dica : 'Abra um projeto primeiro.'}
          aria-label={`Mensagem para o agente no modo ${modoAtual.rotulo}`}
          rows={3}
          disabled={!projeto}
        />
        <div className="chat-acoes">
          <span className="dica">Enter envia · Shift+Enter quebra a linha</span>
          {trabalhando ? (
            <button className="botao perigo" type="button" onClick={() => void api.agenteCancelar()}>
              Cancelar
            </button>
          ) : (
            <button className="botao primario" type="submit" disabled={!projeto || ocupado || texto.trim() === ''}>
              Enviar
            </button>
          )}
        </div>
      </form>
    </aside>
  );
}

/** Junta o evento a conversa: texto em fluxo cresce no ultimo balao, resultado fecha a atividade. */
function aplicar(itens: Item[], e: EventoDoChat): Item[] {
  switch (e.tipo) {
    case 'texto': {
      const ultimo = itens[itens.length - 1];
      if (ultimo?.tipo === 'agente') return [...itens.slice(0, -1), { tipo: 'agente', texto: ultimo.texto + e.trecho }];
      return [...itens, { tipo: 'agente', texto: e.trecho }];
    }
    case 'modo':
      return [...itens, { tipo: 'modo', modo: e.modo }];
    case 'ferramenta':
      return [...itens, { tipo: 'atividade', id: e.id, resumo: e.resumo, estado: 'rodando', detalhe: '' }];
    case 'resultado':
      return itens.map((i) => (i.tipo === 'atividade' && i.id === e.id ? { ...i, estado: e.ok ? 'ok' : 'falha', detalhe: e.ok ? '' : e.resumo } : i));
    case 'build':
      return [...itens, { tipo: 'build', ok: e.ok, erros: e.erros, tentativa: e.tentativa, maximo: e.maximo }];
    case 'plano':
      return [...itens, { tipo: 'plano', plano: e.plano }];
    case 'pergunta':
      return [...itens, { tipo: 'pergunta', id: e.id, pergunta: e.pergunta, opcoes: e.opcoes, resposta: null }];
    case 'entrega':
      return [...itens, { tipo: 'entrega', executavel: e.executavel, leiame: e.leiame }];
    case 'aviso':
      return [...itens, { tipo: 'aviso', texto: e.texto, erro: false }];
    case 'arquivo':
      return itens;
  }
}

function Linha(props: {
  item: Item;
  planoAtual: boolean;
  planoAprovado: boolean;
  bloqueado: boolean;
  aoAprovar(): void;
  aoResponder(id: number, resposta: string): void;
}) {
  const { item } = props;
  switch (item.tipo) {
    case 'pessoa':
      return <div className="balao pessoa">{item.texto}</div>;
    case 'agente': {
      const partes = formatar(item.texto);
      return partes.length > 0 ? <div className="balao agente">{partes}</div> : null;
    }
    case 'modo':
      return <div className="chat-marco">Modo {ROTULO_MODO[item.modo] ?? item.modo}</div>;
    case 'atividade':
      return (
        <div className={`atividade ${item.estado}`}>
          <span className="sinal" aria-hidden="true">
            {item.estado === 'rodando' ? '…' : item.estado === 'ok' ? '✓' : '×'}
          </span>
          <span>
            {item.resumo}
            {item.detalhe && <span className="detalhe"> — {item.detalhe}</span>}
          </span>
        </div>
      );
    case 'build':
      return (
        <div className={`chat-build ${item.ok ? 'ok' : 'falha'}`}>
          {item.ok ? 'Build sem erros' : `Build com ${item.erros} erro(s) — tentativa ${item.tentativa} de ${item.maximo}`}
        </div>
      );
    case 'plano':
      return <CartaoDoPlano plano={item.plano} atual={props.planoAtual} aprovado={props.planoAprovado} bloqueado={props.bloqueado} aoAprovar={props.aoAprovar} />;
    case 'pergunta':
      return <CartaoDaPergunta item={item} aoResponder={props.aoResponder} />;
    case 'entrega':
      return (
        <div className="cartao-chat entrega">
          <h3>Sistema entregue</h3>
          <p>
            Executável em <code>{item.executavel}</code>, com instruções em <code>{item.leiame}</code>. Use o botão Executar para abrir.
          </p>
        </div>
      );
    case 'aviso':
      return (
        <div className={`chat-aviso${item.erro ? ' erro' : ''}`} role={item.erro ? 'alert' : undefined}>
          {item.texto}
        </div>
      );
  }
}

/** Texto do agente: blocos de codigo viram <pre>; o JSON do plano some, porque o cartao ja o mostra. */
function formatar(texto: string): ReactNode[] {
  const partes: ReactNode[] = [];
  const pedacos = texto.split('```');
  pedacos.forEach((pedaco, i) => {
    if (i % 2 === 0) {
      if (pedaco.trim() !== '') partes.push(<p key={i}>{pedaco.trim()}</p>);
      return;
    }
    const quebra = pedaco.indexOf('\n');
    const linguagem = (quebra >= 0 ? pedaco.slice(0, quebra) : pedaco).trim().toLowerCase();
    if (linguagem === 'json') return;
    const codigo = quebra >= 0 ? pedaco.slice(quebra + 1) : '';
    if (codigo.trim() !== '') partes.push(<pre key={i}>{codigo.replace(/\n$/, '')}</pre>);
  });
  return partes;
}

function CartaoDoPlano(props: { plano: Plano; atual: boolean; aprovado: boolean; bloqueado: boolean; aoAprovar(): void }) {
  const { plano } = props;
  return (
    <div className="cartao-chat plano">
      <h3>Plano do sistema</h3>
      <p>{plano.resumo}</p>
      {plano.tabelas.length > 0 && (
        <>
          <h4>Tabelas</h4>
          <ul>
            {plano.tabelas.map((t) => (
              <li key={t.nome}>
                <strong>{t.nome}</strong>: {t.colunas.map((c) => c.nome).join(', ')}
              </li>
            ))}
          </ul>
        </>
      )}
      {plano.classes.length > 0 && (
        <>
          <h4>Classes</h4>
          <ul>
            {plano.classes.map((c) => (
              <li key={c.nome}>
                <strong>{c.nome}</strong> <span className="unit">({c.unit})</span> — {c.responsabilidade}
              </li>
            ))}
          </ul>
        </>
      )}
      {plano.formularios.length > 0 && (
        <>
          <h4>Formulários</h4>
          <ul>
            {plano.formularios.map((f) => (
              <li key={f.nome}>
                <strong>{f.nome}</strong> <span className="unit">({f.unit})</span> — {f.descricao || f.titulo}
              </li>
            ))}
          </ul>
        </>
      )}
      {props.atual &&
        (props.aprovado ? (
          <div className="selo ok">Plano aprovado</div>
        ) : (
          <div className="acoes">
            <button className="botao primario" onClick={props.aoAprovar} disabled={props.bloqueado}>
              Aprovar e construir
            </button>
            <span className="dica">Para mudar algo, peça ao Arquiteto.</span>
          </div>
        ))}
    </div>
  );
}

function CartaoDaPergunta(props: { item: Extract<Item, { tipo: 'pergunta' }>; aoResponder(id: number, resposta: string): void }) {
  const { item } = props;
  const [livre, setLivre] = useState('');
  return (
    <div className="cartao-chat pergunta" role="group" aria-label="Pergunta do agente">
      <h3>O agente precisa de você</h3>
      <p className="pre">{item.pergunta}</p>
      {item.resposta !== null ? (
        <p className="dica">Sua resposta: {item.resposta}</p>
      ) : (
        <>
          <div className="acoes">
            {item.opcoes.map((o) => (
              <button key={o} className="botao" onClick={() => props.aoResponder(item.id, o)}>
                {o}
              </button>
            ))}
          </div>
          <form
            className="resposta-livre"
            onSubmit={(e) => {
              e.preventDefault();
              props.aoResponder(item.id, livre);
            }}
          >
            <input value={livre} onChange={(e) => setLivre(e.target.value)} placeholder="Ou escreva sua resposta" aria-label="Resposta ao agente" />
            <button className="botao" type="submit" disabled={livre.trim() === ''}>
              Responder
            </button>
          </form>
        </>
      )}
    </div>
  );
}

const ESTADO_DA_CHAVE: Record<ConfigDoAgente['chave'], string> = {
  guardada: 'Chave guardada, cifrada pelo sistema operacional.',
  sessao: 'Chave em uso só até fechar a IDE: este sistema não tem cofre de senhas.',
  ambiente: 'Usando a chave da variável de ambiente ANTHROPIC_API_KEY.',
  nenhuma: 'Nenhuma chave informada.',
};

function Ajustes(props: { config: ConfigDoAgente; aoMudar(c: ConfigDoAgente): void; bloqueado: boolean }) {
  const { config, bloqueado } = props;
  const [chave, setChave] = useState('');
  const [url, setUrl] = useState(config.urlOllama);
  const [modeloLocal, setModeloLocal] = useState(config.modeloOllama);

  const mudar = async (mudanca: Parameters<typeof api.agenteConfigurar>[0]) => props.aoMudar(await api.agenteConfigurar(mudanca));

  const guardarChave = async (e: FormEvent) => {
    e.preventDefault();
    props.aoMudar(await api.agenteDefinirChave(chave));
    setChave('');
  };

  return (
    <div className="chat-ajustes">
      <div className="campo">
        <label htmlFor="provedor">Provedor</label>
        <select id="provedor" value={config.provedor} disabled={bloqueado} onChange={(e) => void mudar({ provedor: e.target.value as NomeProvedor })}>
          <option value="claude">Claude (API da Anthropic)</option>
          <option value="ollama">Ollama (modelo local)</option>
        </select>
      </div>
      {config.provedor === 'claude' ? (
        <>
          <div className="campo">
            <label htmlFor="modelo-claude">Modelo</label>
            <select id="modelo-claude" value={config.modeloClaude} disabled={bloqueado} onChange={(e) => void mudar({ modeloClaude: e.target.value })}>
              {config.modelosClaude.map((m) => (
                <option key={m}>{m}</option>
              ))}
            </select>
          </div>
          <form className="campo" onSubmit={(e) => void guardarChave(e)}>
            <label htmlFor="chave">Chave da API</label>
            <div className="com-botao">
              <input id="chave" type="password" value={chave} onChange={(e) => setChave(e.target.value)} placeholder="sk-ant-…" autoComplete="off" spellCheck={false} />
              <button className="botao" type="submit" disabled={chave.trim() === ''}>
                Guardar
              </button>
            </div>
            <div className="dica">
              {ESTADO_DA_CHAVE[config.chave]}{' '}
              {(config.chave === 'guardada' || config.chave === 'sessao') && (
                <button className="link" type="button" onClick={async () => props.aoMudar(await api.agenteDefinirChave(''))}>
                  Apagar
                </button>
              )}
            </div>
          </form>
        </>
      ) : (
        <>
          <div className="campo">
            <label htmlFor="modelo-ollama">Modelo</label>
            <input id="modelo-ollama" list="modelos-ollama" value={modeloLocal} disabled={bloqueado} spellCheck={false} onChange={(e) => setModeloLocal(e.target.value)} onBlur={() => void mudar({ modeloOllama: modeloLocal.trim() })} />
            <datalist id="modelos-ollama">
              {config.modelosOllama.map((m) => (
                <option key={m} value={m} />
              ))}
            </datalist>
          </div>
          <div className="campo">
            <label htmlFor="url-ollama">Endereço do Ollama</label>
            <input id="url-ollama" value={url} disabled={bloqueado} spellCheck={false} onChange={(e) => setUrl(e.target.value)} onBlur={() => void mudar({ urlOllama: url.trim() })} />
            <div className="dica">O modelo precisa estar baixado: ollama pull {config.modeloOllama}</div>
          </div>
        </>
      )}
    </div>
  );
}
