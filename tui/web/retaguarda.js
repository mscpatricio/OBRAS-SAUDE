// Retaguarda do município: fila de sinais vermelhos com o telefone da família.
// Código de acesso e nome do profissional ficam só nesta aba (sessionStorage).
const $ = (id) => document.getElementById(id);
$("rt-token").value = sessionStorage.getItem("tui:retaguarda") ?? "";
$("rt-nome").value = sessionStorage.getItem("tui:retaguarda-nome") ?? "";

const fmtHora = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" });
const ESTADOS = { aguardando: "Aguardando contato", em_contato: "Em acompanhamento", concluido: "Concluído" };
const ACOES = { contato_feito: "Falou com a família", sem_contato: "Tentou e não conseguiu", concluido: "Caso concluído" };

function el(tag, props = {}, ...filhos) {
  const e = document.createElement(tag);
  Object.assign(e, props);
  e.append(...filhos.filter((f) => f !== null && f !== undefined));
  return e;
}

function telefoneFormatado(d) {
  return d.length === 11 ? `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}` : `(${d.slice(0, 2)}) ${d.slice(2, 6)}-${d.slice(6)}`;
}

function tempo(h) {
  if (h < 1) return "há menos de 1 hora";
  if (h < 48) return `há ${h} ${h === 1 ? "hora" : "horas"}`;
  return `há ${Math.floor(h / 24)} dias`;
}

function cartao(c) {
  const li = el("li", { className: "rt-caso" });
  li.dataset.estado = c.estado;
  li.dataset.atrasado = c.atrasado ? "sim" : "nao";

  const quando = el("p", { className: "rt-quando" }, `${fmtHora.format(new Date(c.em))}, ${tempo(c.horasDesde)}`);
  if (c.atrasado) quando.append(" · ", el("strong", {}, "passou de 24 h"));
  const estado = el("span", { className: "rt-estado" }, ESTADOS[c.estado]);
  estado.dataset.estado = c.estado;
  const cabeca = el("div", { className: "rt-cabeca" }, el("h2", { className: "rt-sinal" }, c.sinal), estado);

  const j = c.jovem;
  const jovem = el("p", { className: "rt-jovem" }, `${j.apelido}, ${j.idadeAnos} anos${j.municipio ? ` · ${j.municipio}` : ""}`);

  const adultos = el(
    "ul",
    { className: "rt-adultos" },
    ...c.adultos.map((a) =>
      el(
        "li",
        {},
        `${a.nome} (${a.relacao})`,
        a.telefone
          ? el("a", { className: "rt-tel", href: `tel:+55${a.telefone}` }, `Ligar ${telefoneFormatado(a.telefone)}`)
          : el("span", { className: "rt-sem-tel" }, "sem telefone: procure pela unidade de saúde da cidade"),
      ),
    ),
  );

  const detalhes = el(
    "details",
    {},
    el("summary", {}, "O que a família já ouviu e o que foi dito"),
    el("p", { className: "rt-rotulo" }, "Orientação que o TUÍ deu"),
    el("p", {}, c.orientacaoDada),
    c.encaminharPara.length ? el("p", {}, `Encaminhar para: ${c.encaminharPara.join(", ")}`) : null,
    el("p", { className: "rt-rotulo" }, "O que motivou o sinal"),
    el("p", {}, c.evidencia),
  );

  const historico = c.acoes.length
    ? el(
        "ol",
        { className: "rt-historico" },
        ...c.acoes.map((a) => el("li", {}, `${fmtHora.format(new Date(a.em))}: ${ACOES[a.acao]} (${a.profissional})${a.nota ? `. ${a.nota}` : ""}`)),
      )
    : null;

  li.append(cabeca, quando, jovem, adultos, detalhes);
  if (historico) li.append(el("div", {}, el("p", { className: "rt-rotulo" }, "Registro"), historico));

  if (c.estado !== "concluido") {
    const nota = el("textarea", { maxLength: 500, id: `nota-${c.alertaId}` });
    const botoes = el("div", { className: "rt-botoes" });
    const registrar = async (acao, botao) => {
      botoes.querySelectorAll("button").forEach((b) => (b.disabled = true));
      try {
        await chamar("/api/retaguarda/acao", { method: "POST", body: JSON.stringify({ alertaId: c.alertaId, acao, profissional: nomeAtual(), nota: nota.value }) });
        await carregar();
      } catch (e) {
        mostrarErro(e.message);
        botoes.querySelectorAll("button").forEach((b) => (b.disabled = false));
        botao.focus();
      }
    };
    for (const [acao, rotulo, classe] of [
      ["contato_feito", "Liguei e falei com a família", "pg-botao"],
      ["sem_contato", "Liguei e não consegui", "rt-botao-sec"],
      ["concluido", "Caso concluído", "rt-botao-sec"],
    ]) {
      const b = el("button", { type: "button", className: classe }, rotulo);
      b.addEventListener("click", () => registrar(acao, b));
      botoes.append(b);
    }
    li.append(el("div", { className: "rt-acoes" }, el("label", { htmlFor: nota.id }, "Anotação (opcional)", nota), botoes));
  }
  return li;
}

const tokenAtual = () => sessionStorage.getItem("tui:retaguarda") ?? "";
const nomeAtual = () => sessionStorage.getItem("tui:retaguarda-nome") ?? "";

async function chamar(caminho, opcoes = {}) {
  const r = await fetch(caminho, { ...opcoes, headers: { authorization: `Bearer ${tokenAtual()}`, "content-type": "application/json" } });
  const corpo = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(r.status === 401 ? "Código de acesso inválido." : r.status === 404 && !corpo.erro?.includes("alerta") ? "A retaguarda está desligada neste servidor." : corpo.erro ?? "Não foi possível falar com o servidor.");
  return corpo;
}

function mostrarErro(texto) {
  $("rt-erro").textContent = texto;
  $("rt-erro").hidden = !texto;
}

async function carregar() {
  const { fila } = await chamar("/api/retaguarda");
  mostrarErro("");
  const abertos = fila.filter((c) => c.estado !== "concluido");
  const atrasados = abertos.filter((c) => c.atrasado).length;
  $("rt-resumo").textContent = abertos.length
    ? `${abertos.length} ${abertos.length === 1 ? "caso aberto" : "casos abertos"}${atrasados ? `, ${atrasados} ${atrasados === 1 ? "passou" : "passaram"} de 24 h sem contato` : ""}`
    : "Nenhum caso aberto";
  $("rt-fila").replaceChildren(...fila.map(cartao));
  $("rt-vazio").hidden = fila.length > 0;
  $("rt-resultado").hidden = false;
}

$("rt-entrar").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  sessionStorage.setItem("tui:retaguarda", $("rt-token").value.trim());
  sessionStorage.setItem("tui:retaguarda-nome", $("rt-nome").value.trim());
  try {
    await carregar();
  } catch (e) {
    mostrarErro(e.message);
  }
});
$("rt-atualizar").addEventListener("click", () => carregar().catch((e) => mostrarErro(e.message)));
setInterval(() => {
  // não atualiza enquanto alguém escreve uma anotação
  const escrevendo = [...document.querySelectorAll(".rt-acoes textarea")].some((t) => t.value || t === document.activeElement);
  if (!$("rt-resultado").hidden && !document.hidden && !escrevendo) carregar().catch(() => {});
}, 60_000);
