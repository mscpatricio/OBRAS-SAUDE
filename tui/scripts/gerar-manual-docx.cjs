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
  new Paragraph({ spacing: { before: 2400, after: 200 }, children: [new TextRun({ text: "Manual do TUÍ", bold: true, size: 64, color: VERDE })] }),
  new Paragraph({ spacing: { after: 600 }, children: [new TextRun({ text: "para pais e responsáveis", size: 36, color: "4A5555" })] }),
  par("O TUÍ é um assistente de fala para jovens de **10 a 17 anos**. Ele conversa por voz com o jovem uma vez por dia, por 30 minutos, com um adulto da família junto."),
  aviso("**Importante.** O TUÍ é uma inteligência artificial. **Ele não é fonoaudiólogo nem médico**, não dá diagnóstico e não substitui o atendimento de saúde. Por enquanto ele só pode ser usado dentro de uma pesquisa autorizada."),
  par("**Em perigo, não espere o TUÍ.** SAMU 192 · Polícia 190 · Disque 100 · CVV 188.", { spacing: { before: 400 } }),
  quebra(),

  h1("1. Antes de começar"),
  par("Você vai precisar de:"),
  ...bolinhas(["um **celular** com internet (Wi‑Fi ou dados);", "um **lugar calmo**, com a televisão desligada;",
    "**luz no rosto** do jovem: fique de frente para a janela ou para uma lâmpada, nunca de costas para ela;", "**um adulto junto** durante toda a consulta."]),
  par("**Para achar o TUÍ mais rápido:** abra o endereço que a equipe passou. No Chrome, toque nos três pontinhos e depois em **“Adicionar à tela inicial”**. No iPhone, use o botão de compartilhar e depois **“Adicionar à Tela de Início”**. O TUÍ passa a aparecer como um aplicativo.", { spacing: { before: 120, after: 120 } }),
  par("Na primeira vez, o celular pergunta se o TUÍ pode usar o **microfone** e a **câmera**. Toque em **Permitir**. A câmera é opcional e pode ser desligada depois."),
  ...tela("01-inicio-novo.png", "Tela inicial na primeira vez"),

  h1("2. Como falar com o TUÍ"),
  par("Na tela da conversa há dois botões grandes:"),
  ...bolinhas(["**Adulto fala**: toque quando for você que vai falar;", "**Jovem fala**: toque quando for o jovem que vai falar."]),
  par("Toque no botão e fale normalmente. Quando você parar de falar, o TUÍ entende sozinho.", { spacing: { before: 120, after: 120 } }),
  ...bolinhas(["O TUÍ **só escuta depois do toque**. Ele não fica ouvindo o tempo todo.",
    "Se aparecer **“Não ouvi nada. Toque e fale de novo.”**, toque outra vez e fale um pouco mais perto do celular.",
    "O TUÍ não guarda o áudio nem o vídeo. Ele guarda só o que entendeu das falas."]),
  ...tela("02-cadastro.png", "A pergunta do TUÍ aparece escrita; embaixo, os botões Adulto fala e Jovem fala"),

  h1("3. Cadastro (só na primeira vez)"),
  ...numerada(["Na tela inicial, toque em **“Cadastrar um jovem”**.",
    "O TUÍ faz algumas perguntas. Responda tocando em **Adulto fala**: o **apelido** do jovem (não precisa do nome completo); o **mês e o ano** em que ele nasceu, por exemplo “março de 2013”; o **seu nome** e o que você é do jovem (mãe, pai, avó, tio…); a **cidade** onde vocês moram.",
    "O TUÍ lê o **termo de autorização**. Ouça até o fim. Se concordar, diga **“sim, autorizo”**.",
    "Depois o TUÍ fala **com o jovem** e pergunta se ele quer participar. **A decisão também é dele.** Se ele disser que não, o cadastro não é feito.",
    "O TUÍ pergunta se pode usar a **câmera** durante a consulta. Responda sim ou não.",
    "Em algumas cidades, o TUÍ pede um **telefone com DDD**. Ele serve só para um profissional de saúde da cidade ligar se aparecer um sinal de perigo. Fale os números um por um, por exemplo “96, 9 8123 4567”. Pode responder **“não”**: o telefone não é obrigatório."]),
  par("Ao final, o TUÍ diz que o cadastro está feito. Na tela inicial aparece o botão **“Começar a consulta de (apelido)”**.", { spacing: { before: 120, after: 120 } }),
  ...telas(["03-termo.png", "O termo de autorização, lido em voz alta"], ["04-inicio-cadastrado.png", "Tela inicial depois do cadastro"]),

  h1("4. As primeiras consultas: “Conhecendo você”"),
  par("As primeiras consultas servem para o TUÍ conhecer a fala do jovem. Elas são feitas em até **3 dias**; o alto da tela mostra em que dia vocês estão e quanto falta. Elas têm:"),
  ...bolinhas(["**perguntas para o adulto** sobre a história da fala, da audição e da alimentação;", "**perguntas para o jovem** sobre como ele se sente quando fala;",
    "**figuras na tela**: o TUÍ fala uma palavra e o jovem toca na figura certa;", "**figuras para dizer o nome**: aparece uma figura e o jovem fala o que é;",
    "**uma história**: o jovem conta algo por uns 3 minutos e, no fim, você toca em **“Terminei de contar”**."]),
  ...telas(["05-avaliacao-escolha.png", "Tocar na figura que ouviu"], ["06-avaliacao-nomear.png", "Dizer o nome da figura"]),
  par("Botões que ajudam:"),
  ...bolinhas(["**“Não respondeu”**: quando o jovem não quiser ou não souber responder. Não tem problema.", "**“Parar por hoje”**: se o jovem cansar. Vocês continuam outro dia, de onde pararam."]),
  par("No fim, aparece o **Perfil de Comunicação**: um resumo do que o TUÍ observou e do que vão treinar. **Não é um diagnóstico.**", { spacing: { before: 120, after: 120 } }),
  ...telas(["07-avaliacao-historia.png", "Contar uma história, com o relógio"], ["08-perfil.png", "O Perfil de Comunicação"]),

  h1("5. A consulta do dia a dia (30 minutos)"),
  ...numerada(["Toque em **“Começar a consulta de (apelido)”**.", "**Arrumando o celular:** o TUÍ confere a luz e o barulho. Se ele pedir, vire o celular para a luz ou desligue a televisão.",
    "A consulta segue estas partes, que aparecem no alto da tela com o relógio:"]),
  ...tabela(["Parte", "O que acontece"], [["Chegada", "O TUÍ cumprimenta e pergunta como o jovem está"], ["Como foi ontem", "Vocês contam como foram as tarefas de casa"],
    ["Aquecimento", "Exercícios rápidos de boca e de voz"], ["Treino principal", "O treino do som ou da habilidade do momento"],
    ["Usando na conversa", "O jovem usa o que treinou numa conversa sobre um assunto de que ele gosta"], ["Dia de medir", "Uma vez por semana, o TUÍ mede o progresso"],
    ["Tarefa de casa", "O TUÍ explica o que fazer até amanhã"], ["Até amanhã", "Um resumo rápido e a despedida"]]),
  par("**Combinados importantes:**"),
  ...bolinhas(["**É uma consulta por dia.** Se tentar abrir outra, o TUÍ avisa que o resto do dia é das tarefas de casa.",
    "**Fique junto o tempo todo.** Se você disser que vai sair (por exemplo, “vou ali e já volto”), o TUÍ **pausa** a consulta e espera você voltar. Quando voltar, toque em **Adulto fala** e diga **“voltei”**.",
    "Às vezes aparece uma **“Dica para o adulto”** na tela: é para você ler, não precisa falar em voz alta.",
    "O TUÍ conversa **direto com o jovem**, de igual para igual. Deixe o jovem responder no tempo dele. Não complete as frases por ele.",
    "Se precisar parar, toque em **“Parar por hoje”**."]),
  ...telas(["09-consulta.png", "Treino: a boca desenhada mostra o movimento"], ["10-pausa.png", "Pausa enquanto o adulto está fora"]),

  h1("6. Tarefas de casa"),
  par("No fim de cada consulta aparecem **cartões com tarefas** curtas para fazer em casa."),
  ...bolinhas(["Para ouvir de novo, toque em **“Ouvir as tarefas de casa”** na tela inicial.", "No dia seguinte, o TUÍ pergunta como foi. Pode dizer a verdade, inclusive se não deu para fazer."]),
  ...tela("11-tarefas.png", "Cartões de tarefa, com o botão Ouvir de novo"),

  h1("7. “Conversar com dicas”"),
  par("Este botão serve para **conversas do dia a dia**: no jantar, no carro, fazendo um trabalho da escola. O TUÍ mostra **dicas só na tela**, para o adulto ler, e **não fala nada em voz alta**, para não expor o jovem."),
  par("Para terminar, toque em **“Terminar a conversa”**."),
  ...tela("13-dicas.png", "Uma dica para o adulto, só na tela"),

  h1("8. Se aparecer um sinal de perigo"),
  par("Se o TUÍ ouvir algo que indique risco, por exemplo engasgo forte, perda de fala que o jovem já tinha, violência ou vontade de se machucar, ele:"),
  ...numerada(["**para a consulta**;", "fala uma **orientação** e os **números de ajuda**;", "gera uma **carta de encaminhamento** para levar ao serviço de saúde;",
    "**se a sua cidade tiver o aviso à rede de saúde** e vocês tiverem aceitado no cadastro, um **profissional de saúde da cidade** recebe o aviso e procura a família."]),
  par("**O TUÍ não guarda segredo.** Se o jovem contar que corre perigo, o TUÍ diz a ele, com cuidado, que vai avisar um adulto de confiança.", { spacing: { before: 120, after: 120 } }),
  ...tela("12-sinal-de-perigo.png", "A orientação aparece em vermelho, com o link da carta para imprimir"),
  h2("Números de ajuda (gratuitos)"),
  ...tabela(["Situação", "Número"], [["Emergência de saúde", "**SAMU 192**"], ["Perigo agora (violência)", "**Polícia 190**"],
    ["Violência contra criança ou adolescente", "**Disque 100** (24 horas)"], ["Sofrimento emocional, vontade de se machucar", "**CVV 188** (24 horas)"]], [5400, LARGURA - 5400]),
  aviso("**Em perigo, não espere o TUÍ.** Ligue para esses números."),

  h1("9. O que o TUÍ nunca faz"),
  ...bolinhas(["**Não dá diagnóstico** e não diz o nome de doenças.", "**Não receita remédio.**", "**Não pede fotos**, endereço, escola, senha nem documentos.",
    "**Não guarda segredo** sobre perigo.", "**Não substitui** o fonoaudiólogo, o médico ou a escola."]),
  par("Se ele pedir alguma dessas coisas, **pare a consulta** e avise a equipe da pesquisa.", { spacing: { before: 120, after: 120 } }),

  h1("10. Dados e permissões"),
  par("Na tela inicial, toque em **“Dados e permissões”**. Lá você pode:"),
  ...bolinhas(["**Baixar todos os dados**: uma cópia de tudo o que o TUÍ guardou;", "**Desligar permissões** que não são obrigatórias, como a câmera, sem parar as consultas;",
    "**Gerar código** para usar o TUÍ em **outro celular** da família (veja abaixo);", "**Apagar tudo** sobre o jovem. O TUÍ pede confirmação antes. **Não dá para desfazer.**"]),
  ...telas(["14-dados.png", "Dados e permissões"], ["16-apagar.png", "Antes de apagar, o TUÍ pede confirmação"]),
  h2("Usar em outro celular"),
  ...numerada(["No celular que **já tem** o cadastro: **Dados e permissões → Gerar código**. Aparecem 6 números.",
    "No celular **novo**: abra o TUÍ e toque em **“Já tenho cadastro em outro celular”**.", "Digite os 6 números e toque em **Entrar**."]),
  par("O código vale por **10 minutos** e só pode ser usado **uma vez**.", { spacing: { before: 120, after: 120 } }),
  ...telas(["15-codigo.png", "No celular que já tem o cadastro"], ["17-vincular.png", "No celular novo"]),

  h1("11. Problemas comuns"),
  ...tabela(["O que aparece", "O que fazer"], [["“Não ouvi nada. Toque e fale de novo.”", "Toque de novo e fale mais perto do celular"],
    ["“Está escuro…”", "Acenda uma luz ou vire para a janela"], ["“A luz está atrás de você…”", "Vire o celular para a luz ficar no rosto"],
    ["“Está com barulho…”", "Desligue a TV ou vá para outro cômodo"], ["“A internet caiu. Tentando voltar…”", "Espere um pouco ou ligue o Wi‑Fi"],
    ["“A consulta de hoje já foi feita”", "Volte amanhã. Hoje, só as tarefas de casa"], ["O TUÍ não pede o microfone", "Nas configurações do navegador, permita o microfone para o site do TUÍ"],
    ["Trocou de celular e o TUÍ não reconhece", "Use o código de 6 números (seção 10)"]], [4300, LARGURA - 4300]),

  h1("12. Dúvidas"),
  par("Fale com a **equipe da pesquisa** que passou o TUÍ para vocês."),
  par("Contato da equipe: ______________________________________________"),
  par("Telefone: ______________________   E-mail: _________________________"),
];

const doc = new Document({
  creator: "Projeto TUÍ", title: "Manual do TUÍ para pais e responsáveis", language: "pt-BR",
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
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: "Manual do TUÍ · página ", size: 18, color: "6B7676" }), new TextRun({ children: [PageNumber.CURRENT], size: 18, color: "6B7676" })] })] }) },
    children: corpo,
  }],
});
Packer.toBuffer(doc).then((b) => { fs.writeFileSync(process.argv[2], b); console.log("ok", b.length); });
