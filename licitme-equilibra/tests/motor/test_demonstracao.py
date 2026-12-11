"""A demonstração do motor roda e mostra os números do caso 1 da seção 7 com as origens."""

from decimal import ROUND_DOWN, Decimal, getcontext, localcontext

from app.motor import VERSAO_MOTOR
from app.motor.base import conferir_memoria
from app.motor.demonstracao import main, relatorio, repactuacao_exemplo


def test_demonstracao_imprime_resultado_e_memoria(capsys):
    main()
    saida = capsys.readouterr().out
    assert f"motor de cálculo {VERSAO_MOTOR}" in saida
    assert "CASO FICTÍCIO" in saida
    assert "R$ 3.043,20" in saida and "R$ 36.518,40" in saida and "R$ 9.129,60" in saida
    assert "1.600,00 →   1.720,00   alterado_pela_cct" in saida
    assert "[DEPOIS:P01/1.A] Salário-base = R$ 1.720,00" in saida
    assert "cct-2026.pdf, p. 4, campo “piso do servente (cláusula 3ª)”" in saida
    assert "premissa do analista: aditivo previsto para 01/04/2026" in saida
    assert saida.strip() == relatorio()
    conferir_memoria(repactuacao_exemplo().memoria)


def test_resultado_nao_depende_da_configuracao_decimal_do_processo():
    esperado = repactuacao_exemplo()
    with localcontext() as contexto:
        contexto.prec = 6  # um processo mal configurado truncaria 4.271,50 para 4.271,5
        contexto.rounding = ROUND_DOWN
        assert Decimal(1) / Decimal(3) == Decimal("0.333333")
        obtido = repactuacao_exemplo()
        assert getcontext().prec == 6  # o motor não mexe na configuração de quem o chamou
    assert obtido.acrescimo_mensal == esperado.acrescimo_mensal == Decimal("3043.20")
    assert obtido.memoria == esperado.memoria
    with localcontext() as contexto:
        contexto.prec = 6
        # Os valores de exibição também não dependem do contexto de quem lê o resultado.
        assert [linha.exibido for linha in obtido.memoria] == [linha.exibido for linha in esperado.memoria]
