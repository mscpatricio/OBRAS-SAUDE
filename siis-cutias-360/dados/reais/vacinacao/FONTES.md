# Vacinação (PNI) – Cutias (AP)

- **Fonte:** Sistema de Informação do Programa Nacional de Imunizações (SI-PNI/CGPNI/DEIDT/SVS/MS), via DATASUS TabNet (TabnetBD).
- **Cobertura vacinal:** formulário https://tabnet.datasus.gov.br/cgi/dhdat.exe?bd_pni/cpnibr.def → POST https://tabnet.datasus.gov.br/cgi/webtabx.exe?bd_pni/cpnibr.def
  - `Linha=Ano`, `Coluna=--Não-Ativa--`, `Incremento` = BCG, Hepatite B idade ≤30 dias, Rotavírus Humano, Meningococo C, Hepatite B, Penta, Pneumocócica, Poliomielite, Febre Amarela, Tríplice Viral D1, Tríplice Viral D2, Hepatite A, DTP REF (4 e 6 anos)
  - `PAno` = 2015…2022, `SMunicípio=160021 CUTIAS|160021|6`, `nomedef=bd_pni/cpnibr.def`. O corpo exato está em `raw_cobertura_ano_imuno.params.txt`. O HTML bruto inclui o SQL usado pelo TabNet.
- **Doses aplicadas:** formulário https://tabnet.datasus.gov.br/cgi/dhdat.exe?bd_pni/dpnibr.def → POST webtabx.exe?bd_pni/dpnibr.def, com `Linha=Imunobiológicos`, `Coluna=Ano`, `Incremento=Doses_aplicadas`, `PAno` 2015–2022.
- **Data de extração:** 2026-12-17.

| Arquivo limpo | Bruto |
|---|---|
| cobertura_vacinal_por_imunobiologico.csv (%) | raw_cobertura_ano_imuno.* |
| doses_aplicadas_por_imunobiologico.csv | raw_doses_imuno_ano.* |

## Ressalvas
- **O TabNet PNI só vai até 2022.** Nota: "Os dados a partir de 2023 encontram-se disponíveis nos painéis de COBERTURA VACINAL" (https://infoms.saude.gov.br/extensions/SEIDIGI_DEMAS_VACINACAO_CALENDARIO_NACIONAL_MENU_COBERTURA/SEIDIGI_DEMAS_VACINACAO_CALENDARIO_NACIONAL_MENU_COBERTURA.html). É um painel Qlik interativo, sem exportação programática simples, e **não foi extraído**. Última atualização do TabNet: maio de 2023.
- Coberturas acima de 100% (ex.: 2016) acontecem em municípios pequenos por causa do denominador (nascidos vivos/estimativa) e de doses aplicadas em não residentes. Nota do TabNet: "Não considerar … a coluna e linha com o TOTAL". A linha Total foi excluída dos CSVs limpos.
- A partir de 2020 o SI-PNI passou por mudanças de sistema (registro nominal, e-SUS APS), e a queda de 2020 e 2022 pode refletir em parte subregistro.
