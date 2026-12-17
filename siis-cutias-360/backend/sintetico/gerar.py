"""Gera os dados FICTÍCIOS de demonstração (regra 12) – só o que NÃO existe em fonte pública:
listas nominais (gestantes, crianças, crônicos), microáreas, cadastro com duplicidades plantadas,
estoque da farmácia e a governança (usuários, licenças, planos de ação).

Uso:  cd backend && python -m sintetico.gerar
Nomes, CNS e CPF são inventados. As equipes (INE) e unidades são as reais do CNES, para
que a demonstração "converse" com os painéis de dados reais."""
from __future__ import annotations

import hashlib
import json
import random
import time
from datetime import date, timedelta

from app import config, db
from app.modulos import CATALOGO, assinar
from app.seguranca import hash_senha
from etl import reais as R

RNG = random.Random(360)
HOJE = date.fromisoformat(config.DATA_REFERENCIA)

NOMES_F = ["Maria", "Ana", "Francisca", "Antônia", "Adriana", "Juliana", "Márcia", "Fernanda", "Patrícia", "Aline",
           "Raimunda", "Joana", "Rosilene", "Luana", "Kátia", "Edilene", "Sandra", "Tatiane", "Jéssica", "Elane",
           "Rayane", "Gleice", "Daiane", "Cleidiane", "Naiara", "Sílvia", "Lucilene", "Bruna", "Camila", "Débora"]
NOMES_M = ["José", "João", "Antônio", "Francisco", "Carlos", "Paulo", "Pedro", "Lucas", "Raimundo", "Marcos",
           "Edson", "Manoel", "Benedito", "Rafael", "Daniel", "Sebastião", "Josué", "Railson", "Elias", "Wanderson",
           "Gilvan", "Adailton", "Cleber", "Jefferson", "Samuel", "Davi", "Miguel", "Arthur", "Heitor", "Enzo"]
SOBRENOMES = ["Silva", "Santos", "Souza", "Oliveira", "Pereira", "Costa", "Ferreira", "Almeida", "Nascimento",
              "Lima", "Araújo", "Barbosa", "Ribeiro", "Monteiro", "Cardoso", "Pantoja", "Brito", "Gomes", "Tavares",
              "Moraes", "Picanço", "Sena", "Melo", "Farias", "Coelho", "Batista", "Leal", "Miranda", "Quaresma"]

# Localidades de referência = unidades REAIS do CNES; as microáreas em volta são fictícias
EQUIPES = {"0000033774": ("eSF Equipe I", 8, ["Ubs Americo Coelho Pereira", "Academia Da Saude Saionara De Souza Vaz",
                                               "Ps De Pracuuba Do Araguari", "Ps Sao Paulo Do B Araguari"]),
           "0000033782": ("eSF Equipe II", 12, ["Ubs Gurupora", "Ubs Livramento Do Pacui", "Ps Creio Em Deus",
                                                "Ps Sagrado Coracao De Maria"])}


def cns_valido(prefixo="7"):
    while True:
        d = [int(prefixo)] + [RNG.randint(0, 9) for _ in range(13)]
        s = sum(x * (15 - i) for i, x in enumerate(d))
        dv = (11 - s % 11) % 11
        if dv < 10:
            return "".join(map(str, d + [dv]))


def cns_ok(cns: str) -> bool:
    if not cns or len(cns) != 15 or not cns.isdigit():
        return False
    return sum(int(c) * (15 - i) for i, c in enumerate(cns)) % 11 == 0


def cpf_hash(cpf: str) -> str:
    return hashlib.sha256((config.SAL_CPF + cpf).encode()).hexdigest()


def nome(sexo):
    p = RNG.choice(NOMES_F if sexo == "F" else NOMES_M)
    meio = RNG.choice(["", "", " da", " de", " dos"])
    return f"{p} {RNG.choice(SOBRENOMES)}{meio + ' ' + RNG.choice(SOBRENOMES) if meio else ' ' + RNG.choice(SOBRENOMES)}"


def gerar(caminho=None) -> dict:
    t0 = time.time()
    caminho = caminho or config.DB_PATH
    if str(caminho).endswith("producao.sqlite") or (not config.MODO_DEMO and str(caminho) == str(config.DB_PATH)):
        raise SystemExit("Recusado: o gerador sintético nunca escreve no banco de produção.")
    from pathlib import Path
    Path(caminho).unlink(missing_ok=True)
    con = db.conectar(caminho)
    db.criar_esquema(con)
    import unicodedata
    _n = lambda t: unicodedata.normalize("NFD", t.lower()).encode("ascii", "ignore").decode().replace(" do b araguari", " do baixo araguari")
    unidades = {_n(e["nome"]): e for e in R.estabelecimentos() if e["lat"]}

    # --- microáreas (fictícias, ancoradas nas unidades reais)
    micro = []
    n = 0
    for ine, (enome, qtd, locais) in EQUIPES.items():
        for i in range(qtd):
            n += 1
            u = unidades[_n(locais[i % len(locais)])]
            lat = u["lat"] + RNG.uniform(-0.012, 0.012)
            lon = u["lon"] + RNG.uniform(-0.012, 0.012)
            micro.append((n, f"MA-{n:02d}", f"Microárea {n:02d} – {u['nome'].replace('PS ', 'Posto ')}",
                          ine, enome, nome(RNG.choice("FM")), lat, lon))
    con.executemany("INSERT INTO demo_microarea VALUES (?,?,?,?,?,?,?,?)", micro)

    # --- cadastro de cidadãos (amostra demonstrativa, não a população real)
    cid = []
    hoje = HOJE.isoformat()
    for i in range(1, 1601):
        sexo = RNG.choice("FM")
        idade = min(int(RNG.expovariate(1 / 26)), 95)
        nasc = HOJE - timedelta(days=idade * 365 + RNG.randint(0, 364))
        m = RNG.choice(micro)
        atual = HOJE - timedelta(days=int(RNG.expovariate(1 / 300)))
        cpf = "".join(str(RNG.randint(0, 9)) for _ in range(11))
        cns = cns_valido(RNG.choice("789"))
        cid.append([i, cns, cpf_hash(cpf), nome(sexo), nasc.isoformat(), sexo, nome("F"), m[0], m[3], atual.isoformat()])
    # problemas plantados: CNS inválido, sem microárea, duplicidades
    for c in RNG.sample(cid, 24):
        c[1] = c[1][:-1] + str((int(c[1][-1]) + 3) % 10)
    for c in RNG.sample(cid, 31):
        c[7] = None
    prox = len(cid) + 1
    for orig in RNG.sample(cid, 38):
        dup = list(orig)
        dup[0] = prox
        prox += 1
        variacao = RNG.choice(["acento", "abrev", "cns_novo", "igual"])
        if variacao == "acento":
            dup[3] = dup[3].replace("ô", "o").replace("í", "i").replace("á", "a").replace("ç", "c").upper()
        elif variacao == "abrev":
            partes = dup[3].split()
            dup[3] = " ".join(partes[:1] + [p[0] + "." if len(p) > 3 and k < len(partes) - 2 else p for k, p in enumerate(partes[1:])])
        if variacao != "igual":
            dup[1] = cns_valido("7")
            dup[2] = cpf_hash("".join(str(RNG.randint(0, 9)) for _ in range(11))) if RNG.random() < 0.5 else dup[2]
        dup[9] = (HOJE - timedelta(days=RNG.randint(800, 1600))).isoformat()
        cid.append(dup)
    # pares duvidosos (mãe com nome diferente/grafia trocada) → devem cair na fila de revisão humana
    for orig in RNG.sample(cid[:1600], 7):
        dup = list(orig)
        dup[0] = prox
        prox += 1
        partes = dup[3].split()
        dup[3] = " ".join(partes[:1] + partes[2:]) if len(partes) > 2 else dup[3] + " Filho"
        dup[6] = dup[6].split()[0] + " " + RNG.choice(SOBRENOMES)
        dup[1] = cns_valido("8")
        dup[2] = cpf_hash("".join(str(RNG.randint(0, 9)) for _ in range(11)))
        cid.append(dup)
    for c in cid:
        h = hashlib.sha256(json.dumps(c, default=str).encode()).hexdigest()
        c += ["SINTETICO", hoje, h]
    con.executemany("INSERT INTO demo_cidadao VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", cid)

    pessoas = {c[0]: c for c in cid}
    idade_de = lambda c: (HOJE - date.fromisoformat(c[4])).days // 365

    # --- gestantes (≈ nº de nascidos vivos/ano do SINASC → ~45 gestações em curso)
    mulheres = [c for c in cid[:1600] if c[5] == "F" and 13 <= idade_de(c) <= 42]
    gest = []
    for k, c in enumerate(RNG.sample(mulheres, 44)):
        sem = RNG.randint(6, 40)
        dum = HOJE - timedelta(weeks=sem)
        adolesc = idade_de(c) < 20
        inicio = RNG.randint(7, 11) if RNG.random() < 0.55 else RNG.randint(13, 22)
        consultas = 0 if sem < inicio else max(0, min((sem - inicio) // 4 + 1, 10) - (RNG.random() < 0.3))
        ult = None
        if consultas:
            dias = RNG.randint(3, 40) if RNG.random() < 0.75 else RNG.randint(45, 90)
            ult = (HOJE - timedelta(days=dias)).isoformat()
        fila = RNG.choice([None, None, None, RNG.randint(10, 95)])
        gest.append((k + 1, c[0], dum.isoformat(), consultas, inicio if consultas else None, ult,
                     int(RNG.random() < 0.6), int(RNG.random() < 0.45), int(adolesc or RNG.random() < 0.15), fila))
    con.executemany("INSERT INTO demo_gestante VALUES (?,?,?,?,?,?,?,?,?,?)", gest)

    # --- crianças < 2 anos e calendário (penta/polio 2-4-6m; TV 12m)
    vac = []
    vid = 0
    criancas = [c for c in cid[:1600] if idade_de(c) <= 1]
    for c in criancas:
        nasc = date.fromisoformat(c[4])
        ruim = c[7] in (11, 12, 15, 18)  # microáreas ribeirinhas com mais atraso (plantado)
        for vacina, dose, meses in [("Pentavalente", "D1", 2), ("Pentavalente", "D2", 4), ("Pentavalente", "D3", 6),
                                    ("Poliomielite (VIP)", "D1", 2), ("Poliomielite (VIP)", "D2", 4), ("Poliomielite (VIP)", "D3", 6),
                                    ("Tríplice viral", "D1", 12)]:
            prev = nasc + timedelta(days=meses * 30)
            if prev > HOJE:
                continue
            p = 0.5 if ruim else 0.82
            apl = (prev + timedelta(days=RNG.randint(0, 25))).isoformat() if RNG.random() < p else None
            vid += 1
            vac.append((vid, c[0], vacina, dose, prev.isoformat(), apl))
    con.executemany("INSERT INTO demo_vacina_crianca VALUES (?,?,?,?,?,?)", vac)

    # --- crônicos (HAS/DM) com acompanhamento baixo (coerente com Previne real: 12% e 6%)
    cron = []
    adultos = [c for c in cid[:1600] if idade_de(c) >= 30]
    for c in adultos:
        idade = idade_de(c)
        for cond, p, pac in [("Hipertensão", 0.08 + idade / 400, 0.2), ("Diabetes", 0.03 + idade / 1200, 0.1)]:
            if RNG.random() < p:
                cons = HOJE - timedelta(days=RNG.randint(10, 500))
                pa = (cons.isoformat() if RNG.random() < 0.6 else None) if cond == "Hipertensão" else None
                hb = ((HOJE - timedelta(days=RNG.randint(20, 400))).isoformat() if RNG.random() < pac else None) if cond == "Diabetes" else None
                cron.append((len(cron) + 1, c[0], cond, cons.isoformat(), pa, hb, int(RNG.random() < 0.45),
                             int(RNG.random() < 0.18), idade))
    con.executemany("INSERT INTO demo_cronico VALUES (?,?,?,?,?,?,?,?,?)", cron)

    # --- estoque (itens REAIS do pregão de 2025, preço de referência REAL da região Norte; saldos fictícios)
    est = []
    for m in R.compras_referencia_medicamentos():
        consumo_base = (m["quantidade_planejada"] or 120000) / 12 * RNG.uniform(0.55, 0.8)
        serie = [round(consumo_base * RNG.uniform(0.8, 1.2)) for _ in range(12)]
        media = sum(serie) / 12
        saldo = round(media * RNG.uniform(4.5, 9))
        val = (HOJE + timedelta(days=RNG.randint(30, 500))).isoformat()
        est.append([len(est) + 1, m["item"], m["unidade"], saldo, round(media * 1.5), val, round(saldo * RNG.uniform(0.2, 0.6)),
                    json.dumps(serie), "Compra municipal", m["mediana_norte"]])
    # cenários plantados
    for e in est:
        if e[1].startswith("Metformina") or e[1].startswith("Cloridrato De Metformina"):
            e[3] = round(json.loads(e[7])[-1] * 2.6)  # abaixo do ponto de pedido
        if e[1].startswith("Losartana"):
            e[3] = round(json.loads(e[7])[-1] * 0.25)  # ruptura iminente
        if e[1].startswith("Amoxicilina"):
            e[3] = round(json.loads(e[7])[-1] * 4); e[5] = (HOJE + timedelta(days=46)).isoformat(); e[6] = round(e[3] * 0.8)
    est.append([len(est) + 1, "Soro antibotrópico (pentavalente)", "Ampola", 6, 20, (HOJE + timedelta(days=210)).isoformat(), 6,
                json.dumps([RNG.choice([0, 4, 8, 4, 12]) for _ in range(12)]), "Distribuído pela SES-AP", None])
    est.append([len(est) + 1, "Soro antiescorpiônico", "Ampola", 3, 10, (HOJE + timedelta(days=150)).isoformat(), 3,
                json.dumps([RNG.choice([0, 0, 2, 3]) for _ in range(12)]), "Distribuído pela SES-AP", None])
    con.executemany("INSERT INTO demo_estoque VALUES (?,?,?,?,?,?,?,?,?,?)", est)

    # --- M5: frota (terrestre e fluvial) e TFD – FICTÍCIO, agregado, sem nomes
    veiculos = [(1, "Ambulância 01", "Ambulância", "Remoção de pacientes até Macapá", "diesel", "km", 0.125, 2600),
                (2, "Caminhonete 4x4", "Caminhonete", "Equipes e insumos nos ramais", "diesel", "km", 0.105, 1500),
                (3, "Ambulancha", "Lancha", "Remoção pelo rio Araguari", "gasolina", "hora", 14.0, 48),
                (4, "Voadeira eSF ribeirinha", "Voadeira", "Visitas das equipes às comunidades", "gasolina", "hora", 6.5, 70)]
    con.executemany("INSERT INTO demo_frota_veiculo VALUES (?,?,?,?,?,?)", [v[:6] for v in veiculos])
    meses = []
    a, m = HOJE.year, HOJE.month - 1  # último mês fechado
    for _ in range(24):
        meses.append(f"{a}-{m:02d}")
        m -= 1
        if m == 0:
            a, m = a - 1, 12
    meses.reverse()
    frota = []
    for vid, _, _, _, _, _, taxa, uso_medio in veiculos:
        for k, comp in enumerate(meses):
            chuva = comp[5:] in ("02", "03", "04", "05")  # cheia: mais uso fluvial, menos terrestre
            uso = uso_medio * RNG.uniform(0.8, 1.2) * ((1.25 if chuva else 0.9) if vid >= 3 else (0.9 if chuva else 1.05))
            t = taxa * RNG.uniform(0.94, 1.06)
            if vid == 4 and k == len(meses) - 1:
                t = taxa * 1.48  # PLANTADO: consumo fora do padrão no último mês, sem aumento de horas
            frota.append((vid, comp, round(uso * t, 1), round(uso, 1)))
    con.executemany("INSERT INTO demo_frota_mes VALUES (?,?,?,?)", frota)
    tfd = []
    espec = [("Oftalmologia", 0.34), ("Oncologia", 0.12), ("Ortopedia", 0.14), ("Cardiologia", 0.12),
             ("Gestação de alto risco", 0.16), ("Nefrologia/hemodiálise", 0.12)]
    for comp in meses:
        total = RNG.randint(26, 40)
        for e, p in espec:
            n = max(0, round(total * p * RNG.uniform(0.7, 1.3)))
            belem = round(n * (0.5 if e == "Oncologia" else 0.0))
            if n - belem:
                tfd.append((comp, "Macapá", e, n - belem))
            if belem:
                tfd.append((comp, "Belém", e, belem))
    con.executemany("INSERT INTO demo_tfd_mes VALUES (?,?,?,?)", tfd)

    # --- governança: usuários de demonstração, licenças assinadas, execuções de ETL
    usuarios = [("gestor", "Secretário(a) de Saúde", "gestor", None), ("coord_aps", "Coordenação da APS", "coord_aps", None),
                ("vigilancia", "Vigilância em Saúde", "vigilancia", None), ("farmacia", "Assistência Farmacêutica", "farmacia", None),
                ("planejamento", "Planejamento", "planejamento", None), ("equipe1", "eSF Equipe I", "equipe", "0000033774"),
                ("equipe2", "eSF Equipe II", "equipe", "0000033782"), ("conselho", "Conselho Municipal de Saúde", "conselho", None),
                ("ti", "Administração de TI", "admin_ti", None)]
    con.executemany("INSERT INTO governanca_usuario (login,nome,perfil,equipe_ine,senha_hash) VALUES (?,?,?,?,?)",
                    [(u[0], u[1], u[2], u[3], hash_senha("demo")) for u in usuarios])
    ativos = {"BASE", "M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8", "M9"}
    for m in CATALOGO:
        a = int(m in ativos)
        con.execute("INSERT INTO governanca_licenca VALUES (?,?,?,?,?,?)",
                    ("1600212", m, a, "2026-12-01", "2027-11-30", assinar("1600212", m, a, "2026-12-01", "2027-11-30")))
    etl = [("IBGE", "ok", 9), ("CNES", "ok", 14), ("SINASC/SIM/SINAN (TabNet)", "ok", 812), ("SISAB / e-Gestor", "ok", 1290),
           ("FNS", "ok", 802), ("SIOPS / DigiSUS", "ok", 330), ("PNCP / Compras.gov.br", "ok", 1940),
           ("PEC e-SUS APS (banco local)", "aguardando", 0)]
    for f, s, r in etl:
        con.execute("INSERT INTO governanca_execucao_etl (fonte,inicio,fim,situacao,registros,mensagem) VALUES (?,?,?,?,?,?)",
                    (f, "2026-12-17T02:00", "2026-12-17T02:07", s, r,
                     "Aguardando usuário somente-leitura da TI municipal" if s != "ok" else "Carga concluída"))
    # Planos FICTÍCIOS acompanhados por indicadores REAIS: o valor inicial é o do período em que o plano começou.
    planos = [
        ("CRZ_VACINA", "Busca ativa de crianças com vacina atrasada", "ACS das microáreas ribeirinhas visitam as famílias da lista e agendam vacinação na UBS Gurupora",
         "Coordenação da APS", "2027-01-31", "em andamento", "VAC_PENTA", 45.1, "2026-12-10", "2022"),
        (None, "Pré-natal com 7 consultas ou mais", "Agenda fixa de pré-natal na sede e busca de gestantes faltosas pelos ACS",
         "Coordenação da APS", "2025-12-31", "concluído", "NV_7CONS", 45.5, "2025-01-15", "2024"),
        (None, "Acompanhamento de hipertensos", "Aferição de pressão nas visitas e consulta semestral registrada no e-SUS",
         "Coordenação da APS", "2025-06-30", "concluído", "PREV_HIPERTENSAO", 14.0, "2024-10-20", "2024-Q3"),
        (None, "Prevenção de mortes por causas externas", "Campanha com a Polícia Militar e o Conselho Tutelar sobre afogamento e trânsito nos ramais",
         "Vigilância em Saúde", "2027-06-30", "em andamento", "OBITOS_EXTERNAS", 8.0, "2025-02-01", "2024"),
    ]
    con.executemany("INSERT INTO governanca_plano_acao (alerta_codigo,titulo,acao,responsavel,prazo,situacao,indicador_codigo,valor_inicial,criado_em,periodo_inicial) VALUES (?,?,?,?,?,?,?,?,?,?)", planos)
    con.commit()
    cont = {t: db.valor(con, f"SELECT COUNT(*) FROM {t}") for t in
            ["demo_microarea", "demo_cidadao", "demo_gestante", "demo_vacina_crianca", "demo_cronico", "demo_estoque",
             "demo_frota_mes", "demo_tfd_mes", "governanca_usuario", "governanca_licenca"]}
    con.close()
    cont["segundos"] = round(time.time() - t0, 2)
    return cont


if __name__ == "__main__":
    print("DEMONSTRAÇÃO – gerando dados fictícios em", config.DB_PATH)
    for k, v in gerar().items():
        print(f"  {k:28s} {v}")
