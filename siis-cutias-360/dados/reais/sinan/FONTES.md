# SINAN – Agravos de notificação, residentes em Cutias (AP)

- **Fonte:** Ministério da Saúde/SVSA – Sistema de Informação de Agravos de Notificação (Sinan Net/Online), via DATASUS TabNet.
- **Data de extração:** 2026-12-17.
- **Padrão:** GET do formulário `https://tabnet.datasus.gov.br/cgi/deftohtm.exe?sinannet/cnv/<def>`, depois POST em `https://tabnet.datasus.gov.br/cgi/tabcgi.exe?sinannet/cnv/<def>` com `SMunicípio_de_residência=<código da opção "160021 CUTIAS">`, todos os `Arquivos` de 2015 em diante, `formato=prn`. O corpo POST exato está em cada `raw_*.params.txt`.

| Arquivo limpo | .def | Linha × Coluna / Incremento | Bruto |
|---|---|---|---|
| dengue_casos_provaveis_por_classificacao.csv | denguebap.def (AP, 2014+) | Ano_1º_Sintoma(s) × Class._Final / Casos_Prováveis | raw_dengue_ano_classfinal.* |
| dengue_casos_provaveis_por_mes_inicio_sintomas.csv | denguebap.def | Ano_1º_Sintoma(s) × Mês_1º_Sintoma(s) / Casos_Prováveis | raw_dengue_ano_mes.* |
| chikungunya_notificacoes_por_classificacao.csv | chikunbr.def | Ano_1º_Sintoma(s) × Classificação / Todos_os_casos | raw_chikungunya_ano_classif.* |
| zika_notificacoes.csv | zikabr.def | Ano_1º_Sintoma(s) / Todos os casos (notificações, inclui descartados) | raw_zika_ano.* |
| tuberculose_casos_por_tipo_entrada.csv | tubercap.def | Ano_Diagnóstico × Tipo_de_entrada / Casos_confirmados | raw_tuberculose_ano_tipoentrada.* |
| hanseniase_casos_por_ano_diagnostico.csv | hanswap.def (Acompanhamento) | Ano_Diagnóstico / Frequência | raw_hanseniase_ano.* |
| violencia_interpessoal_autoprovocada_notificacoes_por_sexo.csv | violeap.def | Ano_da_Notific × Sexo / Freqüência | raw_violencia_ano_sexo.* |
| acidentes_animais_peconhentos_por_tipo.csv | animaisap.def | Ano_acidente × Tipo_de_Acidente / Notificações | raw_animais_peconhentos_ano_tipo.* |
| sifilis_em_gestante_casos.csv | sifilisgestantebr.def | Ano_de_Diagnóstico / Casos_confirmados | raw_sifilis_gestante_ano.* |
| sifilis_congenita_casos.csv | sifilisbr.def | Ano_Diagnóstico / Casos_confirmados | raw_sifilis_congenita_ano.* |

## Ressalvas
- Os dados de anos recentes são sujeitos a revisão (notificação com atraso e encerramento de casos). Sífilis: "dados de 2007 a junho de 2025 atualizados em 30/06/2025". Violência: arquivos até 2025. Tuberculose: a nota cita diagnóstico "até 2024", mas o .def contém arquivos até 2026.
- "Períodos disponíveis" no TabNet são anos de notificação. Selecionamos os arquivos de 2015 em diante, então casos com ano de diagnóstico/sintoma 2015 notificados em 2014 podem estar sub-representados.
- Dengue "casos prováveis" = todas as notificações exceto descartados. Chikungunya e zika usam "todos os casos" (inclui descartados). Ver a coluna de classificação.
- Anos sem registro foram preenchidos com 0 nos CSVs limpos. Na dengue mensal, os meses de 2026 ainda não fechados também aparecem como 0.
- **AIDS / HIV: não obtido.** O .def `sinannet/cnv/aidsbr.def` não existe no TabNet ("Arquivo DEF não encontrado"). Os dados de HIV/aids estão no painel de indicadores do DCCI, que não foi extraído.
- Hanseníase: o .def é a base de "Acompanhamento" (frequência por ano de diagnóstico). Para indicadores oficiais, o MS recomenda o Caderno de Análise.
- Malária não aparece aqui: na Amazônia Legal ela é notificada no Sivep-Malária, não no Sinan. Ver ../malaria/.
