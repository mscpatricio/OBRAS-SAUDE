# Cálculo de gotejamento em 90 segundos (Short · concurso SESA)

Short vertical (1 min 26 s, 1080×1920) no molde dos Shorts do canal A Chave Mestra: título fixo no topo, painel de imagens e fragmentos no meio e legenda palavra por palavra. O apresentador é o avatar oficial do Prof. Patrício Almeida (`fonte/img/avatar.png`, extraído dos slides da Academia), sem etiqueta de nome no topo.

- Narração: Piper `pt_BR-faber-medium`. Trilha original alegre sintetizada (116 BPM). A boca do avatar abre e fecha com a fala (`fonte/img/av0..6.png`, gerados a partir do desenho original). Marca d’água: “by Dr. Patrício Almeida”.

## Roteiro (texto da legenda)

1. Cálculo de gotejamento cai muito em prova de enfermagem. Vai fazer a SESA? Decora comigo.
2. Primeiro, as equivalências. 1 mL tem 20 GOTAS ou 60 MICROGOTAS
3. Ou seja: 1 GOTA vale 3 MICROGOTAS
4. Tempo em horas? Macrogotas: volume, dividido pelo tempo × 3
5. Exemplo: 500 mL em 8 HORAS 8 × 3 24 500 ÷ por 24 21 gotas por minuto.
6. Microgotas é mais fácil ainda: volume dividido pelo tempo. 500 ÷ 8 63 microgotas por minuto.
7. E guarda essa: microgotas por minuto é igual a mililitros por hora. É o mesmo número da bomba de infusão: 63 mililitros por hora.
8. Agora a pegadinha: tempo em minutos. Aí a fórmula muda: volume × 20 dividido pelos minutos.
9. 100 mL em 30 MIN 100 × 20 2000 Dividido por 30 67 gotas por minuto.
10. Para microgotas em minutos, troca o 20 por 60
11. E arredonda sempre: não existe meia gota.
12. Teste rápido: 1000 mL em 12 HORAS 12 × 3 36 1000 ÷ 36 28 gotas por minuto.
13. Salva este vídeo e revisa antes da prova.

## Fórmulas usadas

| | Gotas/min | Microgotas/min |
|---|---|---|
| Tempo em horas | V ÷ (T × 3) | V ÷ T |
| Tempo em minutos | V × 20 ÷ T | V × 60 ÷ T |

1 mL = 20 gotas = 60 microgotas; microgotas/min = mL/h. Exemplos: 500 mL em 8 h → 21 gts/min e 63 mcgts/min; 100 mL em 30 min → 67 gts/min; 1000 mL em 12 h → 28 gts/min.

## Créditos

- Avatar e arte de capa: Academia Dr. Patrício Almeida (dos slides do autor).
- Foto de acesso venoso: “ICU IV 1”, Calleamanecer, CC BY-SA 3.0 (Wikimedia Commons).

## Como refazer

Em `fonte/`: baixar a voz em `vozes/`, depois `python3 voz.py && python3 build.py && python3 music.py`, `node render.js full 0 99999 fr` e juntar com ffmpeg (30 fps).
