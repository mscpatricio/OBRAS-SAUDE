"""Importação assistida de arquivos exportados pelo próprio gestor (Etapa 5 do roteiro).

Fluxo: ler o arquivo -> apagar colunas que identificam pessoas -> detectar o layout -> validar ->
mostrar prévia -> carregar na camada bronze -> mover para entrada/processados/ -> registrar o resultado.

O SIIS só lê o arquivo que o gestor entregou. Não acessa o sistema de origem.
Os layouts ficam em parametros/layouts_importacao.yaml; nada de nome de coluna fixo no código.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
import shutil
import struct
import unicodedata
from datetime import date, datetime
from pathlib import Path

import yaml

from app import config

ARQ_LAYOUTS = config.PARAMETROS / "layouts_importacao.yaml"
PROCESSADOS = config.ENTRADA / "processados"
LIMITE_BYTES = 50 * 1024 * 1024
LINHAS_PREVIA = 8
TIPOS_ACEITOS = (".csv", ".txt", ".dbf", ".xlsx")


class ErroImportacao(Exception):
    """Erro com mensagem em linguagem simples, para mostrar ao usuário."""


# ------------------------------------------------------------------ layouts
def chave(nome: str) -> str:
    """Normaliza um título de coluna: sem acento, maiúsculo, só letras/números/_."""
    s = unicodedata.normalize("NFD", str(nome or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Z0-9]+", "_", s.upper()).strip("_")


def _yaml() -> dict:
    return yaml.safe_load(ARQ_LAYOUTS.read_text(encoding="utf-8"))


def padroes_identificacao() -> list[str]:
    return _yaml().get("identificacao_padroes", [])


def identifica_pessoa(titulo: str, layout: dict, padroes: list[str]) -> bool:
    k = chave(titulo)
    if k in layout["chaves_descartar"]:
        return True
    # uma coluna reconhecida no layout (ex.: NU_NOTIFIC) nunca é tratada como dado pessoal pelo padrão genérico
    if any(k in c["chaves"] for c in layout["colunas"].values()):
        return False
    return any(re.search(p, k) for p in padroes)


def layouts() -> list[dict]:
    dados = _yaml()["layouts"]
    for l in dados:
        l.setdefault("descartar", [])
        l.setdefault("formatos", ["csv"])
        for nome, c in l["colunas"].items():
            c.setdefault("obrigatoria", False)
            c.setdefault("tipo", "texto")
            c["chaves"] = sorted({chave(nome), *(chave(s) for s in c.get("sinonimos", []))})
        l["chaves_descartar"] = sorted({chave(d) for d in l["descartar"]})
    return dados


def layouts_publicos() -> list[dict]:
    """O que a tela precisa (e o modo estático usa para validar no navegador)."""
    return [{k: l.get(k) for k in ("codigo", "fonte", "nome", "arquivo", "modulo", "formatos", "conferencia", "nota", "municipio",
                                    "colunas", "descartar", "chaves_descartar")} for l in layouts()]


# ------------------------------------------------------------------ leitura
def _texto(conteudo: bytes) -> str:
    for cod in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return conteudo.decode(cod)
        except UnicodeDecodeError:
            continue
    raise ErroImportacao("Não consegui ler o texto do arquivo (codificação desconhecida).")


def _ler_csv(conteudo: bytes) -> list[list[str]]:
    texto = _texto(conteudo)
    amostra = "\n".join(texto.splitlines()[:20])
    sep = max([";", ",", "\t", "|"], key=lambda s: amostra.count(s))
    return [r for r in csv.reader(io.StringIO(texto), delimiter=sep) if any(c.strip() for c in r)]


def _ler_dbf(conteudo: bytes) -> list[list[str]]:
    """Leitor mínimo de DBF (dBase III), o formato exportado pelo SINAN e pelo SIVEP."""
    if len(conteudo) < 33:
        raise ErroImportacao("O arquivo DBF está vazio ou incompleto.")
    n, cab, tam = struct.unpack("<IHH", conteudo[4:12])
    campos, pos = [], 32
    while pos + 32 <= cab and conteudo[pos] != 0x0D:
        nome = conteudo[pos:pos + 11].split(b"\x00")[0].decode("latin-1").strip()
        campos.append((nome, conteudo[pos + 16]))
        pos += 32
    if not campos:
        raise ErroImportacao("O arquivo DBF não tem colunas.")
    linhas = [[c for c, _ in campos]]
    for i in range(n):
        ini = cab + i * tam
        reg = conteudo[ini:ini + tam]
        if len(reg) < tam or reg[:1] == b"*":  # registro apagado
            continue
        p, linha = 1, []
        for _, largura in campos:
            linha.append(reg[p:p + largura].decode("latin-1").strip())
            p += largura
        linhas.append(linha)
    return linhas


def _ler_xlsx(conteudo: bytes) -> list[list[str]]:
    try:
        import openpyxl
    except ImportError as e:  # pragma: no cover
        raise ErroImportacao("Leitura de XLSX indisponível neste servidor (falta o pacote openpyxl).") from e
    try:
        wb = openpyxl.load_workbook(io.BytesIO(conteudo), read_only=True, data_only=True)
    except Exception as e:
        raise ErroImportacao("O arquivo XLSX está corrompido ou protegido por senha.") from e
    ws = wb.worksheets[0]
    saida = []
    for r in ws.iter_rows(values_only=True):
        if r and any(v not in (None, "") for v in r):
            saida.append(["" if v is None else (v.date().isoformat() if isinstance(v, datetime) else v.isoformat() if isinstance(v, date) else str(v)) for v in r])
    return saida


def ler_tabela(nome: str, conteudo: bytes) -> list[list[str]]:
    ext = Path(nome).suffix.lower()
    if ext not in TIPOS_ACEITOS:
        raise ErroImportacao(f"Formato {ext or 'sem extensão'} não aceito. Envie CSV, DBF ou XLSX.")
    if len(conteudo) > LIMITE_BYTES:
        raise ErroImportacao("Arquivo maior que 50 MB. Exporte por período menor.")
    if not conteudo:
        raise ErroImportacao("O arquivo está vazio.")
    return _ler_dbf(conteudo) if ext == ".dbf" else _ler_xlsx(conteudo) if ext == ".xlsx" else _ler_csv(conteudo)


# ------------------------------------------------------------------ detecção
def _casar(layout: dict, cabecalho: list[str]) -> dict:
    chaves_arq = [chave(c) for c in cabecalho]
    mapa, faltam = {}, []
    for nome, c in layout["colunas"].items():
        idx = next((i for i, k in enumerate(chaves_arq) if k in c["chaves"]), None)
        if idx is not None:
            mapa[nome] = idx
        elif c["obrigatoria"]:
            faltam.append(nome)
    obrig = sum(1 for c in layout["colunas"].values() if c["obrigatoria"])
    return {"mapa": mapa, "faltam": faltam, "nota": (obrig - len(faltam)) / obrig if obrig else 0, "achadas": len(mapa)}


def detectar(linhas: list[list[str]], lays: list[dict] | None = None, codigo: str | None = None) -> dict:
    """Procura a linha de títulos nas 15 primeiras linhas (relatórios do MS trazem cabeçalho antes)
    e escolhe o layout com todas as colunas obrigatórias e mais colunas reconhecidas."""
    lays = lays or layouts()
    if codigo:
        lays = [l for l in lays if l["codigo"] == codigo]
        if not lays:
            raise ErroImportacao(f"Layout {codigo} não existe.")
    melhor = None
    for i, linha in enumerate(linhas[:15]):
        for l in lays:
            r = _casar(l, linha)
            cand = (r["nota"], r["achadas"], -i)
            if melhor is None or cand > melhor[0]:
                melhor = (cand, l, r, i)
    if melhor is None:
        raise ErroImportacao("O arquivo não tem linhas.")
    _, l, r, i = melhor
    return {"layout": l, "linha_titulos": i, "mapa": r["mapa"], "faltam": r["faltam"], "reconhecido": not r["faltam"]}


# ------------------------------------------------------------------ validação
_DATA = [(re.compile(r"^\d{4}-\d{2}-\d{2}"), "%Y-%m-%d", 10), (re.compile(r"^\d{2}/\d{2}/\d{4}$"), "%d/%m/%Y", 10), (re.compile(r"^\d{8}$"), "%Y%m%d", 8)]


def normalizar(valor: str, tipo: str):
    """Converte o texto para o tipo esperado. Devolve (valor, ok)."""
    v = (valor or "").strip()
    if v == "":
        return None, True
    if tipo == "data":
        for rx, fmt, n in _DATA:
            if rx.match(v):
                try:
                    return datetime.strptime(v[:n], fmt).date().isoformat(), True
                except ValueError:
                    return v, False
        return v, False
    if tipo == "competencia":
        m = re.match(r"^(\d{4})-?(\d{2})(-\d{2})?$", v) or re.match(r"^(\d{2})/(\d{4})$", v)
        if not m:
            return v, False
        a, mes = (m.group(1), m.group(2)) if len(m.group(1)) == 4 else (m.group(2), m.group(1))
        return (f"{a}-{mes}", True) if 1 <= int(mes) <= 12 else (v, False)
    if tipo == "numero":
        s = v.replace("R$", "").replace(" ", "")
        if "," in s:  # formato brasileiro: 1.234,56
            s = s.replace(".", "").replace(",", ".")
        try:
            return float(s), True
        except ValueError:
            return v, False
    return v, True


def analisar(nome: str, conteudo: bytes, codigo: str | None = None) -> dict:
    """Lê, detecta e valida sem gravar nada. Usado na prévia e antes de carregar."""
    linhas = ler_tabela(nome, conteudo)
    d = detectar(linhas, codigo=codigo)
    l = d["layout"]
    titulos = linhas[d["linha_titulos"]]
    padroes = padroes_identificacao()
    descartadas = [t for t in titulos if t.strip() and identifica_pessoa(t, l, padroes)]
    reconhecidas = {t for nome_c, idx in d["mapa"].items() for t in [titulos[idx]]}
    ignoradas = [t for t in titulos if t not in reconhecidas and t not in descartadas and t.strip()]
    base = {"arquivo": nome, "hash": hashlib.sha256(conteudo).hexdigest(), "formato": Path(nome).suffix.lower().lstrip("."),
            "layout": {k: l.get(k) for k in ("codigo", "fonte", "nome", "modulo", "conferencia", "nota")},
            "colunas_descartadas": descartadas, "colunas_ignoradas": ignoradas}
    if not d["reconhecido"]:
        perto = d["mapa"] and len(d["faltam"]) < len([c for c in l["colunas"].values() if c["obrigatoria"]])
        return {**base, "reconhecido": False, "layout": base["layout"] if perto else None, "faltam": d["faltam"] if perto else [],
                "mensagem": (f"Parece {l['nome']} ({l['fonte']}), mas faltam as colunas: {', '.join(d['faltam'])}. "
                             "Confira se exportou o relatório completo." if perto else
                             "Não reconheci este arquivo. Ele não bate com nenhum dos layouts cadastrados. "
                             "Confira a lista de arquivos aceitos ou peça para incluir um layout novo em parametros/layouts_importacao.yaml."),
                "colunas_arquivo": titulos, "linhas": 0, "validas": 0, "rejeitadas": 0, "problemas": [], "previa": [], "_registros": []}
    registros, problemas, rejeitadas, outro_mun = [], {}, 0, 0
    cod_mun = l.get("municipio")
    ibge6 = None
    if cod_mun:
        from etl.reais import municipio  # import tardio: evita ciclo
        ibge6 = str(municipio()["codigo_ibge"])[:6]
    for n, linha in enumerate(linhas[d["linha_titulos"] + 1:], start=d["linha_titulos"] + 2):
        reg, ruim = {"_linha": n}, False
        for col, idx in d["mapa"].items():
            esp = l["colunas"][col]
            valor, ok = normalizar(linha[idx] if idx < len(linha) else "", esp["tipo"])
            if not ok or (esp["obrigatoria"] and valor is None):
                problemas.setdefault(col, {"coluna": col, "tipo": esp["tipo"], "quantidade": 0, "exemplos": []})
                p = problemas[col]
                p["quantidade"] += 1
                if len(p["exemplos"]) < 3:
                    p["exemplos"].append({"linha": n, "valor": (linha[idx] if idx < len(linha) else "")[:40] or "(vazio)"})
                if esp["obrigatoria"]:
                    ruim = True
            reg[col] = valor
        if cod_mun and reg.get(cod_mun) and not str(reg[cod_mun]).startswith(ibge6):
            outro_mun += 1
        if ruim:
            rejeitadas += 1
        else:
            registros.append(reg)
    total = len(registros) + rejeitadas
    avisos = []
    if outro_mun:
        avisos.append(f"{outro_mun} linha(s) são de outro município (código diferente de {ibge6}). Elas serão carregadas, mas não entram nos indicadores de Cutias.")
    if descartadas:
        avisos.append((f"A coluna {descartadas[0]} identifica pessoas e foi apagada" if len(descartadas) == 1 else
                       f"As colunas {', '.join(descartadas)} identificam pessoas e foram apagadas")
                      + " na leitura. Não vão para o banco nem para a prévia.")
    if l.get("conferencia") != "conferido":
        avisos.append("Layout ainda não conferido com um arquivo real do município (CONFERIR_LAYOUT).")
    if total == 0:
        return {**base, "reconhecido": True, "faltam": [], "mensagem": "O arquivo tem os títulos certos, mas nenhuma linha de dados.",
                "linhas": 0, "validas": 0, "rejeitadas": 0, "problemas": [], "previa": [], "avisos": avisos, "_registros": []}
    return {**base, "reconhecido": True, "faltam": [], "linhas": total, "validas": len(registros), "rejeitadas": rejeitadas,
            "problemas": list(problemas.values()), "avisos": avisos,
            "colunas": list(d["mapa"].keys()),
            "previa": [{k: v for k, v in r.items()} for r in registros[:LINHAS_PREVIA]],
            "mensagem": (f"Reconhecido como {l['nome']} ({l['fonte']}). {len(registros)} de {total} linhas prontas para carregar"
                         + (f"; {rejeitadas} com campo obrigatório vazio ou inválido {'fica' if rejeitadas == 1 else 'ficam'} de fora." if rejeitadas else ".")),
            "_registros": registros}


# ------------------------------------------------------------------ carga
def _tabela(codigo: str) -> str:
    if not re.fullmatch(r"[a-z0-9_]+", codigo):
        raise ErroImportacao("Código de layout inválido.")
    return f"bronze_import_{codigo}"


def carregar(con, nome: str, conteudo: bytes, usuario: str, codigo: str | None = None, origem: Path | None = None) -> dict:
    """Carrega na camada bronze, move o arquivo para entrada/processados e registra a execução."""
    inicio = datetime.now().isoformat(timespec="seconds")
    try:
        r = analisar(nome, conteudo, codigo)
    except ErroImportacao as e:
        _registrar(con, "arquivo", inicio, "erro", 0, f"{nome}: {e}")
        raise
    if not r["reconhecido"]:
        _registrar(con, (r["layout"] or {}).get("fonte", "arquivo"), inicio, "erro", 0, f"{nome}: {r['mensagem']}")
        raise ErroImportacao(r["mensagem"])
    l = r["layout"]
    ja = ja_carregado(con, r["hash"])
    if ja:
        raise ErroImportacao(f"Este mesmo arquivo já foi carregado em {ja}. Nada foi gravado de novo.")
    if not r["validas"]:
        _registrar(con, l["fonte"], inicio, "erro", 0, f"{nome}: nenhuma linha válida")
        raise ErroImportacao("Nenhuma linha válida para carregar.")
    tab = _tabela(l["codigo"])
    cols = list(layouts_dict()[l["codigo"]]["colunas"].keys())
    con.execute(f"CREATE TABLE IF NOT EXISTS {tab} (" + ", ".join(f'"{c}"' for c in cols)
                + ", _linha INTEGER, _arquivo_origem TEXT, _hash TEXT, _data_extracao TEXT, _carregado_por TEXT)")
    existentes = {x[1] for x in con.execute(f"PRAGMA table_info({tab})")}
    for c in cols:
        if c not in existentes:  # layout ganhou coluna nova no YAML
            con.execute(f'ALTER TABLE {tab} ADD COLUMN "{c}"')
    campos = cols + ["_linha", "_arquivo_origem", "_hash", "_data_extracao", "_carregado_por"]
    hoje = date.today().isoformat()
    con.executemany(f"INSERT INTO {tab} ({', '.join(chr(34) + c + chr(34) for c in campos)}) VALUES ({', '.join('?' * len(campos))})",
                    [[reg.get(c) for c in cols] + [reg["_linha"], nome, r["hash"], hoje, usuario] for reg in r["_registros"]])
    destino = None
    if origem and origem.exists():
        destino = PROCESSADOS / f"{datetime.now():%Y%m%d-%H%M%S}_{origem.name}"
        try:
            PROCESSADOS.mkdir(parents=True, exist_ok=True)
            shutil.move(str(origem), destino)
        except OSError as e:
            con.rollback()  # nada fica gravado pela metade
            msg = ("Os dados estão certos, mas o sistema não conseguiu mover o arquivo para entrada/processados "
                   f"({e.strerror or e}). Peça à TI para liberar a escrita na pasta entrada/. Nada foi gravado.")
            _registrar(con, l["fonte"], inicio, "erro", 0, f"{nome}: {msg}")
            raise ErroImportacao(msg) from e
    _registrar(con, l["fonte"], inicio, "ok", r["validas"],
               f"{nome} → {tab}; {r['rejeitadas']} linha(s) rejeitada(s); sha256 {r['hash']}")
    con.commit()
    return {**{k: v for k, v in r.items() if k != "_registros"}, "tabela": tab, "carregadas": r["validas"],
            "movido_para": _relativo(destino) if destino else None}


def _relativo(p: Path) -> str:
    try:
        return str(p.relative_to(config.RAIZ))
    except ValueError:
        return str(p)


def ja_carregado(con, hash_arq: str) -> str | None:
    """Data e hora (dd/mm/aaaa às hh:mm) em que o mesmo arquivo já foi carregado, se foi."""
    ja = con.execute("SELECT fim FROM governanca_execucao_etl WHERE situacao='ok' AND mensagem LIKE ?", (f"%{hash_arq}%",)).fetchone()
    if not ja:
        return None
    d, h = ja[0][:16].split("T")
    return f"{'/'.join(reversed(d.split('-')))} às {h}"


def layouts_dict() -> dict:
    return {l["codigo"]: l for l in layouts()}


def _registrar(con, fonte, inicio, situacao, registros, mensagem):
    con.execute("INSERT INTO governanca_execucao_etl (fonte,inicio,fim,situacao,registros,mensagem) VALUES (?,?,?,?,?,?)",
                (f"Importação: {fonte}", inicio, datetime.now().isoformat(timespec="seconds"), situacao, registros, mensagem))
    con.commit()


def guardar_na_entrada(nome: str, conteudo: bytes) -> Path:
    """Grava o arquivo enviado pela tela na pasta entrada/ (mesmo caminho do envio por pasta)."""
    limpo = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(nome).name)[-80:] or "arquivo"
    pasta = config.ENTRADA / ".previa"  # fora da varredura da pasta: só carrega se a pessoa confirmar
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"{hashlib.sha256(conteudo).hexdigest()[:12]}_{limpo}"
    destino.write_bytes(conteudo)
    return destino


def pendentes() -> list[Path]:
    if not config.ENTRADA.exists():
        return []
    return sorted(p for p in config.ENTRADA.iterdir() if p.is_file() and p.suffix.lower() in TIPOS_ACEITOS)


def processar_pasta(con, usuario: str = "rotina") -> list[dict]:
    """Processa tudo o que estiver em entrada/. Um arquivo com problema não impede os outros."""
    saida = []
    for p in pendentes():
        try:
            r = carregar(con, p.name, p.read_bytes(), usuario, origem=p)
            saida.append({"arquivo": p.name, "situacao": "ok", "mensagem": r["mensagem"], "carregadas": r["carregadas"]})
        except ErroImportacao as e:
            saida.append({"arquivo": p.name, "situacao": "erro", "mensagem": str(e), "carregadas": 0})
        except Exception as e:  # um arquivo com problema não impede os outros
            con.rollback()
            msg = f"Erro inesperado ao ler o arquivo ({type(e).__name__}). Avise a TI."
            _registrar(con, "arquivo", datetime.now().isoformat(timespec="seconds"), "erro", 0, f"{p.name}: {msg}")
            saida.append({"arquivo": p.name, "situacao": "erro", "mensagem": msg, "carregadas": 0})
    return saida
