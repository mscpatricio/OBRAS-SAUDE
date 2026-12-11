"""M2 — Motor de cálculo. Python puro, `Decimal`, sem IA, sem banco e sem rede.

Regras em docs/METODO.md.

    base.py                 número com origem, memória de cálculo, arredondamento, períodos
    planilha_in05.py        2.1  planilha de custos IN 05/2017
    repactuacao.py          2.2  repactuação por CCT
    dimensionamento_6x1.py  2.3  dimensionamento 6x1 → 5x2
    tributario.py           2.4  IBS/CBS
    reajuste.py             2.5  reajuste por índice
    desconto.py             2.6  desconto do que já foi pago (revisão)
    prazos.py               2.7  data-limite de protocolo e alertas
    estimativa_raiox.py     2.8  estimativa do Raio-X (três cenários, sempre rotulada ESTIMATIVA)
    honorarios.py           êxito, parcelas e comissões (financeiro)
    demonstracao.py         caso fictício: `python -m app.motor.demonstracao`

A versão abaixo é gravada com cada cálculo (`calculos.versao_motor`): mude-a sempre que uma
regra de cálculo mudar, para que um dossiê antigo possa ser reproduzido.
"""

VERSAO_MOTOR = "0.4.0"
