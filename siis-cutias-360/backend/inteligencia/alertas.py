"""Motor de Inteligência Integrada – cruzamentos → alertas → recomendações.
Cada cruzamento é um YAML em parametros/cruzamentos/. O motor só executa os que têm TODOS
os módulos exigidos ativos (Parte D, regra 3). Cada alerta traz uma recomendação padronizada:
situação · o que acontece se nada for feito · opções (custo, prazo, efeito) · recomendada · fontes."""
from __future__ import annotations

from datetime import date

import yaml

from app import config, db
from etl import reais as R
from . import indicadores as I
from . import previsao as P

PASTA = config.PARAMETROS / "cruzamentos"
HOJE = date.fromisoformat(config.DATA_REFERENCIA)


def _fmt(v, casas=0):
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _rec(situacao, se_nada, opcoes, recomendada, fontes):
    return {"situacao": situacao, "se_nada_for_feito": se_nada, "opcoes": opcoes, "recomendada": recomendada, "fontes": fontes}


def _op(titulo, custo, prazo, efeito):
    return {"titulo": titulo, "custo": custo, "prazo": prazo, "efeito": efeito}


# ------------------------------------------------------------------ regras
def r_prestacao_contas(cfg, con):
    v = I.instrumentos_vencidos()
    if not v:
        return None
    nomes = [f"{x['instrumento']} {x['exercicio']} ({x['situacao'].lower()})" for x in v]
    return {"titulo": f"{len(v)} relatórios de prestação de contas com prazo vencido",
            "descricao": "No DigiSUS Gestor: " + "; ".join(nomes) + ".",
            "territorio": "Município", "real": True,
            "recomendacao": _rec(
                "O município tem RDQA e RAG vencidos ou reprovados no DigiSUS Gestor.",
                "Risco de apontamento do Tribunal de Contas e do Ministério Público, restrições em transferências e desgaste com o Conselho Municipal de Saúde.",
                [_op("Força-tarefa de 30 dias para lançar os RDQA de 2026 e refazer o RAG 2025", "Horas da equipe de planejamento", "30 dias", "Zera o passivo mais recente"),
                 _op("Usar as minutas automáticas do SIIS como base dos relatórios", "Sem custo adicional", "7 dias para a primeira minuta", "Reduz o tempo de redação; números já com fonte"),
                 _op("Pactuar cronograma com o Conselho e apresentar em plenária", "Sem custo", "Próxima reunião do CMS", "Transparência e acompanhamento do passivo")],
                1, [I.calcular("PLAN_PENDENTES")["fonte"]])}


def r_aplicacao_saude(cfg, con):
    p = P.aplicacao_saude()
    if not p or p["projecao"] >= 15 + cfg["parametros"]["margem_pp"]:
        return None
    return {"titulo": f"Aplicação em saúde de {p['ano']} pode fechar abaixo de 15%",
            "descricao": (f"Até o 5º bimestre o município aplicou {_fmt(p['acumulado_5bim'], 2)}%. Em {p['anos_queda']} dos {p['anos_usados']} anos com os dois bimestres publicados, "
                          f"o percentual caiu no fechamento. Se o padrão se repetir, {p['ano']} fecha entre {_fmt(p['min'], 1)}% e {_fmt(p['max'], 1)}% "
                          f"(projeção central {_fmt(p['projecao'], 1)}%)."),
            "territorio": "Município", "real": True, "previsao": p,
            "recomendacao": _rec(
                "Margem muito estreita sobre o mínimo constitucional de 15% (LC 141/2012).",
                "Descumprimento do mínimo: sanções da LC 141/2012, condicionamento de transferências e parecer contrário nas contas.",
                [_op("Revisar com a contabilidade o empenho e a liquidação de despesas de saúde até 31/12", "Sem custo novo", "Até 31/12", "Garante que a despesa já feita seja computada"),
                 _op("Antecipar despesas planejadas de 2027 com recursos próprios (ex.: medicamentos)", "Recurso próprio já previsto", "Até 31/12", "Sobe o percentual do ano"),
                 _op("Apenas acompanhar o fechamento no SIOPS", "Nenhum", "Fevereiro/2027", "Não reduz o risco")],
                0, [p["fonte"]])}


def r_vacina(cfg, con):
    vac = [I.calcular(c) for c in ("VAC_PENTA", "VAC_POLIO", "VAC_BCG", "VAC_TRIPLICE")]
    abaixo = [v for v in vac if v["semaforo"] == "vermelho"]
    if not abaixo:
        return None
    atrasos = db.linhas(con, """SELECT m.nome microarea, COUNT(DISTINCT v.cidadao_id) criancas FROM demo_vacina_crianca v
        JOIN demo_cidadao c ON c.id=v.cidadao_id JOIN demo_microarea m ON m.id=c.microarea_id
        WHERE v.data_aplicada IS NULL GROUP BY m.nome ORDER BY criancas DESC LIMIT 3""")
    acs = R.cobertura_acs()[-1]
    if acs["cobertura"] is not None and acs["cobertura"] >= 95:
        frase_acs = (f"A cobertura de ACS é de {_fmt(acs['cobertura'], 0)}% em {_mes_ano(acs['competencia'])}, "
                     "então o problema não é falta de agente: é busca ativa e registro. ")
    else:
        frase_acs = f"A cobertura de ACS é de {_fmt(acs['cobertura'] or 0, 0)}% em {_mes_ano(acs['competencia'])}. "
    txt = "; ".join(f"{v['nome'].split('– ')[-1]} {_fmt(v['atual']['valor'], 0)}%" for v in abaixo)
    return {"titulo": "Coberturas vacinais muito abaixo da meta",
            "descricao": (f"Último ano publicado ({abaixo[0]['atual']['periodo']}): {txt}. Meta do PNI: " + _metas_vacina(vac) + ". "
                          + frase_acs +"Na demonstração, as microáreas com mais crianças atrasadas são: " + ", ".join(f"{a['microarea']} ({a['criancas']})" for a in atrasos) + "."),
            "territorio": "Microáreas ribeirinhas (demonstração)", "real": True, "tem_demo": True,
            "recomendacao": _rec(
                "Queda forte das coberturas entre 2021 e 2022; dados de 2023+ só no painel do Ministério.",
                "Risco de reintrodução de doenças imunopreveníveis (sarampo, pólio) e perda no indicador de vacinação do cofinanciamento.",
                [_op("Lista nominal de faltosos por microárea para busca ativa dos ACS", "Sem custo adicional", "Imediato", "Recupera doses atrasadas em 30–60 dias"),
                 _op("Vacinação extramuros nas comunidades ribeirinhas (barco)", "Combustível e diárias", "30 dias", "Alcança quem não chega à UBS"),
                 _op("Auditoria de registro: doses aplicadas que não chegaram ao SI-PNI", "Horas da equipe", "15 dias", "Corrige subnotificação")],
                0, [vac[0]["fonte"]])}


def r_prenatal(cfg, con):
    pn = I.calcular("PREV_PRENATAL")
    nv = I.calcular("NV_7CONS")
    ad = I.calcular("NV_MAE_ADOLESC")
    sem_cons = db.valor(con, "SELECT COUNT(*) FROM demo_gestante WHERE consultas=0 OR ultima_consulta < ?",
                        ((HOJE.toordinal() and date.fromordinal(HOJE.toordinal() - 30)).isoformat(),))
    return {"titulo": "Pré-natal abaixo do esperado e gravidez na adolescência alta",
            "descricao": (f"SISAB ({pn['atual']['periodo']}): {_fmt(pn['atual']['valor'])}% das gestantes com 6+ consultas e início até a 12ª semana "
                          f"(meta publicada {_fmt(pn['meta']['valor'])}%). SINASC {nv['atual']['periodo']}: {_fmt(nv['atual']['valor'], 1)}% dos bebês com 7+ consultas; "
                          f"{_fmt(ad['atual']['valor'], 1)}% de mães adolescentes. Na demonstração, {sem_cons} gestantes estão sem consulta há mais de 30 dias."),
            "territorio": "Município", "real": True, "tem_demo": True,
            "recomendacao": _rec(
                "Captação tardia e acompanhamento irregular das gestantes.",
                "Mais complicações na gravidez e no parto e perda no componente de qualidade do cofinanciamento.",
                [_op("Busca ativa semanal das gestantes sem consulta há 30+ dias (lista nominal)", "Sem custo", "Imediato", "Regulariza o acompanhamento"),
                 _op("Teste rápido de gravidez na visita do ACS para captação até a 12ª semana", "Testes rápidos (baixo custo)", "30 dias", "Antecipa a 1ª consulta"),
                 _op("Ação com escolas e assistência social sobre gravidez na adolescência", "Articulação intersetorial", "Semestre letivo", "Efeito de médio prazo")],
                0, [pn["fonte"], nv["fonte"]])}


def r_cronicos(cfg, con):
    h, d = I.calcular("PREV_HIPERTENSAO"), I.calcular("PREV_DIABETES")
    pend = db.valor(con, "SELECT COUNT(*) FROM demo_cronico WHERE (condicao='Hipertensão' AND ultima_pa IS NULL) OR (condicao='Diabetes' AND ultima_hba1c IS NULL)")
    return {"titulo": "Hipertensos e diabéticos quase sem acompanhamento registrado",
            "descricao": (f"SISAB {h['atual']['periodo']}: hipertensos com PA aferida {_fmt(h['atual']['valor'])}% e diabéticos com hemoglobina glicada "
                          f"{_fmt(d['atual']['valor'])}% ({_metas(h, d)}). Na demonstração, {pend} pessoas com HAS/DM sem o registro do semestre."),
            "territorio": "Município", "real": True, "tem_demo": True,
            "recomendacao": _rec(
                "Baixo registro do acompanhamento de doenças crônicas.",
                "Mais AVC, infarto e amputações; perda nos indicadores de qualidade.",
                [_op("Dia do hipertenso/diabético mensal por microárea com aferição e solicitação de HbA1c", "Insumos de laboratório", "30 dias", "Melhora o indicador em 1 quadrimestre"),
                 _op("Revisar o registro no PEC (CIAP/CID e aferição no campo correto)", "Sem custo", "15 dias", "Corrige subregistro"),
                 _op("Estratificação de risco e prioridade para os de maior pontuação", "Sem custo", "30 dias", "Foco em quem tem mais risco")],
                0, [h["fonte"]])}


def r_cadastro(cfg, con):
    c = I.calcular("APS_CADASTRO_POP")
    if c["semaforo"] == "verde":
        return None
    return {"titulo": "Cadastros na APS acima da população: provável duplicidade",
            "descricao": (f"{_fmt(c['atual']['numerador'])} cadastros ({c['atual']['periodo']}) para {_fmt(c['atual']['denominador'])} habitantes "
                          f"({_fmt(c['atual']['valor'], 1)}%). O índice mestre do cidadão do SIIS encontra e liga registros duplicados."),
            "territorio": "Município", "real": True,
            "recomendacao": _rec("Cadastro inflado distorce todos os indicadores por pessoa.",
                                 "Indicadores de qualidade calculados sobre denominador errado; risco em auditoria do cadastro.",
                                 [_op("Rodar o índice mestre do SIIS sobre o banco do PEC e revisar os pares duvidosos", "Sem custo", "15 dias após acesso ao PEC", "Cadastro limpo e confiável"),
                                  _op("Mutirão de atualização cadastral pelos ACS", "Horas dos ACS", "60 dias", "Atualiza endereços e mudanças")],
                                 0, [c["fonte"]])}


def r_compras_preco(cfg, con):
    c = I.calcular("COMPRAS_ACIMA_REF")
    if not c["atual"]["valor"]:
        return None
    itens = c["detalhe"]
    return {"titulo": f"{len(itens)} itens comprados bem acima da referência nacional",
            "descricao": "PE 10/2026 (equipamentos de UBS): " + "; ".join(f"{i['item']} R$ {_fmt(i['preco_pago'], 2)} × mediana R$ {_fmt(i['referencia'], 2)} (+{_fmt(i['diferenca_pct'])}%)" for i in itens)
                         + ". Indício para análise: a especificação pode explicar parte da diferença.",
            "territorio": "Município", "real": True,
            "recomendacao": _rec("Preço homologado acima da mediana de compras públicas do mesmo item.",
                                 "Gasto maior que o necessário em compras futuras e questionamento dos órgãos de controle.",
                                 [_op("Conferir especificação e pesquisa de preços do processo", "Sem custo", "15 dias", "Esclarece se a diferença se justifica"),
                                  _op("Usar a mediana do Compras.gov.br como teto nas próximas pesquisas de preço", "Sem custo", "Próximo processo", "Evita a repetição")],
                                 0, [c["fonte"]])}


def r_pncp(cfg, con):
    return {"titulo": "Nenhum contrato da Prefeitura ou do Fundo de Saúde publicado no PNCP",
            "descricao": "A API pública do PNCP não retorna contratos (2023–2026) para os CNPJs da Prefeitura e do Fundo Municipal de Saúde; o FMS não tem nenhuma publicação.",
            "territorio": "Município", "real": True,
            "recomendacao": _rec("Contratos assinados devem ser divulgados no Portal Nacional de Contratações Públicas (Lei 14.133/2021).",
                                 "Apontamento de órgãos de controle e baixa transparência para o cidadão.",
                                 [_op("Publicar os contratos vigentes no PNCP pela plataforma usada nas licitações", "Sem custo", "30 dias", "Regulariza a transparência"),
                                  _op("Cadastrar o FMS como órgão no PNCP para as próximas compras da saúde", "Sem custo", "15 dias", "Separa as compras da saúde")],
                                 0, [I.calcular("COMPRAS_CONTRATOS_PNCP")["fonte"]])}


def r_peconhentos_soro(cfg, con):
    t = I.calcular("PECONHENTOS_TAXA")
    soro = [e for e in P.compras_antecipadas(con) if e["item"].startswith("Soro") and e["situacao"] != "ok"]
    if not soro:
        return None
    ano = int(t["atual"]["periodo"])
    serp = R.sinan_ano("acidentes_animais_peconhentos_por_tipo.csv", "Serpente").get(ano, 0)
    return {"titulo": "Muitos acidentes com animais peçonhentos e soro abaixo do mínimo",
            "descricao": (f"SINAN {ano}: {_fmt(t['atual']['numerador'])} acidentes ({_fmt(t['atual']['valor'])} por 100 mil hab.), "
                          f"{_fmt(serp)} deles por serpentes. "
                          f"Estoque (demonstração): " + ", ".join(f"{s['item']} {s['saldo']} ampolas, cobertura de {s['cobertura_dias']} dias" for s in soro) + "."),
            "territorio": "Comunidades rurais e ribeirinhas", "real": True, "tem_demo": True,
            "recomendacao": _rec("Demanda alta e estoque de soro baixo.",
                                 "Atraso na soroterapia e risco de óbito ou sequela.",
                                 [_op("Solicitar remessa à SES-AP com base na série do SINAN", "Sem custo (soro distribuído pelo MS/SES)", "15 dias", "Repõe o estoque"),
                                  _op("Pactuar fluxo de transporte rápido até o ponto de soroterapia", "Combustível", "30 dias", "Reduz o tempo até o soro")],
                                 0, [t["fonte"]])}


def r_estoque(cfg, con):
    itens = [e for e in P.compras_antecipadas(con) if e["situacao"] in ("ruptura iminente", "pedir agora", "risco de vencimento") and not e["item"].startswith("Soro")]
    if not itens:
        return None
    return {"titulo": f"{len(itens)} medicamentos precisam de decisão de compra ou remanejamento",
            "descricao": "; ".join(f"{e['item']}: {e['situacao']} (cobertura {e['cobertura_dias']} dias" + (f", perda estimada {_fmt(e['perda_estimada'])} {e['unidade'].lower()}s" if e['perda_estimada'] else "") + ")" for e in itens) + ".",
            "territorio": "CAF", "real": False, "tem_demo": True,
            "recomendacao": _rec("Estoque fora do ponto ideal considerando o tempo do pregão (90 dias).",
                                 "Falta de medicamento para hipertensos e diabéticos e perda por vencimento.",
                                 [_op("Compra por adesão a ata (30 dias) dos itens em ruptura", "Ver valores pela mediana Norte", "30 dias", "Evita a falta"),
                                  _op("Remanejar amoxicilina perto do vencimento para municípios vizinhos ou uso prioritário", "Sem custo", "Imediato", "Reduz perda")],
                                 0, [R.fonte("compras/precos_referencia_medicamentos.csv", "Preços de referência reais; saldos fictícios")])}


def r_malaria(cfg, con):
    am = R.malaria_amapa(2024)
    top = am[:3]
    return {"titulo": "Malária: sem transmissão local, mas vizinhos do Amapá com transmissão alta",
            "descricao": ("Cutias não está na lista de áreas de risco de 2024 (sem casos autóctones em 2022–2024). Em 2024: "
                          + ", ".join(f"{m['municipio']} {_fmt(m['casos'])} casos" for m in top) + ". Risco de casos importados por trânsito de pessoas."),
            "territorio": "Município", "real": True,
            "recomendacao": _rec("Município livre de transmissão local cercado de áreas endêmicas.",
                                 "Um caso importado sem diagnóstico rápido pode reintroduzir a transmissão.",
                                 [_op("Manter diagnóstico (lâmina/teste rápido) e tratamento nas UBS", "Insumos fornecidos pela SES", "Contínuo", "Detecção precoce"),
                                  _op("ACE monitoram criadouros nas comunidades do rio Araguari", "Horas dos 8 ACE", "Contínuo", "Previne a reintrodução")],
                                 0, [R.fonte("malaria/malaria_amapa_casos_autoctones_por_municipio_infeccao.csv")])}


def r_qualidade_reais(cfg, con):
    from .qualidade import relatorio
    q = relatorio(con)["reais"]
    return {"titulo": "Falhas de registro em sistemas oficiais",
            "descricao": " ".join(f"{x['titulo']}: {x['texto']}" for x in q[1:]),
            "territorio": "Município", "real": True,
            "recomendacao": _rec("Produção e cadastro de equipes incompletos nos sistemas nacionais.",
                                 "O município perde repasses e informação para planejar.",
                                 [_op("Rotina mensal de conferência CNES × SISAB × SIA no SIIS", "Sem custo", "Mensal", "Evita lacunas"),
                                  _op("Atualizar a composição das eMulti no CNES", "Sem custo", "15 dias", "Regulariza o cadastro")],
                                 0, [x["fonte"] for x in q[1:]])}


_MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]


def _metas(*inds) -> str:
    """Texto das metas das fichas: 'meta publicada de 50% para os dois' ou 'metas publicadas de 50% e 60%'."""
    vals = [i["meta"]["valor"] for i in inds]
    if len(set(vals)) == 1:
        return f"meta publicada de {_fmt(vals[0])}% para os dois" if len(vals) == 2 else f"meta publicada de {_fmt(vals[0])}%"
    return "metas publicadas de " + " e ".join(f"{_fmt(v)}%" for v in vals)


def _metas_vacina(vac) -> str:
    """'95% (BCG 90%)': a meta mais comum e as exceções, lidas das fichas."""
    from collections import Counter
    comum = Counter(v["meta"]["valor"] for v in vac).most_common(1)[0][0]
    exc = [f"{v['nome'].split('– ')[-1]} {_fmt(v['meta']['valor'])}%" for v in vac if v["meta"]["valor"] != comum]
    return f"{_fmt(comum)}%" + (f" ({'; '.join(exc)})" if exc else "")


def _mes_ano(comp: str) -> str:
    a, m = comp.split("-")
    return f"{_MESES[int(m) - 1]} de {a}"


def r_combustivel(cfg, con):
    from .custos import frota
    f = frota(con)
    fora = [v for v in f["veiculos"] if v["fora_do_padrao"]]
    if not fora:
        return None
    v = fora[0]
    med = "hora de motor" if v["medida"] == "hora" else "km"
    return {"titulo": f"Consumo de combustível fora do padrão: {v['identificacao']}",
            "descricao": (f"Em {_mes_ano(v['ultimo']['competencia'])}, {v['identificacao']} gastou {_fmt(v['ultimo']['taxa'], 1)} litros por {med}, "
                          f"{_fmt(v['variacao_pct'], 0)}% acima da média dos 12 meses anteriores ({_fmt(v['media'], 1)}), sem aumento das {'horas' if v['medida'] == 'hora' else 'distâncias'} rodadas. "
                          f"Excesso estimado: {_fmt(v['excesso_litros'])} litros (R$ {_fmt(v['excesso_reais'], 2)})."),
            "territorio": "Frota", "real": False, "tem_demo": True,
            "recomendacao": _rec("Consumo acima do limite do diagrama de controle (média + 2 desvios-padrão).",
                                 "Se for vazamento, motor desregulado ou abastecimento sem uso, o gasto continua todo mês.",
                                 [_op("Conferir as notas de abastecimento e o diário de bordo do mês", "Sem custo", "7 dias", "Confirma se o litro abastecido foi usado"),
                                  _op("Revisão do motor e do casco pela oficina contratada", "Conforme contrato de manutenção", "15 dias", "Corrige falha mecânica"),
                                  _op("Exigir hodômetro/horímetro no abastecimento (controle por cartão)", "Baixo", "30 dias", "Evita que o problema volte")],
                                 0, [R.fonte("cnes/estabelecimentos_cutias.csv", "Frota e consumo são dados fictícios de demonstração")])}


def r_tfd(cfg, con):
    from .custos import tfd
    t = tfd(con)
    if not t["concentrada"]:
        return None
    e = t["concentrada"][0]
    return {"titulo": f"{e['especialidade']} concentra {_fmt(e['fracao'] * 100, 0)}% das viagens de TFD",
            "descricao": (f"Nos últimos 12 meses foram {_fmt(e['viagens'])} viagens de {e['especialidade'].lower()} "
                          f"(R$ {_fmt(e['custo'], 2)}), de {_fmt(t['total_viagens_12m'])} viagens de TFD no total."),
            "territorio": "Município", "real": False, "tem_demo": True,
            "recomendacao": _rec("Uma única especialidade responde por boa parte das viagens e do gasto com TFD.",
                                 "O custo segue alto e os pacientes continuam viajando para consultas que poderiam ser feitas perto.",
                                 [_op(f"Mutirão de {e['especialidade'].lower()} no município, com a SES-AP ou consórcio", "Custo do mutirão (orçar)", "60 a 90 dias", "Reduz viagens da fila acumulada"),
                                  _op("Teleconsulta/telediagnóstico para triagem antes da viagem", "Baixo (programas federais)", "30 a 60 dias", "Só viaja quem precisa"),
                                  _op("Manter o fluxo atual", "Nenhum", "—", "Não reduz o gasto")],
                                 0, [R.fonte("cnes/estabelecimentos_cutias.csv", "Viagens e custos de TFD são dados fictícios de demonstração")])}


def r_sub_registro(cfg, con):
    from .custos import pessoas
    p = pessoas()
    sub = [c for c in p["categorias"] if c["possivel_sub_registro"]]
    if not sub:
        return None
    txt = "; ".join(f"{c['categoria'].lower()}: {_fmt(c['atendimentos_ano'])} atendimentos para {c['vinculos_cnes']} vínculos no CNES "
                    f"({_fmt(c['por_vinculo_mes'], 1)} por vínculo por mês)" for c in sub)
    return {"titulo": "Produção registrada muito abaixo do número de profissionais",
            "descricao": f"Em {p['ano']}, {txt}. Médicos registraram {_fmt(p['categorias'][0]['por_vinculo_mes'], 0)} por vínculo por mês.",
            "territorio": "Município", "real": True,
            "recomendacao": _rec("Há profissionais cadastrados no CNES com pouca produção registrada no SISAB.",
                                 "O município perde repasses do componente de qualidade e não sabe quanto atende de verdade.",
                                 [_op("Conferir no PEC se enfermeiros e dentistas estão registrando o atendimento com o próprio CNS", "Sem custo", "15 dias", "Mostra se é falta de registro ou de atendimento"),
                                  _op("Atualizar o CNES (vínculos encerrados, carga horária)", "Sem custo", "30 dias", "Ajusta o denominador"),
                                  _op("Capacitar as equipes no registro de consultas de enfermagem e odontologia", "Horas da coordenação", "30 dias", "Aumenta a produção registrada")],
                                 0, p["fontes"])}


REGRAS = {k[2:]: v for k, v in globals().items() if k.startswith("r_")}


def cruzamentos() -> list[dict]:
    return [yaml.safe_load(a.read_text(encoding="utf-8")) for a in sorted(PASTA.glob("*.yaml"))]


def gerar_alertas(modulos_ativos: set[str], con) -> list[dict]:
    out = []
    for cfg in cruzamentos():
        if not set(cfg["modulos"]).issubset(modulos_ativos):
            continue
        a = REGRAS[cfg["regra"]](cfg, con)
        if a:
            a.update({"codigo": cfg["codigo"], "cruzamento": cfg["nome"], "modulos": cfg["modulos"],
                      "prioridade": cfg["prioridade"], "fontes_cruzadas": cfg["fontes"]})
            out.append(a)
    return sorted(out, key=lambda x: x["prioridade"])
