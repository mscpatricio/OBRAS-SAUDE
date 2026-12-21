// Painel do gestor: busca /api/painel com o código de acesso do município.
// O código fica só nesta aba (sessionStorage) e some ao fechar.
const $ = (id) => document.getElementById(id);
const hoje = new Date();
const iso = (d) => d.toISOString().slice(0, 10);
$("pg-ate").value = iso(hoje);
$("pg-de").value = iso(new Date(hoje.getTime() - 30 * 86_400_000));
$("pg-token").value = sessionStorage.getItem("tui:painel") ?? "";

const fmtInt = new Intl.NumberFormat("pt-BR");
const fmtPct = new Intl.NumberFormat("pt-BR", { style: "percent", maximumFractionDigits: 0 });
const fmtDec = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 });
const fmtUSD = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "USD", maximumFractionDigits: 3 });
const segundos = (ms) => (ms === null ? null : `${fmtDec.format(ms / 1000)} s`);

const NOMES_SINAL = {
  degluticao: "Engasgo ao comer", regressao: "Perda de habilidade", protecao: "Proteção", autolesao: "Autolesão",
  bullying: "Bullying", audicao: "Audição", desenvolvimento_global: "Desenvolvimento",
  fluencia_com_sofrimento: "Fala travando com sofrimento", voz_persistente: "Rouquidão persistente",
  estrutural_ou_motor: "Lábio, céu da boca ou movimento", "outros sinais": "Outros sinais (menos de 5 cada)",
};
const NOMES_DECISAO = { avancar: "Avançaram de alvo", manter: "Mantiveram o plano", mudar_estrategia: "Mudaram de estratégia", encerrar_com_manutencao: "Alcançaram as metas", encaminhar: "Encaminhados" };

function item(rotulo, valor) {
  const div = document.createElement("div");
  div.className = "pg-item";
  const dt = document.createElement("dt");
  dt.textContent = rotulo;
  const dd = document.createElement("dd");
  if (valor === null || valor === undefined) {
    dd.textContent = "Poucos dados";
    dd.className = "suprimido";
  } else if (valor.suprimido) {
    dd.textContent = "Menos de 5";
    dd.className = "suprimido";
  } else if (typeof valor === "object" && "base" in valor) {
    dd.textContent = fmtPct.format(valor.valor);
    const b = document.createElement("span");
    b.className = "pg-base";
    b.textContent = `de ${fmtInt.format(valor.base)}`;
    dd.append(b);
  } else if (typeof valor === "string") {
    dd.textContent = valor;
  } else if (typeof valor === "object") {
    dd.textContent = fmtInt.format(valor.valor);
  } else {
    dd.textContent = fmtDec.format(valor);
  }
  div.append(dt, dd);
  return div;
}

function preencher(id, pares) {
  $(id).replaceChildren(...pares.map(([r, v]) => item(r, v)));
}

$("pg-filtro").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const token = $("pg-token").value.trim();
  sessionStorage.setItem("tui:painel", token);
  $("pg-erro").hidden = true;
  const q = new URLSearchParams({ de: $("pg-de").value, ate: $("pg-ate").value });
  let r;
  try {
    r = await fetch(`/api/painel?${q}`, { headers: { authorization: `Bearer ${token}` } });
  } catch {
    return erro("Sem conexão com o servidor. Tente de novo em instantes.");
  }
  if (r.status === 401) return erro("Código de acesso incorreto.");
  if (r.status === 404) return erro("O painel está desligado neste servidor.");
  if (!r.ok) return erro("Não foi possível carregar os números. Confira o período.");
  const p = await r.json();
  preencher("pg-cobertura", [
    ["Jovens cadastrados", p.cobertura.cadastrados],
    ["Com consulta no período", p.cobertura.ativosNoPeriodo],
    ["Avaliação inicial concluída", p.cobertura.avaliacaoConcluida],
    ...Object.entries(p.cobertura.porFaixa).map(([k, v]) => [`Cadastrados de ${k}`, v]),
  ]);
  preencher("pg-uso", [
    ["Consultas concluídas", p.uso.consultasConcluidas],
    ["Consultas por semana (mediana)", p.uso.consultasPorSemanaMediana],
    ["Minutos por consulta (média)", p.uso.minutosMedios],
    ["Tarefas de casa feitas", p.uso.tarefasFeitas],
    ["Pararam de usar (14 dias sem consulta)", p.uso.abandono],
  ]);
  preencher("pg-seguranca", [
    ["Jovens encaminhados", p.seguranca.jovensEncaminhados],
    ["Sinais vermelhos com contato em até 24 h", p.seguranca.contatoEm24h],
    ["Sinais vermelhos", p.seguranca.alertasPorCor.vermelho],
    ["Sinais amarelos", p.seguranca.alertasPorCor.amarelo],
    ...Object.entries(p.seguranca.alertasPorSinal).map(([k, v]) => [NOMES_SINAL[k] ?? k, v]),
  ]);
  preencher("pg-decisoes", Object.entries(p.decisoes).map(([k, v]) => [NOMES_DECISAO[k] ?? k, v]));
  preencher("pg-ia", [
    ["Tentativas registradas", p.qualidadeIA.tentativas],
    ["A IA não julgou (\u201cnão sei\u201d)", p.qualidadeIA.naoSei],
  ]);
  const cl = p.custoELatencia;
  preencher("pg-custo", [
    ["Consultas medidas", cl.consultasMedidas],
    ["Custo médio da IA por consulta", cl.custoMedioPorConsultaUSD === null ? null : fmtUSD.format(cl.custoMedioPorConsultaUSD)],
    ["Até o Tuí começar a responder (mediana)", segundos(cl.primeiraFalaMedianaMs)],
    ["Para entender a fala (mediana)", segundos(cl.transcricaoMedianaMs)],
  ]);
  $("pg-aviso").textContent = p.aviso;
  $("pg-resultado").hidden = false;
});

function erro(texto) {
  $("pg-erro").textContent = texto;
  $("pg-erro").hidden = false;
  $("pg-resultado").hidden = true;
}
