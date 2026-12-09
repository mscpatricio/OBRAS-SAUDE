# Guia do roteiro

Tudo o que o vídeo mostra e fala sai de um arquivo `roteiros/<slug>.roteiro`. Este guia tem duas
partes: **a fórmula** (o que escrever) e **a linguagem** (como escrever). O exemplo completo é
`roteiros/7-dias-sem-dormir.roteiro`.

## Parte 1 — A fórmula

### Premissa
Transforme o tema em **"E se VOCÊ…?"** ou **"E se o MUNDO INTEIRO…?"**, com um desafio, um prêmio
ou um prazo. O espectador é o protagonista (`voce`) e é **o único que entende do assunto**; os
outros personagens (família, amigos, colegas) erram de forma engraçada e é assim que o conteúdo é
ensinado. Todo fato do tema vira uma **regra numerada**.

### Vídeo longo (alvo 4–10 min; 150–250 palavras por minuto de roteiro)

1. **Abertura fria (até 25 s)** — a pergunta "E se…", 2–3 imagens concretas, a piada recorrente
   adiantada, o prêmio/risco e a promessa do clímax ("mas no dia 7…").
2. **"Este é você."** — quem é o protagonista, o evento que dispara tudo, a reação de cada
   personagem, "todos olham para você", e a frase "vocês vão seguir as minhas regras".
3. **Etapas (dias, fases, níveis)** — 4 a 6. Em cada uma: `!dia`, novo cenário, `!contador`
   subindo, `!regra N`, explicação em 1–2 frases, demonstração cômica com um personagem, e
   consequência (alguém é "eliminado", ganha ou perde algo).
4. **CTA aos ~60%** — dentro da história, com humor invertido ("quem se inscrever ganha…; não se
   inscreveu? …").
5. **Clímax na última etapa** — `!aviso`, música `epico`, **as regras voltam uma a uma** (repita os
   `!regra`), contagem regressiva, pausa dramática, uma frase de uma palavra.
6. **Virada e recompensa** — quem realmente ganha e por quê (a lição do tema em 1 frase, numa
   `!placa`).
7. **Comentário-chave** — "Comenta PALAVRA se você também…".
8. **Loop** — "tudo normal?" → o elemento do início reaparece → última fala curta e cortada.

### Regras de escrita
- Frases de **4 a 9 palavras**, presente, 2ª pessoa. **Uma frase = uma cena** (2,5–4 s por cena).
- Regra de três, repetição, onomatopeia (`!onom`), frases de uma palavra ("Eliminado.").
- Cada personagem tem **uma piada recorrente** que aparece 3 vezes e paga no final.
- Tudo o que é ensinado numa regra precisa **voltar no clímax**.
- Números sempre sobem: use `!contador` e `!barra`.
- Marque 1 `*destaque*` por frase (a palavra que carrega o sentido).
- Capítulos (`##`) a cada 20–40 s, com título-gancho curto.
- **Fatos**: só afirme o que foi conferido. Em saúde, direito e finanças, diga o que é ilustração
  e inclua o aviso adequado na descrição ("conteúdo educativo…").

### Short (30–55 s)
História própria com a mesma premissa, **não** um corte do longo. Use `=== SHORT cronometro` e
5–6 `!etapa`; personagem em close (`t=1.5` a `1.9`); 1 fato por etapa; a última fala emenda na
primeira (loop).

### Story (12–20 s)
Pergunta direta numa `!placa`, 2 fatos-relâmpago, chamada para o vídeo. Topo e base ficam livres
para a interface do aplicativo (o gerador já reserva).

### Capa
Fundo `palco`, protagonista em `choque` de um lado, **3 linhas de texto em 3 cores** do outro,
no máximo 4 palavras.

## Parte 2 — A linguagem `.roteiro`

```
titulo: E se VOCÊ ficasse 7 DIAS sem DORMIR? 😱
titulo_short: ...
slug: 7-dias-sem-dormir
comentario: DORMIR
comentario_motivo: se você também seria eliminado no primeiro dia!
descricao: ...
hashtags: #ese #sono
enquete_story: ...
elenco:
  apresentador: pele=media cabelo=loiro/topete roupa=#d93a6a extra=gravata voz=-1

=== LONGO musica=tensao
## Título do capítulo
[quarto clima=noite cam=zoom trans=flash musica=alegre]
+voce x=50 t=1.5 expr=choque pose=cima nome=Você
+⏰ x=80 y=30 t=20 anim=treme brilho
!dia 1 | Parece fácil
N: Este é *você*. São 3{três} da manhã.
VOCE: NÃO pode ser!
[= cam=lento]
+voce expr=medo
~0.6
=== SHORT cronometro
=== STORY
=== CAPA
```

### Tom da voz (cabeçalho)
- `animo: 1` deixa todas as vozes mais joviais (mais variação e brilho); `0` é a narração sóbria padrão.
- `voz_narrador: voz=+2 ritmo=0.9` muda a altura (semitons) e a velocidade do narrador (`ritmo` menor = mais rápido).

### Cena `[fundo opções]`
`[= …]` repete a cena anterior (cenário, atores e objetos) e aplica só as mudanças.

- **fundo**: `rua parque quintal quarto cozinha sala escola escritorio hospital laboratorio academia
  cidade espaco corpo cerebro oceano praia deserto neve floresta vulcao caverna templo castelo
  fazenda tela palco cor ceu` — `cor=#hex` muda a cor base.
- **clima**: `noite escuro alerta dourado sonho frio por_do_sol nenhum`
- **cam**: `zoom afasta esq dir sobe treme lento foco:x,y,zoom` (sem nada, alterna zoom/afasta)
- **trans**: `flash onda zoom escuro` (sem nada, corte seco)
- **musica**: `alegre tensao epico calmo misterio silencio` (vale até mudar)
- **pausa=1.5**: duração mínima da cena

### Ator `+nome opções` · remover `-nome` · limpar tudo `-*`
Elenco pronto: `voce mae pai vovo vovo2 irma amigo amiga medico medica cientista professor chefe
vilao robo`.
Série "O Léo sem filtro": `leo` (protagonista), `theo` (o menino, sempre com o gato preto `🐈‍⬛`), `beto carla tia duda`.
Na série, **não** abrir o vídeo dizendo que o Léo é autista: entrar direto na situação. Todo vídeo trata de autismo, com ironia e sarcasmo fortes; o alvo é sempre o preconceito. Novos em `elenco:` com `pele=clara|media|morena|escura|cinza|verde`,
`cabelo=cor/tipo` (cores: castanho preto loiro ruivo grisalho branco azul rosa roxo; tipos: curto
longo coque rabo cacheado espetado topete calvo careca), `roupa=#hex`, `simbolo=⚡`,
`extra=oculos,bigode,barba,faixa,jaleco,gravata`, `chapeu=👑`, `altura=0.8`, `voz=+3` (semitons),
`ritmo=1.1`.

- `x=` 0–100 (horizontal) · `y=` altura acima do chão · `t=` tamanho (1 = normal, 1.5+ = close)
- **expr**: `neutro feliz riso choque medo raiva triste sono dorme esperto dor pensa`
- **pose**: `parado cima aponta aponta_e acena pensa corre anda deitado comemora medo cruza segura
  cai empurra treme senta`
- `ate=80` anda até x · `entra=esq|dir|baixo|cima|pop` · `mov=pula|treme|flutua|voa|gira|cresce|encolhe`
- `segura=🏆` (com `pose=segura`) · `chapeu=🎓` · `nome=Texto` (etiqueta) · `vira` · `atraso=fala2`

### Objeto `+😀 opções` ou texto `+"TEXTO" opções`
`x= y= t=` (y e t em % da tela) · `brilho` · `flip` · `novo` (permite repetir o mesmo emoji) ·
`atraso=1.2|fala2|fim` · `ate= ateY=`
**anim**: `flutua pulsa gira treme cai sobe voa voa_e cresce encolhe pula balanca dorme persegue
pisca some explode orbita`. Texto aceita `cor=#hex`.

### Interface (HUD)
| Linha | Efeito |
|---|---|
| `!dia 1 \| subtítulo \| ☀️` | cartão grande e depois selo fixo no canto (`!dia FASE 2 \| …` para outro rótulo; `!dia fim` remove) |
| `!regra 1 \| texto` | selo numerado no topo |
| `!contador RÓTULO \| 0 > 24 \| h` | número que sobe/desce |
| `!barra RÓTULO \| 100 > 30` | barra de porcentagem (verde → vermelha) |
| `!placa TÍTULO \| subtítulo y=10` | placa grande colorida |
| `!aviso texto \| 📢` | faixa de anúncio |
| `!botao E \| SEGURAR x=50 y=30` | botão de ação com anel de progresso |
| `!onom BONK! x=30 y=28 cor=#ff5a5a` | onomatopeia em estrela |
| `!etapa NOME` | etapa do cronômetro (seção com `cronometro`) |
| `!sfx nome em=fala2` | efeito avulso: `whoosh ding fanfarra brilho alerta conta bonk impacto pop carrega riser erro moeda` |

Qualquer item aceita `em=1.5`, `em=fala2` (no início da 2ª fala da cena) ou `em=fim`.

### Falas
- `N:` narrador · `NOME:` personagem do elenco (a boca mexe e a voz muda).
- `*palavra*` destaca em cor · `PALAVRA` em caixa alta fica amarela; se a frase termina em `!` vira
  **grito** (vermelho, maior, com impacto).
- `18{dezoito}` mostra "18" e fala "dezoito" · `Randy{Rêndi}` corrige pronúncia · use `_` para
  juntar várias palavras faladas: `1964{mil_novecentos_e_sessenta_e_quatro}`.
- `~0.8` pausa em segundos (sozinho na linha).
- Escreva números por extenso ou com `{}`; evite siglas e símbolos (%, R$) no texto falado.

### Conferência
`python3 motor/gerar.py roteiros/x.roteiro --folha` gera `saida/x/folha_*.jpg` com um quadro por
cena. Olhe todas antes de renderizar: enquadramento, objeto escondido atrás do HUD, placa cobrindo
rosto, emoji inexistente (aparece aviso "emoji sem arquivo").
