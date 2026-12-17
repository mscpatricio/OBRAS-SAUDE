"""Gera arquivos de EXEMPLO (fictícios) para testar a importação assistida.

Um arquivo por layout de parametros/layouts_importacao.yaml, com as mesmas colunas, mais dois casos de erro.
Todos os valores são inventados. Nomes de pessoa aparecem só como "PACIENTE FICTICIO 001" para mostrar
que essas colunas são apagadas na leitura.

Uso:  python -m sintetico.exemplos_importacao      (dentro de backend/)
"""
from __future__ import annotations

import csv
import random
import struct
from datetime import date, timedelta
from pathlib import Path

from app import config

DESTINO = config.RAIZ / "exemplos" / "importacao"
IBGE6 = "160021"
OUTRO = "160030"  # outro município do Amapá, para mostrar o aviso


def _csv(DESTINO: Path, nome: str, cab: list[str], linhas: list[list], sep: str = ";", antes: list[str] | None = None, cod: str = "utf-8"):
    with open(DESTINO / nome, "w", newline="", encoding=cod) as f:
        for a in antes or []:
            f.write(a + "\n")
        w = csv.writer(f, delimiter=sep)
        w.writerow(cab)
        w.writerows(linhas)


def _dbf(DESTINO: Path, nome: str, campos: list[tuple[str, int]], linhas: list[list[str]]):
    """Escreve um DBF dBase III simples (todos os campos como texto)."""
    cab = 32 + 32 * len(campos) + 1
    tam = 1 + sum(l for _, l in campos)
    hoje = date.today()
    b = bytearray(struct.pack("<BBBBIHH20x", 0x03, hoje.year - 1900, hoje.month, hoje.day, len(linhas), cab, tam))
    for n, l in campos:
        b += struct.pack("<11sc4xBB14x", n.encode("ascii"), b"C", l, 0)
    b += b"\x0d"
    for r in linhas:
        b += b" " + b"".join(str(v).encode("latin-1")[:l].ljust(l) for v, (_, l) in zip(r, campos))
    b += b"\x1a"
    (DESTINO / nome).write_bytes(bytes(b))


def gerar(DESTINO: Path = DESTINO):
    DESTINO.mkdir(parents=True, exist_ok=True)
    rnd = random.Random(42)
    d0 = date(2026, 1, 5)

    # SINAN (DBF), com colunas de identificação que devem ser apagadas e 2 linhas de outro município
    campos = [("NU_NOTIFIC", 7), ("ID_AGRAVO", 4), ("DT_NOTIFIC", 8), ("ID_MUNICIP", 6), ("DT_SIN_PRI", 8), ("ID_UNIDADE", 7),
              ("NU_IDADE_N", 4), ("CS_SEXO", 1), ("CLASSI_FIN", 1), ("EVOLUCAO", 1), ("NM_PACIENT", 30), ("ID_CNS_SUS", 15)]
    linhas = []
    for i in range(40):
        dt = d0 + timedelta(days=rnd.randint(0, 300))
        linhas.append([f"{1000000 + i}", rnd.choice(["A90", "B54", "A379", "B19"]), dt.strftime("%Y%m%d"), OUTRO if i in (7, 21) else IBGE6,
                       (dt - timedelta(days=rnd.randint(1, 5))).strftime("%Y%m%d"), "2023862", str(4000 + rnd.randint(1, 80)),
                       rnd.choice("MF"), rnd.choice("125"), rnd.choice("129"), f"PACIENTE FICTICIO {i + 1:03d}", "000000000000000"])
    _dbf(DESTINO, "sinan_notificacoes_exemplo.dbf", campos, linhas)

    # SINAN faltando coluna obrigatória (ID_AGRAVO) -> erro de layout tratado
    _csv(DESTINO, "sinan_faltando_coluna.csv", ["NU_NOTIFIC", "DT_NOTIFIC", "ID_MUNICIP", "CS_SEXO"],
         [[f"{2000000 + i}", "15/03/2026", IBGE6, "F"] for i in range(5)])

    # SIVEP-Malária (CSV com vírgula), com 1 data inválida
    _csv(DESTINO, "sivep_malaria_exemplo.csv", ["DT_NOTIF", "MUN_NOTI", "DT_EXAME", "RES_EXAM", "MUN_INFE", "SEXO", "ID_PACIE", "NOME"],
         [[(d0 + timedelta(days=i * 7)).strftime("%d/%m/%Y") if i != 9 else "31/02/2026", IBGE6, (d0 + timedelta(days=i * 7 + 1)).strftime("%d/%m/%Y"),
           rnd.choice(["2", "3", "4"]), IBGE6, rnd.choice("MF"), str(rnd.randint(1, 70)), f"PACIENTE FICTICIO {i + 1:03d}"] for i in range(30)], sep=",")

    # SIAPS produção: relatório com linhas de cabeçalho antes da tabela, em latin-1
    meses = [f"2026-{m:02d}" for m in range(1, 12)]
    _csv(DESTINO, "siaps_producao_exemplo.csv", ["Competência", "Tipo de Produção", "Quantidade"],
         [[m.replace("-", ""), t, rnd.randint(200, 900) if t != "Visita Domiciliar" else rnd.randint(3000, 5000)]
          for m in meses for t in ["Atendimento Individual", "Atendimento Odontológico", "Procedimento", "Visita Domiciliar"]],
         antes=["Ministério da Saúde - Relatório de produção", "Município: CUTIAS - AP", ""], cod="latin-1")

    # e-Gestor AB (mesmas colunas do relatório público)
    _csv(DESTINO, "egestor_repasses_exemplo.csv", ["sgUf", "coMunicipioIbge", "noMunicipio", "nuCompCnes", "nuParcela", "dsPlanoOrcamentario", "vlIntegral", "vlDesconto", "vlEfetivoRepasse"],
         [["AP", IBGE6, "CUTIAS", f"2026{m:02d}", "1", po, f"{v:.2f}", "0.00", f"{v:.2f}"]
          for m in range(1, 12) for po, v in [("Componente Fixo", 38000 + rnd.randint(0, 500)), ("Componente Vínculo e Acompanhamento", 21000 + rnd.randint(0, 900)),
                                               ("Saúde Bucal", 9800.0), ("Agentes Comunitários de Saúde", 50160.0)]], sep=",")

    # SI-PNI doses
    _csv(DESTINO, "pni_doses_exemplo.csv", ["Mês", "Vacina", "Dose", "Faixa etária", "Doses", "CNES"],
         [[f"{m:02d}/2026", v, d, "Menor de 1 ano", rnd.randint(2, 12), "2023862"] for m in range(1, 12)
          for v, d in [("Pentavalente", "3ª dose"), ("Poliomielite VIP", "3ª dose"), ("Pneumocócica 10V", "2ª dose"), ("Tríplice viral", "1ª dose")]])

    # SISREG fila (com colunas de identificação)
    procs = ["Consulta em oftalmologia", "Ultrassonografia obstétrica", "Consulta em ortopedia", "Mamografia bilateral", "Consulta em cardiologia"]
    _csv(DESTINO, "sisreg_fila_exemplo.csv", ["Código Solicitação", "Data Solicitação", "Procedimento", "Classificação de Risco", "Situação", "Unidade Solicitante", "Nome do Paciente", "CNS"],
         [[f"{9000000 + i}", (d0 + timedelta(days=rnd.randint(0, 320))).strftime("%d/%m/%Y"), rnd.choice(procs), rnd.choice(["Vermelho", "Amarelo", "Verde", "Azul"]),
           rnd.choice(["Pendente", "Autorizada", "Devolvida"]), "UBS SEDE", f"PACIENTE FICTICIO {i + 1:03d}", "000000000000000"] for i in range(35)])

    # Hórus estoque
    itens = ["Amoxicilina 500 mg cápsula", "Losartana 50 mg comprimido", "Metformina 850 mg comprimido", "Insulina NPH 100 UI/mL", "Sulfato ferroso 40 mg"]
    _csv(DESTINO, "horus_estoque_exemplo.csv", ["Medicamento", "CATMAT", "Lote", "Validade", "Saldo", "Estabelecimento"],
         [[it, f"BR0{rnd.randint(260000, 280000)}", f"L{rnd.randint(1000, 9999)}", (date(2027, 1, 1) + timedelta(days=rnd.randint(-40, 400))).isoformat(),
           rnd.randint(50, 4000), "Farmácia Básica"] for it in itens for _ in range(2)])

    # SIOPS / Siconfi RREO anexo 2
    _csv(DESTINO, "siops_rreo_exemplo.csv", ["exercicio", "periodo", "cod_ibge", "rotulo", "conta", "coluna", "valor"],
         [["2026", "5", "1600212", "Total das Despesas Exceto Intra-Orçamentárias", "Saúde", c, f"{v:.2f}"]
          for c, v in [("DOTAÇÃO ATUALIZADA (a)", 8100000), ("DESPESAS EMPENHADAS ATÉ O BIMESTRE (b)", 6900000), ("DESPESAS LIQUIDADAS ATÉ O BIMESTRE (d)", 6200000)]], sep=",")

    # DigiSUS Planejamento (mesmo layout dos dados abertos)
    _csv(DESTINO, "digisus_planejamento_exemplo.csv", ["TIPO_INSTRUMENTO", "ESFERA", "IBGE", "UF", "MUNICIPIO", "EXERCICIO", "FASE", "SITUACAO", "DATA"],
         [[t, "MUNICIPAL", IBGE6, "AP", "CUTIAS", a, "2026-2029", s, "2026-11-30 00:00:00"]
          for t, a, s in [("Plano de Saúde", "2026", "Aprovado"), ("Programação Anual de Saúde", "2026", "Aprovado"),
                          ("RDQA", "2026", "Em elaboração"), ("RAG", "2025", "Enviado ao Conselho de Saúde")]])

    # FNS repasses
    _csv(DESTINO, "fns_repasses_exemplo.csv", ["Competência", "Bloco", "Grupo", "Ação/Serviço/Estratégia", "Valor Líquido"],
         [[f"{m:02d}/2026", "Manutenção das Ações e Serviços Públicos de Saúde", g, a, f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")]
          for m in range(1, 12) for g, a, v in [("Atenção Primária", "Piso da Atenção Primária", 119000 + rnd.randint(0, 3000)),
                                                ("Vigilância em Saúde", "Incentivo às ações de vigilância", 6200.0),
                                                ("Assistência Farmacêutica", "Componente Básico", 3900.0)]])

    # Prefeitura: folha em XLSX (para mostrar o formato), com nome e CPF que devem ser apagados
    try:
        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["Competência", "Matrícula", "Nome do Servidor", "CPF", "Cargo", "Lotação", "Vínculo", "Bruto"])
        cargos = [("Médico", 18500), ("Enfermeiro", 5200), ("Técnico de enfermagem", 2400), ("Agente comunitário de saúde", 2824), ("Cirurgião-dentista", 6800)]
        for m in (10, 11):
            for i in range(20):
                c, v = cargos[i % len(cargos)]
                ws.append([f"2026-{m:02d}", f"{5000 + i}", f"SERVIDOR FICTICIO {i + 1:03d}", "000.000.000-00", c, "UBS SEDE" if i % 2 else "ESF RIBEIRINHA", "Efetivo" if i % 3 else "Contrato", v])
        wb.save(DESTINO / "prefeitura_folha_exemplo.xlsx")
    except ImportError:  # pragma: no cover
        pass

    _csv(DESTINO, "prefeitura_almoxarifado_exemplo.csv", ["Data", "Material", "Movimento", "Qtd", "Preço unitário", "Setor"],
         [[(d0 + timedelta(days=i * 9)).strftime("%d/%m/%Y"), rnd.choice(["Luva de procedimento M (caixa)", "Seringa 5 mL", "Gaze estéril (pacote)"]),
           rnd.choice(["Entrada", "Saída"]), rnd.randint(5, 80), f"{rnd.uniform(0.3, 30):.2f}".replace(".", ","), "UBS SEDE"] for i in range(30)])

    _csv(DESTINO, "prefeitura_contratos_exemplo.csv", ["Contrato", "CNPJ", "Razão social", "Objeto", "Valor global", "Início", "Término"],
         [["012/2026", "00.000.000/0001-00", "FORNECEDOR FICTICIO LTDA", "Combustível para a frota da saúde", "180.000,00", "01/02/2026", "31/01/2027"],
          ["019/2026", "11.111.111/0001-11", "DISTRIBUIDORA FICTICIA ME", "Medicamentos da atenção básica", "420.500,00", "15/03/2026", "14/03/2027"],
          ["023/2026", "22.222.222/0001-22", "TRANSPORTE FICTICIO EIRELI", "Locação de voadeira com piloto", "96.000,00", "01/04/2026", "31/03/2027"]])

    # Arquivo que não bate com nenhum layout
    _csv(DESTINO, "layout_desconhecido.csv", ["coluna_a", "coluna_b", "observacao"], [["1", "2", "planilha qualquer"], ["3", "4", "outra linha"]])

    (DESTINO / "LEIA-ME.md").write_text(
        "# Arquivos de exemplo para a importação\n\n"
        "**DEMONSTRAÇÃO.** Todos os valores são inventados. Servem para testar a tela *Importar dados* e os testes automáticos.\n\n"
        "- Um arquivo por fonte, com as colunas descritas em `parametros/layouts_importacao.yaml`.\n"
        "- `sinan_faltando_coluna.csv` e `layout_desconhecido.csv` mostram como o sistema trata erro de layout.\n"
        "- Colunas de nome, CPF e CNS aparecem só com valores fictícios para mostrar que são apagadas na leitura.\n\n"
        "Para gerar de novo: `cd backend && python -m sintetico.exemplos_importacao`.\n", encoding="utf-8")
    return sorted(p.name for p in DESTINO.iterdir())


if __name__ == "__main__":
    for n in gerar():
        print(n)
