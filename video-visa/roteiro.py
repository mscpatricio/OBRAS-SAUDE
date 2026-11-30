"""Roteiro do vídeo "POV: Você É uma Denúncia que Nasceu Há 9 Segundos".

Cada item: (voz, texto, pausa_depois_s, cena, deixa)
  voz   : "n" narrador | "s" voz do sistema | "-" silêncio (texto = duração em s)
  cena  : cena visual em render.py; itens seguidos com a mesma cena formam um bloco
  deixa : nome opcional usado pela cena para sincronizar uma animação com a fala
"""

TITULO = "POV: Você É uma Denúncia que Nasceu Há 9 Segundos"

CAPITULOS = [
    "Nove segundos",
    "A gaveta",
    "O protocolo",
    "O risco",
    "A inspeção",
    "Encerrada",
]

R = []


def cap(i):
    R.append(("-", "3.2", 0.0, f"titulo:{i}", None))


def n(texto, pausa, cena, deixa=None):
    R.append(("n", texto, pausa, cena, deixa))


def s(texto, pausa, cena, deixa=None):
    R.append(("s", texto, pausa, cena, deixa))


# ───────────────────────── 1 · NOVE SEGUNDOS ─────────────────────────
cap(0)
s("Denúncia registrada. Viva há nove segundos.", 0.9, "nascer", "sys")
n("Você acaba de nascer. Não tem corpo, não tem rosto. Tem quatro linhas de texto, "
  "digitadas com pressa num celular, na sala de espera de um pronto-socorro.", 0.6, "nascer", "texto")
n("Uma mãe escreveu você. O filho dela almoçou num restaurante do centro e, seis horas depois, "
  "não parava de vomitar.", 0.5, "nascer")
n("Ela não sabe o que é vigilância sanitária. Só sabe que alguém precisa saber.", 0.6, "nascer")
n("Você é esse aviso. Você é uma denúncia.", 0.5, "nascer", "nome")
n("E você tem uma vontade só: chegar em quem pode fazer alguma coisa.", 0.9, "nascer")

s("Denúncia um. Impressa. Carimbada. Arquivada.", 0.7, "arquivo:1", "sys")
n("Você vira uma folha de papel, dentro de uma pasta, dentro de uma gaveta.", 0.5, "arquivo:1", "gaveta")
n("Não dói. Ninguém decidiu te ignorar. Você só não chegou.", 1.0, "arquivo:1")

n("Outra. Você nasce de novo. Mesmo restaurante, outra família.", 0.5, "arquivo:2")
s("Denúncia dois. Viva há quatro segundos. Arquivada.", 0.9, "arquivo:2", "sys")

n("A terceira chega por telefone, anotada num caderno.", 0.5, "arquivo:3")
s("Denúncia três. Caderno extraviado.", 1.0, "arquivo:3", "sys")

n("Três vezes você nasceu. Três vezes disse a verdade.", 0.5, "aberto")
n("E o restaurante abriu no dia seguinte, no mesmo horário, com a mesma geladeira.", 1.4, "aberto", "abre")

# ───────────────────────── 2 · A GAVETA ─────────────────────────
cap(1)
n("Repara no que aconteceu. Não tem vilão nessa história. Tem conta.", 0.7, "cidade")
n("Nesta cidade inventada, são quatro mil estabelecimentos. Padaria, farmácia, açougue, "
  "clínica, salão, escola.", 0.4, "cidade", "quatromil")
n("E três fiscais.", 0.8, "cidade", "fiscais")
n("Três pessoas, uma planilha, um armário de pastas e um carro dividido com outro setor.", 0.9, "cidade")

n("Toda manhã, elas escolhem aonde ir. Não pelo que é mais perigoso, porque ninguém sabe "
  "o que é mais perigoso. Vão no que está em cima da pilha.", 0.6, "pilha", "pilha")
n("E você está embaixo.", 0.5, "pilha", "voce")
n("Junto com o alvará que venceu em março. Com a inspeção que ninguém lembra se foi feita. "
  "Com a outra denúncia do mesmo endereço, que está em outra gaveta e nunca vai te encontrar.", 0.7,
  "gavetas", "itens")
n("A informação existe. Ela só não se encontra.", 1.0, "gavetas", "falha")

n("É assim que um problema pequeno atravessa a cidade inteira, sem que ninguém tenha "
  "decidido deixar.", 1.5, "espalha")

# ───────────────────────── 3 · O PROTOCOLO ─────────────────────────
cap(2)
s("Sistema de Vigilância Sanitária, online. Denúncia quatro. Viva há nove segundos.", 0.8, "boot", "sys")
n("Você nasce de novo. Mesma mensagem, mesmo restaurante. Mas dessa vez alguma coisa é diferente.", 0.7, "boot")
n("Antes de completar um minuto de vida, você ganha um número. Um protocolo.", 0.4, "boot", "protocolo")
n("A mãe recebe o mesmo número no celular. Pela primeira vez, você pode ser cobrada.", 0.9, "boot", "celular")

n("Depois você ganha um lugar. Um ponto no mapa, rua e número.", 0.6, "mapa", "pino")
n("E então acontece a coisa que nunca tinha acontecido. Você encontra as outras.", 0.6, "mapa", "outras")
s("Estabelecimento localizado. Alvará vencido há duzentos e doze dias. Duas denúncias anteriores. "
  "Última inspeção: sem registro.", 0.8, "mapa", "sys")
n("Duas das versões de você que morreram na gaveta estão aqui. A terceira, a do caderno, "
  "ninguém nunca vai achar.", 0.6, "mapa", "caderno")
n("O alvará de março também está aqui. Tudo no mesmo cadastro, uma coisa ligada na outra.", 0.8, "mapa")

n("Você já não é uma folha. É a linha mais recente de uma história que alguém finalmente "
  "consegue ler inteira.", 1.5, "historia")

# ───────────────────────── 4 · O RISCO ─────────────────────────
cap(3)
n("Agora vem a parte que importa: a fila.", 0.6, "fatores")
n("O sistema não decide nada sozinho. Ele faz uma conta, e mostra.", 0.5, "fatores")
n("Que tipo de lugar é esse? Serve comida para quantas pessoas? Há quanto tempo ninguém entra lá? "
  "Quantas vezes já reclamaram? Tem criança, tem idoso, tem hospital por perto?", 0.6, "fatores", "perguntas")
s("Classificação de risco: alto. Posição na fila: de trezentos e quarenta para dois.", 0.8, "fila", "sys")
n("Você sobe. Passa na frente da banca de revista com alvará atrasado. Passa na frente do salão "
  "que esqueceu de renovar a taxa.", 0.6, "fila", "sobe")
n("Não é que eles não importem. É que três fiscais não cabem em quatro mil lugares, "
  "e alguém precisa ir primeiro aonde o perigo é maior.", 1.0, "fila")

n("Às sete e quinze da manhã, você aparece no tablet da Renata. Fiscal sanitária há onze anos.", 0.5,
  "tablet", "abre")
n("Ela lê você inteira. Você e o seu histórico. E decide ir.", 0.6, "tablet", "decide")
n("A decisão continua sendo dela. Só que agora ela decide sabendo.", 1.5, "tablet")

# ───────────────────────── 5 · A INSPEÇÃO ─────────────────────────
cap(4)
s("Inspeção iniciada. Modo sem conexão.", 0.7, "roteiro", "sys")
n("Na cozinha do restaurante não pega sinal. Não importa. O roteiro de inspeção está no tablet, "
  "e funciona assim mesmo.", 0.6, "roteiro")
n("Item por item. Pia para lavar as mãos. Controle de pragas. Validade. Separação de cru e cozido. "
  "Cada resposta com foto, hora e lugar.", 0.8, "roteiro", "itens")
n("Aí a Renata abre a geladeira e põe o termômetro.", 0.6, "termometro", "abre")
s("Temperatura medida: catorze graus. Limite: cinco.", 0.9, "termometro", "sys")
n("Era isso. Uma geladeira quebrada há semanas, que ninguém consertou porque ninguém cobrou.", 1.0,
  "termometro")

n("O auto de infração sai ali mesmo, assinado na tela.", 0.4, "auto", "doc")
n("O dono recebe a cópia, a lista do que corrigir e o prazo. Sem ida e volta de papel. "
  "Sem volte na semana que vem.", 0.9, "auto", "copia")
n("E o sistema faz uma coisa que a gaveta nunca fez. Ele lembra.", 0.5, "prazo", "lembra")
n("No dia em que o prazo vence, a reinspeção já está na agenda.", 0.8, "prazo", "agenda")
s("Reinspeção. Temperatura medida: três graus. Itens conformes: vinte e seis de vinte e seis.", 1.5,
  "prazo", "sys")

# ───────────────────────── 6 · ENCERRADA ─────────────────────────
cap(5)
n("Numa sala da secretaria, tem um painel. Um mapa da cidade, feito de pontos. "
  "Vermelho onde o risco está alto. Branco onde alguém já foi.", 0.7, "painel", "mapa")
n("Não é um painel para vigiar fiscal. É para a cidade enxergar a si mesma. "
  "Onde os alvarás estão vencendo. Onde as denúncias se repetem. "
  "Onde faz tempo demais que ninguém entra.", 0.7, "painel", "indicadores")
n("O seu ponto era vermelho. Hoje ele fica branco.", 1.0, "painel", "branco")

n("A mãe recebe uma mensagem. Quatro linhas, como as que ela escreveu. "
  "Dizendo o que foi encontrado, e o que foi feito.", 1.0, "mensagem", "msg")

s("Denúncia quatro. Encerrada. Motivo: resolvida.", 0.9, "fim", "sys")
n("E você para. Como das outras vezes, não dói, não escurece.", 0.8, "fim")
n("Mas dessa vez tem uma diferença.", 0.7, "fim")
n("Dessa vez, alguém leu.", 2.2, "fim", "leu")

n("Este vídeo é um cenário. A cidade, a Renata e o restaurante são inventados. "
  "O sistema é o que estamos construindo.", 2.5, "creditos")
