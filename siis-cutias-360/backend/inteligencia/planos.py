"""Acompanhamento dos planos de ação: depois do plano, o indicador melhorou?

Regra (roteiro: "o sistema acompanha o indicador depois e marca funcionou / não funcionou"):
- sem período novo do indicador desde o início do plano -> "aguardando dado novo";
- período novo e melhora no sentido do indicador (polaridade da ficha) -> "funcionou";
- período novo sem melhora: "não funcionou" se o prazo venceu ou o plano foi concluído; senão "ainda sem melhora".
Melhorar depois do plano não prova que foi só por causa dele; o texto diz isso.
"""
from __future__ import annotations

from inteligencia import indicadores as I


def _chave_periodo(p: str) -> str:
    return str(p)


def verificar(plano: dict, hoje: str) -> dict | None:
    cod = plano.get("indicador_codigo")
    if not cod or cod not in I.fichas() or plano.get("valor_inicial") is None:
        return None
    ind = I.calcular(cod)
    atual = ind.get("atual") or {}
    v, per = atual.get("valor"), atual.get("periodo")
    if not isinstance(v, (int, float)):
        return None
    base = {"indicador": ind["nome"], "unidade": ind.get("unidade"), "polaridade": ind["polaridade"],
            "periodo_inicial": plano.get("periodo_inicial"), "valor_inicial": plano["valor_inicial"], "periodo_atual": per, "valor_atual": v}
    if plano.get("periodo_inicial") and _chave_periodo(per) <= _chave_periodo(plano["periodo_inicial"]):
        return {**base, "resultado": "aguardando dado novo",
                "texto": f"O indicador ainda não teve período novo desde o início do plano (último: {per})."}
    delta = v - plano["valor_inicial"]
    pol = ind["polaridade"]
    if pol not in ("maior_melhor", "menor_melhor"):
        return {**base, "resultado": "sem critério", "texto": "Este indicador não tem sentido de melhora definido (faixa)."}
    melhorou = delta > 0 if pol == "maior_melhor" else delta < 0
    terminou = plano.get("situacao") == "concluído" or plano.get("prazo", "9999") < hoje
    if melhorou:
        res, txt = "funcionou", "O indicador melhorou depois do plano. Isso não prova que foi só por causa dele, mas é o sinal esperado."
    elif terminou:
        res, txt = "não funcionou", "O prazo acabou e o indicador não melhorou. Vale rever a ação ou a causa do problema."
    else:
        res, txt = "ainda sem melhora", "Ainda dentro do prazo; o indicador não melhorou até agora."
    return {**base, "resultado": res, "variacao": round(delta, 2), "texto": txt}
