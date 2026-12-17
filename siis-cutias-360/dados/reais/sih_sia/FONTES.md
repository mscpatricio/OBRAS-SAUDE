# SIH/SUS e SIA/SUS – Cutias (AP)

Data de extração: 2026-12-17. O corpo POST exato está em cada `raw_*.params.txt`.

## SIH – Internações hospitalares de **residentes** em Cutias
- Formulário: https://tabnet.datasus.gov.br/cgi/deftohtm.exe?sih/cnv/nrap.def ("Morbidade Hospitalar do SUS – por local de residência – Amapá"). POST: https://tabnet.datasus.gov.br/cgi/tabcgi.exe?sih/cnv/nrap.def
- `SMunicípio=6` (160021 CUTIAS), `Arquivos` = nrap1501.dbf … nrap2610.dbf (jan/2015 a out/2026, mês de processamento), `formato=prn`.

| Arquivo limpo | Linha × Coluna / Incremento | Bruto |
|---|---|---|
| sih_internacoes_por_capitulo_cid10.csv | Capítulo_CID-10 × Ano_processamento / Internações | raw_sih_internacoes_capcid_anoproc.* |
| sih_internacoes_valor_permanencia_obitos.csv | Ano_processamento / Internações, Valor_total (R$), Dias_permanência, Óbitos | raw_sih_internacoes_valor_anoproc.* |
| sih_internacoes_por_lista_morbidade_cid10.csv | Lista_Morb__CID-10 × Ano_processamento / Internações | raw_sih_internacoes_listamorb_anoproc.* |

## SIA – Produção ambulatorial de **estabelecimentos localizados** em Cutias
- Formulário: https://tabnet.datasus.gov.br/cgi/deftohtm.exe?sia/cnv/qaap.def ("Produção Ambulatorial do SUS – Amapá – por local de atendimento"). POST: tabcgi.exe?sia/cnv/qaap.def
- `SMunicípio=6`, `Arquivos` = qaap1501 … qaap2609 (jan/2015 a set/2026).

| Arquivo limpo | Linha × Coluna / Incremento | Bruto |
|---|---|---|
| sia_producao_ambulatorial_qtd_valor.csv | Ano_processamento / Qtd.aprovada, Valor_aprovado (R$) | raw_sia_producao_anoproc.* |
| sia_qtd_aprovada_por_grupo_procedimento.csv | Grupo_procedimento × Ano_processamento / Qtd.aprovada | raw_sia_qtd_grupoproc_anoproc.* |

## Ressalvas
- O ano usado é o de **processamento**, não o de internação. 2026 vai até out (SIH) ou set (SIA). "Dados referentes aos últimos seis meses, sujeitos a atualização."
- **ICSAP (condições sensíveis à atenção primária): não calculado.** Não há variável ICSAP pronta no TabNet. Seria preciso aplicar a lista oficial (Portaria SAS 221/2008) a CID de 3/4 dígitos via microdados RD. A tabela por Lista de Morbidade permite aproximação parcial (ex.: diabetes, hipertensão, gastroenterites).
- SIA: **não há registros de 2018 a 2020** para estabelecimentos de Cutias. Isso é ausência de dados no TabNet, não produção zero. Provável falta de envio do BPA ou mudança de registro. O "Valor aprovado" é praticamente 0, porque a atenção primária é financiada por transferência fixa e não por produção. A maior parte da produção de APS fica no SISAB/e-SUS APS, não no SIA.
- Ano 2015 no SIH: 88 internações, sendo 60 por gravidez/parto/puerpério. O padrão se repete em todos os anos (o capítulo XV responde por cerca de 50%).
