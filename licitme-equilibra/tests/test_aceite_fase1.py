"""Critério de aceite da Fase 1, exercitado pelas telas:
criar cliente, contrato e caso; caso bloqueado quando há impedimento."""

from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select

from app.db.models import Caso, Cliente, Contrato, Evento, Impedimento, Orgao, Posto
from app.dominio.enums import Produto, StatusCaso
from tests.conftest import CNPJ_VALIDO


def _dados_contrato(hoje, orgao, **extra):
    return {
        "orgao_id": str(orgao.id),
        "esfera": "estadual",
        "numero": "012/2025",
        "objeto": "Serviços continuados de limpeza e conservação hospitalar",
        "categoria": "mao_obra_dedicada",
        "valor_mensal": "85.000,10",
        "valor_global": "1.020.001,20",
        "inicio_vigencia": (hoje - timedelta(days=165)).isoformat(),
        "fim_vigencia": (hoje + timedelta(days=200)).isoformat(),
        "indice_reajuste": "IPCA",
        **extra,
    }


def test_criar_cliente_contrato_posto_e_caso(navegador, db, usuarios, hoje):
    n = navegador("analista")

    # órgão (cadastro único, com CNPJ)
    resposta = n.post("/orgaos/novo", {"nome": "Secretaria de Estado da Saúde", "sigla": "SESA", "cnpj": "23.086.176/0001-03"})
    assert resposta.status_code == 303, resposta.text
    orgao = db.scalar(select(Orgao))
    assert (orgao.cnpj, orgao.rotulo) == ("23086176000103", "SESA — Secretaria de Estado da Saúde")

    # cliente
    resposta = n.post("/clientes/novo", {"razao_social": "Amapá Serviços Gerais Ltda", "cnpj": CNPJ_VALIDO, "porte": "epp"})
    assert resposta.status_code == 303
    cliente = db.scalar(select(Cliente))
    assert resposta.headers["location"] == f"/clientes/{cliente.id}"
    assert cliente.cnpj == "11222333000181"

    # contrato
    resposta = n.post(f"/clientes/{cliente.id}/contratos/novo", _dados_contrato(hoje, orgao, unidade="Hospital de Emergências"))
    assert resposta.status_code == 303
    contrato = db.scalar(select(Contrato))
    assert (contrato.orgao_id, contrato.unidade) == (orgao.id, "Hospital de Emergências")
    assert contrato.valor_mensal == Decimal("85000.10") and contrato.valor_global == Decimal("1020001.20")

    # a data-limite aparece em destaque: véspera do fim da vigência
    limite = hoje + timedelta(days=199)
    pagina = n.get(f"/contratos/{contrato.id}").text
    assert "Data-limite de protocolo" in pagina and limite.strftime("%d/%m/%Y") in pagina
    assert "faltam 199 dias" in pagina

    # posto
    posto = {
        "funcao": "Servente de limpeza", "cbo": "5143-20", "quantidade": "10", "escala": "6x1",
        "jornada_semanal": "44", "dias_cobertura_semana": "6", "horas_cobertura_semana": "44", "salario_base": "1.600,00",
    }  # fmt: skip
    assert n.post(f"/contratos/{contrato.id}/postos", posto).status_code == 303
    assert db.scalar(select(Posto)).salario_base == Decimal("1600.00")

    # caso
    analista = usuarios["analista"]
    resposta = n.post(f"/casos/novo?contrato_id={contrato.id}", {"produto": "P2", "analista_id": str(analista.id)})
    assert resposta.status_code == 303
    caso = db.scalar(select(Caso))
    assert resposta.headers["location"] == f"/casos/{caso.id}"
    assert (caso.produto, caso.status, caso.analista_id) == (Produto.P2, StatusCaso.RASCUNHO, analista.id)
    assert caso.data_limite_protocolo == limite

    # o caso aparece na fila de produção e na carteira do cliente
    fila = n.get("/").text
    assert f"/casos/{caso.id}" in fila and "Amapá Serviços Gerais Ltda" in fila and limite.strftime("%d/%m/%Y") in fila
    assert f"/casos/{caso.id}" in n.get(f"/clientes/{cliente.id}").text
    assert "Caso aberto" in n.get(f"/casos/{caso.id}").text

    acoes = set(db.scalars(select(Evento.acao)))
    assert {"ORGAO_CRIADO", "CLIENTE_CRIADO", "CONTRATO_CRIADO", "POSTO_CRIADO", "CASO_ABERTO"} <= acoes


def test_caso_bloqueado_quando_ha_impedimento(navegador, db, novo_contrato, hoje):
    contrato = novo_contrato(orgao="Secretaria de Estado da Saúde")
    admin = navegador("admin")
    resposta = admin.post(
        "/impedimentos",
        {
            "orgao_id": str(contrato.orgao_id),
            "membro_equipe": "Dr. Parceiro Advogado",
            "motivo": "Cônjuge é servidora do órgão",
            "inicio": (hoje - timedelta(days=30)).isoformat(),
        },
    )
    assert resposta.status_code == 303

    analista = navegador("analista")
    # o formulário já avisa do bloqueio…
    pagina = analista.get(f"/casos/novo?contrato_id={contrato.id}")
    assert "Caso bloqueado por conflito de interesse" in pagina.text and "Dr. Parceiro Advogado" in pagina.text
    # …e, mesmo forçando o envio, o caso não abre
    resposta = analista.post(f"/casos/novo?contrato_id={contrato.id}", {"produto": "P2"})
    assert resposta.status_code == 409
    assert "Caso bloqueado por conflito de interesse" in resposta.text
    assert db.scalar(select(Caso)) is None

    # a tentativa fica no log de auditoria
    evento = db.scalar(select(Evento).where(Evento.acao == "CASO_BLOQUEADO_IMPEDIMENTO"))
    assert evento.detalhes_json["impedimentos"][0]["membro"] == "Dr. Parceiro Advogado"
    assert evento.detalhes_json["contrato_id"] == contrato.id

    # a tela do contrato também mostra o conflito
    assert "Conflito de interesse" in analista.get(f"/contratos/{contrato.id}").text

    # encerrado o impedimento (último dia de vigência = ontem), o caso abre
    impedimento = db.scalar(select(Impedimento))
    ontem = (hoje - timedelta(days=1)).isoformat()
    assert admin.post(f"/impedimentos/{impedimento.id}/encerrar", {"fim": ontem}).status_code == 303
    assert analista.post(f"/casos/novo?contrato_id={contrato.id}", {"produto": "P2"}).status_code == 303
    assert db.scalar(select(Caso)).status is StatusCaso.RASCUNHO


def test_impedimento_de_outro_orgao_futuro_ou_vencido_nao_bloqueia(navegador, db, novo_contrato, novo_orgao, hoje):
    contrato = novo_contrato(orgao="Secretaria de Estado da Saúde")
    dia = timedelta(days=1)
    db.add_all(
        [
            Impedimento(membro_equipe="A", orgao_id=novo_orgao("Secretaria Municipal de Saúde").id, motivo="m", inicio=hoje - 10 * dia),
            Impedimento(membro_equipe="B", orgao_id=contrato.orgao_id, motivo="m", inicio=hoje + dia),
            Impedimento(membro_equipe="C", orgao_id=contrato.orgao_id, motivo="m", inicio=hoje - 90 * dia, fim=hoje - dia),
        ]
    )
    db.commit()
    assert navegador("analista").post(f"/casos/novo?contrato_id={contrato.id}", {"produto": "P5"}).status_code == 303


def test_impedimento_vale_ate_o_ultimo_dia_inclusive(navegador, db, novo_contrato, hoje):
    contrato = novo_contrato()
    db.add(Impedimento(membro_equipe="A", orgao_id=contrato.orgao_id, motivo="m", inicio=hoje - timedelta(days=5), fim=hoje))
    db.commit()
    assert navegador("analista").post(f"/casos/novo?contrato_id={contrato.id}", {"produto": "P2"}).status_code == 409


def test_caso_de_carteira_e_bloqueado_por_qualquer_orgao_vigente(navegador, db, cliente, novo_contrato, hoje):
    novo_contrato(orgao="Prefeitura Municipal de Macapá", numero="001/2025", fim_em_dias=300)
    tj = novo_contrato(orgao="Tribunal de Justiça do Amapá", numero="002/2025", fim_em_dias=40)
    analista = navegador("analista")

    db.add(Impedimento(membro_equipe="A", orgao_id=tj.orgao_id, motivo="m", inicio=hoje))
    db.commit()
    assert analista.post(f"/casos/novo?cliente_id={cliente.id}", {"produto": "P1"}).status_code == 409

    db.scalar(select(Impedimento)).fim = hoje - timedelta(days=1)
    db.commit()
    assert analista.post(f"/casos/novo?cliente_id={cliente.id}", {"produto": "P1"}).status_code == 303
    # data-limite do caso de carteira = a menor entre os contratos vigentes (40 dias → véspera)
    assert db.scalar(select(Caso)).data_limite_protocolo == hoje + timedelta(days=39)


def test_produto_precisa_combinar_com_a_origem_do_caso(navegador, db, cliente, novo_contrato):
    contrato = novo_contrato()
    n = navegador("analista")
    # P1 (carteira) não abre a partir de um contrato; P2 não abre a partir da carteira
    assert n.post(f"/casos/novo?contrato_id={contrato.id}", {"produto": "P1"}).status_code == 422
    assert n.post(f"/casos/novo?cliente_id={cliente.id}", {"produto": "P2"}).status_code == 422
    assert n.post(f"/casos/novo?contrato_id={contrato.id}", {}).status_code == 422
    assert n.get("/casos/novo").status_code == 400
    assert db.scalar(select(Caso)) is None


def test_fila_ordena_pela_menor_data_limite_e_filtra(navegador, db, usuarios, novo_contrato):
    n = navegador("analista")
    analista = usuarios["analista"]
    longe = novo_contrato(numero="LONGE", fim_em_dias=300)
    perto = novo_contrato(numero="PERTO", fim_em_dias=20)
    meio = novo_contrato(numero="MEIO", fim_em_dias=75)
    n.post(f"/casos/novo?contrato_id={longe.id}", {"produto": "P2", "analista_id": str(analista.id)})
    n.post(f"/casos/novo?contrato_id={perto.id}", {"produto": "P3"})
    n.post(f"/casos/novo?contrato_id={meio.id}", {"produto": "P5"})

    fila = n.get("/").text
    assert fila.index("Contrato PERTO") < fila.index("Contrato MEIO") < fila.index("Contrato LONGE")
    assert "faltam 19 dias" in fila  # alerta vermelho com a contagem

    so_do_analista = n.get(f"/?analista={analista.id}").text
    assert "Contrato LONGE" in so_do_analista and "Contrato PERTO" not in so_do_analista
    sem_analista = n.get("/?analista=sem").text
    assert "Contrato PERTO" in sem_analista and "Contrato LONGE" not in sem_analista
    assert "Nenhum caso nesta visão" in n.get("/?status=ENTREGUE").text
    assert "Contrato MEIO" in n.get("/?status=RASCUNHO").text


def test_formularios_validam_e_devolvem_os_erros(navegador, db, cliente, novo_orgao, hoje):
    n = navegador("comercial")
    orgao = novo_orgao()
    # CNPJ com dígito errado e CNPJ repetido
    resposta = n.post("/clientes/novo", {"razao_social": "Outra Ltda", "cnpj": "11.222.333/0001-82"})
    assert resposta.status_code == 422 and "CNPJ inválido" in resposta.text and 'value="Outra Ltda"' in resposta.text
    resposta = n.post("/clientes/novo", {"razao_social": "Outra Ltda", "cnpj": CNPJ_VALIDO})
    assert resposta.status_code == 422 and "Já existe um cliente com este CNPJ" in resposta.text

    url = f"/clientes/{cliente.id}/contratos/novo"
    ontem = (hoje - timedelta(days=200)).isoformat()
    resposta = n.post(url, _dados_contrato(hoje, orgao, fim_vigencia=ontem))
    assert resposta.status_code == 422 and "não pode ser anterior ao início" in resposta.text
    resposta = n.post(url, _dados_contrato(hoje, orgao, valor_mensal="85.000"))
    assert resposta.status_code == 422 and "valor ambíguo" in resposta.text
    resposta = n.post(url, _dados_contrato(hoje, orgao, data_prevista_prorrogacao=hoje.isoformat()))
    assert resposta.status_code == 422 and "Marque o contrato como prorrogável" in resposta.text
    resposta = n.post(url, {"orgao_id": str(orgao.id)})
    assert resposta.status_code == 422 and resposta.text.count("Campo obrigatório.") == 6
    resposta = n.post(url, _dados_contrato(hoje, orgao, orgao_id="9999"))
    assert resposta.status_code == 422 and "Órgão não encontrado" in resposta.text
    assert db.scalar(select(Contrato)) is None

    assert n.post(url, _dados_contrato(hoje, orgao)).status_code == 303
    resposta = n.post(url, _dados_contrato(hoje, orgao))
    assert resposta.status_code == 422 and "já tem um contrato com este número" in resposta.text

    contrato = db.scalar(select(Contrato))
    resposta = n.post(f"/contratos/{contrato.id}/postos", {"funcao": "Porteiro", "quantidade": "0", "cbo": "12"})
    assert resposta.status_code == 422
    assert "Deve ser maior ou igual a 1." in resposta.text and "CBO deve ter 6 dígitos" in resposta.text


def test_editar_contrato_recalcula_o_prazo_dos_casos(navegador, db, novo_contrato, hoje):
    contrato = novo_contrato(fim_em_dias=200)
    n = navegador("analista")
    n.post(f"/casos/novo?contrato_id={contrato.id}", {"produto": "P2"})
    assert db.scalar(select(Caso.data_limite_protocolo)) == hoje + timedelta(days=199)

    # informada a assinatura da prorrogação para daqui a 50 dias, a data-limite passa a ser a véspera dela
    assert "012/2025" in n.get(f"/contratos/{contrato.id}/editar").text
    dados = _dados_contrato(hoje, contrato.orgao, prorrogavel="on", data_prevista_prorrogacao=(hoje + timedelta(days=50)).isoformat())
    assert n.post(f"/contratos/{contrato.id}/editar", dados).status_code == 303
    db.expire_all()
    assert db.scalar(select(Caso.data_limite_protocolo)) == hoje + timedelta(days=49)
    pagina = n.get(f"/contratos/{contrato.id}").text
    assert "Véspera da assinatura prevista da prorrogação" in pagina and "faltam 49 dias" in pagina


def test_editar_cliente_e_excluir_posto(navegador, db, cliente, novo_contrato):
    n = navegador("comercial")
    assert 'value="11222333000181"' in n.get(f"/clientes/{cliente.id}/editar").text
    resposta = n.post(f"/clientes/{cliente.id}/editar", {"razao_social": "Novo Nome S.A.", "cnpj": CNPJ_VALIDO})
    assert resposta.status_code == 303
    db.expire_all()
    assert cliente.razao_social == "Novo Nome S.A."

    contrato = novo_contrato()
    posto = {
        "funcao": "Porteiro", "quantidade": "2", "escala": "12x36", "jornada_semanal": "42",
        "dias_cobertura_semana": "7", "horas_cobertura_semana": "168", "salario_base": "1800,50",
    }  # fmt: skip
    n.post(f"/contratos/{contrato.id}/postos", posto)
    criado = db.scalar(select(Posto))
    assert "Porteiro" in n.get(f"/contratos/{contrato.id}").text
    assert n.post(f"/postos/{criado.id}/excluir").status_code == 303
    assert db.scalar(select(Posto)) is None
    assert db.scalar(select(Evento).where(Evento.acao == "POSTO_EXCLUIDO")).detalhes_json["funcao"] == "Porteiro"
