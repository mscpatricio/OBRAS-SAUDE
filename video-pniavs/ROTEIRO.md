# PNIAVS — vídeo narrado da política pública

Vídeo explicativo (16:9, 1920×1080, ~4min45s) do Projeto de Lei que institui a
**Política Nacional de Inteligência Aplicada à Vigilância em Saúde (PNIAVS)**.
Todo o conteúdo vem do texto do projeto e da sua justificação.

- Arquivo final: `pniavs-politica-publica.mp4`
- Narração: Piper `pt_BR-faber-medium` (mesma cadeia de efeitos do vídeo da Escada de Jacó)
- Sem avatar e sem marca d'água (pedido para este vídeo)

## Roteiro (narração)

**1. O problema.** O Brasil tem uma das vigilâncias em saúde mais estruturadas do mundo. Mas ainda transforma dados em decisão com atraso. Fichas de notificação preenchidas em papel, em comunidades ribeirinhas, podem levar dias até serem digitadas. Surtos costumam ser reconhecidos quando já se espalharam. E boletins epidemiológicos ainda consomem semanas de tabulação manual.

**2. Os dados.** Ao mesmo tempo, nunca houve tanto dado disponível. Em março de 2026, a Rede Nacional de Dados em Saúde reunia mais de 4,4 bilhões de registros. Só de imunobiológicos, como as vacinas, 1,6 bilhão. A matéria-prima para uma vigilância preditiva já existe. Falta uma política que oriente o seu uso.

**3. A proposta.** É o que propõe o projeto de lei do deputado Dorinaldo Malafaia, do PDT do Amapá: a Política Nacional de Inteligência Aplicada à Vigilância em Saúde. Dentro do SUS, ela une epidemiologia, ciência de dados e inteligência artificial, para detectar, analisar, prever, comunicar e responder mais rápido.

**4. Sete eixos.** Na prática, a política se organiza em sete eixos. Um: integrar os sistemas de informação entre si e com a Rede Nacional de Dados em Saúde. Dois: a notificação digital assistida. A foto da ficha de papel vira registro, mesmo sem internet, e sempre conferida por um profissional de saúde. Três: prever e alertar cedo, com limiares epidemiológicos definidos e publicados. Quatro: monitorar os indicadores e apoiar o planejamento do SUS. Cinco: apoio ao diagnóstico por inteligência artificial, como a leitura de lâminas por imagem, sempre como complemento ao exame de um profissional habilitado. Seis: transparência, com painéis e boletins públicos, e comunicação de risco, inclusive contra a desinformação sobre vacinas. Sete: formação de profissionais, pesquisa e inovação.

**5. Malária.** As prioridades começam pela malária e pelas doenças endêmicas da Amazônia Legal. Em 2025, o Brasil registrou o menor número de casos de malária desde 1979. A meta, agora, é eliminar a doença até 2035. Nessa fase, cada caso importa: é preciso notificar no mesmo dia e identificar os focos antes que cresçam.

**6. Vacinas e demais prioridades.** Na vacinação, dados preliminares indicam que, em 2025, só a BCG e a vacina contra a hepatite B ao nascer atingiram a meta de 95%. Saber onde estão as crianças não vacinadas é condição para a busca ativa. Também são prioridade as arboviroses, as emergências em saúde pública, a saúde dos povos indígenas, os acidentes de transporte, as violências e os eventos climáticos extremos.

**7. Supervisão humana.** E a inteligência artificial tem limites claros. Nenhuma notificação, nenhum diagnóstico e nenhuma decisão que afete direitos individuais será definida exclusivamente por um sistema automatizado. A supervisão humana é obrigatória.

**8. Classificação de risco.** As soluções são classificadas por grau de risco: baixo, médio ou alto. As de médio e alto risco só entram em rotina depois de validação técnica independente e de avaliação de impacto algorítmico.

**9. Dados e vedações.** Os dados seguem a Lei Geral de Proteção de Dados e ficam sob governança do poder público. E é proibido o uso para fins comerciais, punitivos ou discriminatórios e para vigiar indivíduos fora da finalidade sanitária.

**10. Governança.** A execução é descentralizada, pactuada entre União, estados e municípios. Os conselhos de saúde acompanham. Um relatório anual vai ao Congresso Nacional e ao Conselho Nacional de Saúde. E, a cada quatro anos, há uma avaliação independente. O projeto não cria órgãos, cargos nem despesas obrigatórias. E o financiamento segue critérios de equidade: prioridade para quem tem mais doença e menos estrutura.

**11. Na prática.** E não é teoria. No Amapá, soluções já em uso leem fichas de papel por foto, com conferência humana obrigatória, integram os dados da malária aos sistemas estaduais e geram boletins automaticamente.

**12. Fecho.** Dados que já existem. Decisões que chegam a tempo. Política Nacional de Inteligência Aplicada à Vigilância em Saúde.

## Como refazer

```bash
cd fonte
pip install piper-tts            # voz; modelo: rhasspy/piper-voices (pt/pt_BR/faber/medium)
PIPER_MODEL=/caminho/pt_BR-faber-medium.onnx python3 voz.py   # narração + tl.json
python3 music.py                 # trilha
./render_tudo.sh                 # quadros (Playwright) + MP4 final
```

O texto narrado e as legendas ficam em `fonte/voz.py`; as cenas, em `fonte/video.html`.
