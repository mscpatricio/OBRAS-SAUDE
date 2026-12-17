"""Textos automáticos. Padrão: TEMPLATE (funciona sem internet e sem IA paga – regra 8).
Se IA_PROVEDOR=anthropic e IA_CHAVE estiver no .env, um modelo de linguagem apenas MELHORA a
redação, recebendo SÓ números agregados (nunca nome, CPF, CNS ou endereço – regra 6).
Todo uso grava governanca_log_ia. Todo texto sai como RASCUNHO para revisão humana (regra 7)."""
from __future__ import annotations

import json
import urllib.request
from datetime import datetime

from app import config, db


def resumo_semana(alertas: list[dict], indicadores: dict[str, dict]) -> dict:
    alta = [a for a in alertas if a["prioridade"] == 1]
    linhas = [f"Esta semana o SIIS acompanha {len(alertas)} alertas, {len(alta)} de prioridade alta."]
    for a in alta:
        linhas.append(f"• {a['titulo']}.")
    cob = indicadores.get("APS_COBERTURA")
    if cob:
        linhas.append(f"A cobertura da Atenção Primária está em {int(cob['atual']['valor'])}% (competência {cob['atual']['periodo']}).")
    cof = indicadores.get("COFIN_QUALIDADE")
    if cof:
        linhas.append(f"No cofinanciamento federal, a classificação de qualidade da última parcela é “{cof['atual']['valor'].capitalize()}”.")
    linhas.append("Prioridade sugerida: resolver primeiro os itens de prestação de contas e aplicação mínima, que têm prazo legal.")
    return {"texto": "\n".join(linhas), "modo": "template", "situacao": "rascunho – revisar antes de divulgar",
            "fontes": sorted({f["orgao"] for a in alertas for f in a["recomendacao"]["fontes"]})}


def melhorar_redacao(texto_base: str, usuario: str, finalidade: str) -> dict:
    """Opcional. Só é chamado se houver chave; envia apenas o texto agregado."""
    if config.IA_PROVEDOR != "anthropic" or not config.IA_CHAVE or not config.IA_MODELO:
        return {"texto": texto_base, "modo": "template"}
    corpo = {"model": config.IA_MODELO, "max_tokens": 800,
             "messages": [{"role": "user", "content": "Reescreva em português claro, para um gestor municipal de saúde, sem inventar números:\n\n" + texto_base}]}
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=json.dumps(corpo).encode(),
                                 headers={"x-api-key": config.IA_CHAVE, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    con = db.conectar()
    try:
        con.execute("INSERT INTO governanca_log_ia (quando,usuario,provedor,finalidade,dados_enviados) VALUES (?,?,?,?,?)",
                    (datetime.now().isoformat(timespec="seconds"), usuario, "anthropic", finalidade, texto_base[:2000]))
        con.commit()
        with urllib.request.urlopen(req, timeout=30) as r:
            out = json.loads(r.read())
        return {"texto": out["content"][0]["text"], "modo": "ia"}
    except Exception:
        return {"texto": texto_base, "modo": "template (IA indisponível)"}
    finally:
        con.close()
