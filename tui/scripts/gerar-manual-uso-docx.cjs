const fs = require("fs");
const D = require("docx");
const { Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType, BorderStyle, ShadingType,
  AlignmentType, HeadingLevel, LevelFormat, Footer, PageNumber, PageBreak } = D;
const T = require("path").resolve(__dirname, "../docs/manual-telas") + "/";
const FONTE = "Arial";
const VERDE = "0F5C55";
const LARGURA = 9638; // A4 com margens de 2 cm

// "**negrito**" vira TextRun em negrito
function runs(s, extra = {}) {
  return s.split(/(\*\*[^*]+\*\*)/).filter(Boolean).map((p) =>
    p.startsWith("**") ? new TextRun({ text: p.slice(2, -2), bold: true, ...extra }) : new TextRun({ text: p, ...extra }));
}
const par = (s, o = {}) => new Paragraph({ children: runs(s), spacing: { after: 120 }, ...o });
const h1 = (s) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(s)] });
const h2 = (s) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(s)] });
let nLista = 0;
const configsNumeracao = [{ reference: "bolinha", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 300 } } } }] }];
const bolinhas = (itens) => itens.map((s) => new Paragraph({ numbering: { reference: "bolinha", level: 0 }, children: runs(s), spacing: { after: 80 } }));
function numerada(itens) {
  const ref = `num${++nLista}`;
  configsNumeracao.push({ reference: ref, levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 360 } } } }] });
  return itens.map((s) => new Paragraph({ numbering: { reference: ref, level: 0 }, children: runs(s), spacing: { after: 80 } }));
}

const semBorda = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
const bordasNenhuma = { top: semBorda, bottom: semBorda, left: semBorda, right: semBorda };
const fina = { style: BorderStyle.SINGLE, size: 4, color: "B8C2C2" };
const bordasFinas = { top: fina, bottom: fina, left: fina, right: fina };

// tela de celular: 1082x2402 px; mostrada com 6 cm de largura
function tela(arquivo, legenda, largura = 170) {
  const alt = Math.round(largura * 2402 / 1082);
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 60, after: 60 },
      children: [new ImageRun({ type: "jpg", data: fs.readFileSync(T + arquivo.replace(".png", ".jpg")), transformation: { width: largura, height: alt },
        altText: { title: legenda, description: legenda, name: arquivo } })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 }, children: [new TextRun({ text: legenda, italics: true, size: 18, color: "4A5555" })] }),
  ];
}
function telas(...pares) { // [arquivo, legenda] lado a lado
  const w = Math.floor(LARGURA / pares.length);
  return [new Table({ width: { size: w * pares.length, type: WidthType.DXA }, columnWidths: pares.map(() => w), borders: { ...bordasNenhuma, insideHorizontal: semBorda, insideVertical: semBorda },
    rows: [new TableRow({ cantSplit: true, children: pares.map(([a, l]) => new TableCell({ width: { size: w, type: WidthType.DXA }, borders: bordasNenhuma, children: tela(a, l, pares.length > 2 ? 140 : 165) })) })] }),
    new Paragraph({ spacing: { after: 120 }, children: [] })];
}
function tabela(cab, linhas, larg = [3600, LARGURA - 3600]) {
  const cel = (s, topo) => new TableCell({ width: { size: 0, type: WidthType.DXA }, borders: bordasFinas,
    shading: topo ? { type: ShadingType.CLEAR, color: "auto", fill: "E3F0EE" } : undefined, margins: { top: 80, bottom: 80, left: 120, right: 120 },
    children: [new Paragraph({ children: runs(s, topo ? { bold: true } : {}) })] });
  const linha = (arr, topo) => new TableRow({ tableHeader: topo, cantSplit: true, children: arr.map((s, i) => { const c = cel(s, topo); c.options = c.options; return new TableCell({ width: { size: larg[i], type: WidthType.DXA }, borders: bordasFinas,
    shading: topo ? { type: ShadingType.CLEAR, color: "auto", fill: "E3F0EE" } : undefined, margins: { top: 80, bottom: 80, left: 120, right: 120 },
    children: [new Paragraph({ children: runs(s, topo ? { bold: true } : {}) })] }); }) });
  return [new Table({ width: { size: LARGURA, type: WidthType.DXA }, columnWidths: larg, rows: [linha(cab, true), ...linhas.map((l) => linha(l, false))] }),
    new Paragraph({ spacing: { after: 120 }, children: [] })];
}
const aviso = (s) => new Paragraph({ children: runs(s), spacing: { before: 120, after: 200 }, shading: { type: ShadingType.CLEAR, color: "auto", fill: "FFF4E0" },
  border: { left: { style: BorderStyle.SINGLE, size: 24, color: "B45309", space: 8 } }, indent: { left: 200, right: 200 } });
const quebra = () => new Paragraph({ children: [new PageBreak()] });

const corpo = [
  new Paragraph({ spacing: { before: 2400, after: 200 }, children: [new TextRun({ text: "TUÍ, versão de teste", bold: true, size: 60, color: VERDE })] }),
  new Paragraph({ spacing: { after: 600 }, children: [new TextRun({ text: "Manual de uso para a equipe, o gestor e a retaguarda", size: 32, color: "4A5555" })] }),
  par("Este manual explica como **entrar** na versão de teste do TUÍ pela internet, como **acompanhar** as famílias voluntárias, como usar o **painel do gestor** e a **tela de sinais de perigo**, e como **publicar** o site."),
  par("Para as famílias, entregue o **Manual do TUÍ para pais e responsáveis**: ele explica o uso no dia a dia, passo a passo."),
  aviso("**Versão de teste.** Use só com a equipe e famílias voluntárias, com dados inventados ou autorizados pela pesquisa. Os dados somem quando o servidor reinicia. O TUÍ não é profissional de saúde e ainda não tem aprovação do comitê de ética para uso com jovens."),
  quebra(),

  h1("1. Entrar no site"),
  ...numerada(["Abra no navegador (Chrome no Android, Safari no iPhone) o **endereço do site** que a coordenação passou, por exemplo **https://usuario-tui-teste.hf.space**.",
    "Digite a **senha da equipe** e toque em **Entrar**.",
    "O celular lembra a senha por **30 dias**. Se o servidor reiniciar, ele pede a senha de novo.",
    "Se errar a senha 10 vezes em um minuto, espere um minuto antes de tentar de novo."]),
  par("Toda página mostra no alto a faixa **“Versão de teste. Não use com dados reais de jovens.”**", { spacing: { before: 120, after: 120 } }),
  ...telas(["20-entrar.jpg", "Página de entrada, com a senha"], ["21-inicio-teste.jpg", "Tela inicial, com a faixa de teste"]),
  h2("Deixar o TUÍ na tela do celular"),
  ...bolinhas(["**Android (Chrome):** três pontinhos → **Adicionar à tela inicial**.", "**iPhone (Safari):** botão de compartilhar → **Adicionar à Tela de Início**."]),
  par("Na primeira consulta, toque em **Permitir** quando o celular pedir o microfone e a câmera.", { spacing: { before: 120, after: 120 } }),

  h1("2. Acompanhar uma família voluntária"),
  par("Na primeira vez, faça o cadastro **junto com a família**, para tirar dúvidas. O resto ela faz sozinha, seguindo o manual dos pais."),
  ...numerada(["**Cadastro:** “Cadastrar um jovem” → apelido, mês e ano de nascimento, nome e relação do adulto, cidade, termo (“sim, autorizo”), concordância do próprio jovem, câmera e, se a cidade tiver o aviso à rede, telefone.",
    "**“Conhecendo você”:** até 3 dias de avaliação. No fim aparece o Perfil de Comunicação.",
    "**Consulta do dia:** 30 minutos, uma por dia, sempre com um adulto junto.",
    "**Tarefas de casa:** aparecem em cartões no fim de cada consulta."]),
  ...telas(["02-cadastro.jpg", "Cadastro por voz"], ["09-consulta.jpg", "Consulta do dia"], ["12-sinal-de-perigo.jpg", "Sinal de perigo"]),
  h2("Como saber se está funcionando"),
  ...bolinhas(["Depois de tocar em **Adulto fala** ou **Jovem fala** e falar, o TUÍ mostra “Entendendo…” e responde em 1 a 3 segundos.",
    "Se o primeiro acesso do dia demorar cerca de 1 minuto, é o servidor gratuito “acordando”. Depois fica rápido.",
    "Sem a chave da IA configurada, o TUÍ responde com **falas fixas**: o cadastro, os sinais de perigo e as telas funcionam, mas a conversa não é livre."]),

  h1("3. Painel do gestor"),
  par("Endereço: **/painel.html** (por exemplo, https://usuario-tui-teste.hf.space/painel.html). Pede o **código do painel**, diferente da senha do site."),
  ...numerada(["Digite o código de acesso.", "Escolha o período (**De** e **Até**). O padrão são os últimos 30 dias.", "Toque em **Ver números**."]),
  par("O painel mostra cobertura, uso, segurança (sinais de perigo e contato em até 24 horas), reavaliações, qualidade da IA e custo. **Não mostra nomes.** Números de 1 a 4 aparecem como **“Menos de 5”**, para que ninguém seja identificado.", { spacing: { before: 120, after: 120 } }),
  ...tela("22-painel.jpg", "Painel do gestor: só números agregados"),

  h1("4. Sinais de perigo (retaguarda do município)"),
  par("Só existe se o servidor tiver o **código da retaguarda** configurado. Com ele, o cadastro avisa a família, antes do “sim”, que um profissional de saúde da cidade é avisado em caso de perigo."),
  par("Endereço: **/retaguarda.html**. Pede o **código da retaguarda** e o **seu nome** (fica no registro de cada ação)."),
  ...numerada(["Os casos **abertos** aparecem primeiro. Os que passaram de **24 horas sem contato** ficam com borda vermelha.",
    "Toque em **Ligar** para telefonar para a família. Se não houver telefone, procure a família pela unidade de saúde.",
    "Abra **“O que a família já ouviu”** para ver a orientação que o TUÍ deu e o que motivou o sinal, e não repetir nem contradizer.",
    "Registre o que aconteceu: **Liguei e falei com a família**, **Liguei e não consegui** ou **Caso concluído**, com uma anotação se quiser.",
    "A tela se atualiza sozinha a cada minuto (menos enquanto você escreve)."]),
  ...tela("23-retaguarda.jpg", "Fila de sinais de perigo, com o botão de ligar"),
  aviso("**Em perigo imediato, não espere a fila:** SAMU 192 · Polícia 190 · Disque 100 · CVV 188."),

  h1("5. Publicar o site (para quem administra)"),
  par("A hospedagem recomendada é o **Hugging Face Spaces**, gratuito, com 2 processadores e 16 GB de memória: cada frase é entendida em cerca de 1,4 segundo. O plano grátis do Render **não serve** (cerca de 30 segundos por frase)."),
  ...numerada(["Crie uma conta gratuita em **huggingface.co**.",
    "Em **New Space**, escolha um nome (por exemplo **tui-teste**), o SDK **Docker** e a opção **Public**. A senha do próprio TUÍ protege o acesso.",
    "Em **Settings → Access Tokens**, crie um token do tipo **Write**.",
    "No computador com o código do TUÍ (Mac, Linux ou o Git Bash do Windows), dentro da pasta tui, rode: **HF_TOKEN=seu-token scripts/publicar-hf.sh seu-usuario/tui-teste**.",
    "No Space, em **Settings → Variables and secrets**, crie como **Secret**: **TUI_SENHA_ACESSO** (senha do site, obrigatória), e se quiser **TUI_PAINEL_TOKEN**, **TUI_RETAGUARDA_TOKEN** e **ANTHROPIC_API_KEY** (liga a IA, cobrada por uso).",
    "Espere a montagem terminar (alguns minutos) e abra o endereço direto **https://seu-usuario-tui-teste.hf.space**. Não use a página do Hugging Face com o site dentro: nela o microfone e a senha podem não funcionar."]),
  ...tabela(["Configuração", "Para quê"], [["TUI_SENHA_ACESSO", "Senha do site inteiro (obrigatória na internet)"], ["ANTHROPIC_API_KEY", "Conversa com a IA. Sem ela, falas fixas"],
    ["TUI_PAINEL_TOKEN", "Código do painel do gestor"], ["TUI_RETAGUARDA_TOKEN", "Código da tela de sinais de perigo; também liga o aviso à rede no cadastro"]], [3600, LARGURA - 3600]),
  par("Para trocar a senha, mude o Secret: o Space reinicia e todos precisam entrar de novo. **Atenção:** ao reiniciar, os cadastros de teste são apagados.", { spacing: { before: 120, after: 120 } }),

  h1("6. Problemas comuns"),
  ...tabela(["O que acontece", "O que fazer"], [["O site demora cerca de 1 minuto para abrir", "É o servidor gratuito acordando. Espere e recarregue"],
    ["Pede a senha de novo", "O servidor reiniciou ou passaram 30 dias. Digite a senha"], ["“Muitas tentativas. Espere um minuto.”", "Espere um minuto e digite com calma"],
    ["O cadastro sumiu", "O servidor reiniciou: na versão de teste os dados não ficam guardados. Cadastre de novo"],
    ["O microfone não funciona", "Use o endereço direto (.hf.space) e permita o microfone nas configurações do navegador"],
    ["O TUÍ responde sempre as mesmas frases", "A chave da IA não está configurada (ANTHROPIC_API_KEY)"],
    ["Painel ou retaguarda dizem “desligado”", "O código correspondente não está configurado no servidor"]], [4300, LARGURA - 4300]),

  h1("7. Contatos"),
  par("Coordenação da pesquisa: ______________________________________________"),
  par("Suporte técnico: ______________________________________________"),
];

const doc = new Document({
  creator: "Projeto TUÍ", title: "TUÍ, versão de teste: manual de uso", language: "pt-BR",
  styles: {
    default: { document: { run: { font: FONTE, size: 24 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONTE, size: 34, bold: true, color: VERDE }, paragraph: { spacing: { before: 360, after: 160 }, keepNext: true, keepLines: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONTE, size: 28, bold: true, color: "1F2A2A" }, paragraph: { spacing: { before: 240, after: 120 }, keepNext: true, keepLines: true, outlineLevel: 1 } },
    ],
  },
  numbering: { config: configsNumeracao },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1134, bottom: 1134, left: 1134, right: 1134 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: "TUÍ, versão de teste · página ", size: 18, color: "6B7676" }), new TextRun({ children: [PageNumber.CURRENT], size: 18, color: "6B7676" })] })] }) },
    children: corpo,
  }],
});
Packer.toBuffer(doc).then((b) => { fs.writeFileSync(process.argv[2], b); console.log("ok", b.length); });
