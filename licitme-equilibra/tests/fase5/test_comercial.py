"""Comercial: premissas do Raio-X, funil de prospects e estimativa de um contrato do radar."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.db.models import Cliente, ContratoPncp, Evento, PremissaEstimativa, Prospect
from app.dominio.enums import Escala, EtapaFunil
from app.motor import VERSAO_MOTOR
from app.servicos import comercial
from app.servicos.comercial import ErroComercial
from tests.conftest import cnpj_de_teste
from tests.fase5.conftest import CNPJ_CLIENTE, HOJE, POSTOS, definir_premissas

D = Decimal
E = EtapaFunil


def _publicado(db, numero="012/2026") -> ContratoPncp:
    return db.scalar(select(ContratoPncp).where(ContratoPncp.numero == numero))


# ------------------------------------------------------------------ premissas


def test_premissa_e_definida_por_analista_com_justificativa(db, usuarios):
    definir_premissas(db, usuarios["analista"])
    atuais = comercial.premissas_atuais(db)
    assert set(atuais) == set(comercial.DEFINICOES) and atuais["mao_de_obra"].provavel == D("70")
    assert atuais["mao_de_obra"].atualizado_por.nome == usuarios["analista"].nome
    # alterar mantém uma linha só e registra o antes e o depois
    comercial.salvar_premissa(
        db, "mao_de_obra", minimo=D("55"), provavel=D("65"), maximo=D("75"), justificativa="Revisão fictícia da premissa.", usuario=usuarios["admin"]
    )
    assert db.scalar(select(func.count(PremissaEstimativa.id))) == 5
    ultimo = db.scalars(select(Evento).where(Evento.acao == "PREMISSA_RAIO_X_DEFINIDA").order_by(Evento.id.desc())).first()
    assert ultimo.detalhes_json["antes"] == ["60", "70", "80"] and ultimo.detalhes_json["depois"] == ["55", "65", "75"]


@pytest.mark.parametrize(
    "chave, valores, trecho",
    [
        ("mao_de_obra", ("70", "60", "80"), "mínimo ≤ provável ≤ máximo"),
        ("mao_de_obra", ("60", "70", "101"), "entre 0 e 100"),
        ("variacao_cct", ("0", "5", "8"), "entre 0 e"),
        ("jornada_6x1", ("40", "42", "44"), "o maior valor"),
        ("dias_trabalho", ("5", "5", "6"), "um valor só"),
        ("inexistente", ("1", "2", "3"), "desconhecida"),
    ],
)
def test_premissa_invalida_e_recusada(db, usuarios, chave, valores, trecho):
    with pytest.raises(ErroComercial, match=trecho):
        comercial.salvar_premissa(
            db, chave, minimo=D(valores[0]), provavel=D(valores[1]), maximo=D(valores[2]),
            justificativa="Justificativa fictícia de teste.", usuario=usuarios["analista"],
        )  # fmt: skip


def test_comercial_nao_define_premissa_e_justificativa_e_obrigatoria(db, usuarios):
    comum = dict(minimo=D("60"), provavel=D("70"), maximo=D("80"))
    with pytest.raises(ErroComercial, match="admin ou um analista"):
        comercial.salvar_premissa(db, "mao_de_obra", **comum, justificativa="Quero mudar a premissa.", usuario=usuarios["comercial"])
    with pytest.raises(ErroComercial, match="Justifique"):
        comercial.salvar_premissa(db, "mao_de_obra", **comum, justificativa="  curta ", usuario=usuarios["analista"])


# ------------------------------------------------------------------ prospects e funil


def test_prospect_nasce_do_radar_uma_vez_so(db, radar_sincronizado, usuarios):
    p = comercial.prospectar_do_radar(db, _publicado(db), usuarios["comercial"])
    assert p.cnpj == CNPJ_CLIENTE and p.razao_social == "AMAPA SERVICOS GERAIS LTDA" and p.etapa is E.PROSPECTADO
    assert p.responsavel_id == usuarios["comercial"].id
    assert comercial.prospectar_do_radar(db, _publicado(db, "004/2026"), usuarios["admin"]).id == p.id
    assert db.scalar(select(func.count(Prospect.id))) == 1
    with pytest.raises(ErroComercial, match="Já existe um prospect"):
        comercial.criar_prospect(db, cnpj="11.222.333/0001-81", razao_social="Repetido", usuario=usuarios["comercial"])
    with pytest.raises(ErroComercial, match="CNPJ inválido"):
        comercial.criar_prospect(db, cnpj="11.222.333/0001-00", razao_social="Errado", usuario=usuarios["comercial"])
    with pytest.raises(ErroComercial, match="razão social"):
        comercial.criar_prospect(db, cnpj=cnpj_de_teste(777), razao_social="  ", usuario=usuarios["comercial"])
    with pytest.raises(ErroComercial, match="não opera o funil"):
        comercial.criar_prospect(db, cnpj=cnpj_de_teste(777), razao_social="Outro", usuario=usuarios["financeiro"])


def test_fornecedor_pessoa_fisica_nao_vira_prospect(db, usuarios):
    pf = ContratoPncp(numero_controle="x-1", orgao_cnpj="90000501000160", orgao_nome="Órgão", fornecedor_ni="00000000191", tipo_pessoa="PF")
    db.add(pf)
    db.commit()
    with pytest.raises(ErroComercial, match="não é pessoa jurídica"):
        comercial.prospectar_do_radar(db, pf, usuarios["comercial"])


def test_funil_do_prospect_ao_fechamento(db, radar_sincronizado, usuarios):
    com = usuarios["comercial"]
    p = comercial.prospectar_do_radar(db, _publicado(db), com)
    with pytest.raises(ErroComercial, match="Gere o Raio-X"):
        comercial.mudar_etapa(db, p, E.RAIO_X_ENVIADO, com, HOJE)
    definir_premissas(db, usuarios["analista"])
    comercial.gerar_estimativa(db, prospect=p, publicado=_publicado(db), valor_mensal=D("42715.00"), postos=POSTOS, usuario=com, hoje=HOJE)
    comercial.mudar_etapa(db, p, E.RAIO_X_ENVIADO, com, HOJE)
    assert p.raio_x_enviado_em == HOJE
    with pytest.raises(ErroComercial, match="já está nesta etapa"):
        comercial.mudar_etapa(db, p, E.RAIO_X_ENVIADO, com, HOJE)
    comercial.mudar_etapa(db, p, E.PROPOSTA_ENVIADA, com, HOJE)
    assert p.proposta_enviada_em == HOJE
    with pytest.raises(ErroComercial, match="Só um prospect perdido"):
        comercial.mudar_etapa(db, p, E.PROSPECTADO, com, HOJE)

    # perdido exige motivo; pode ser reaberto; fechado cadastra o cliente
    with pytest.raises(ErroComercial, match="motivo da perda"):
        comercial.mudar_etapa(db, p, E.PERDIDO, com, HOJE)
    comercial.mudar_etapa(db, p, E.PERDIDO, com, HOJE, motivo="Cliente preferiu aguardar a próxima CCT.")
    assert p.encerrado_em == HOJE and "aguardar" in p.motivo_perda
    with pytest.raises(ErroComercial, match="reabra-o"):
        comercial.mudar_etapa(db, p, E.FECHADO, com, HOJE)
    comercial.mudar_etapa(db, p, E.PROSPECTADO, com, HOJE)
    assert p.encerrado_em is None and p.motivo_perda is None

    assert db.scalar(select(func.count(Cliente.id))) == 0
    comercial.mudar_etapa(db, p, E.FECHADO, com, HOJE)
    cliente = db.scalar(select(Cliente))
    assert cliente.cnpj == CNPJ_CLIENTE and p.cliente_id == cliente.id and p.encerrado_em == HOJE
    with pytest.raises(ErroComercial, match="Prospect fechado"):
        comercial.mudar_etapa(db, p, E.PERDIDO, com, HOJE, motivo="Desistiu depois de fechar.")


def test_fechamento_liga_ao_cliente_ja_cadastrado(db, radar_sincronizado, usuarios, cliente):
    p = comercial.prospectar_do_radar(db, _publicado(db), usuarios["comercial"])
    assert p.cliente_id == cliente.id  # o CNPJ já era de um cliente
    comercial.mudar_etapa(db, p, E.FECHADO, usuarios["comercial"], HOJE)
    assert db.scalar(select(func.count(Cliente.id))) == 1


# ------------------------------------------------------------------ estimativa


def test_estimativa_de_um_contrato_do_radar(db, radar_sincronizado, usuarios):
    definir_premissas(db, usuarios["analista"])
    com = usuarios["comercial"]
    p = comercial.prospectar_do_radar(db, _publicado(db), com)
    est = comercial.gerar_estimativa(db, prospect=p, publicado=_publicado(db), valor_mensal=D("42715.00"), postos=POSTOS, usuario=com, hoje=HOJE)
    s, e = est.saida_json, est.entrada_json
    # os mesmos números conferidos à mão em tests/motor/test_estimativa_raiox.py
    assert s["rotulo"] == "ESTIMATIVA" and est.versao_motor == VERSAO_MOTOR
    por = {i["instrumento"]: i for i in s["instrumentos"]}
    assert por["repactuacao"]["mensal"] == {"minimo": "1025.16", "provavel": "1794.03", "maximo": "2733.76"}
    assert por["revisao_6x1"]["mensal"] == {"minimo": "1708.60", "provavel": "1993.37", "maximo": "2278.13"}
    assert por["reajuste"]["mensal"] == {"minimo": "1281.45", "provavel": "1922.18", "maximo": "2562.90"}
    assert s["total_mensal"] == {"minimo": "4015.21", "provavel": "5709.58", "maximo": "7574.79"}
    assert s["total_anual"]["provavel"] == "68514.96"
    # a entrada guarda o contrato, a data-limite (véspera do fim da vigência) e as premissas usadas
    assert e["contrato"]["numero"] == "012/2026" and e["contrato"]["vigencia_fim"] == "2027-06-30"
    assert e["data_limite_protocolo"] == "2027-06-29" and e["valor_mensal"] == "42715.00"
    assert e["premissas"]["variacao_cct"]["provavel"] == "6" and len(e["postos"]) == 2
    # cada premissa entra na memória com quem a definiu e por quê
    premissa = next(m for m in s["memoria"] if m["codigo"] == "PREM_MAO_DE_OBRA_PROV")
    assert "Analista Teste" in premissa["origem"]["descricao"] and "Premissa fictícia" in premissa["origem"]["descricao"]
    assert p.estimativas[0].id == est.id
    assert db.scalar(select(func.count(Evento.id)).where(Evento.acao == "RAIO_X_ESTIMADO")) == 1


def test_sem_premissas_nada_e_estimado(db, radar_sincronizado, usuarios):
    com = usuarios["comercial"]
    p = comercial.prospectar_do_radar(db, _publicado(db), com)
    comum = dict(prospect=p, publicado=_publicado(db), valor_mensal=D("42715.00"), postos=POSTOS, usuario=com, hoje=HOJE)
    with pytest.raises(ErroComercial, match="Nada pôde ser estimado"):
        comercial.gerar_estimativa(db, **comum)
    # só com a do índice, o reajuste é o único instrumento
    definir_premissas(db, usuarios["analista"], ("variacao_indice",))
    est = comercial.gerar_estimativa(db, **comum)
    cabiveis = [i["instrumento"] for i in est.saida_json["instrumentos"] if i["cabivel"]]
    assert cabiveis == ["reajuste"] and est.saida_json["total_mensal"]["provavel"] == "1922.18"


def test_estimativa_recusa_contrato_alheio_encerrado_ou_entrada_invalida(db, radar_sincronizado, usuarios):
    definir_premissas(db, usuarios["analista"])
    com = usuarios["comercial"]
    p = comercial.prospectar_do_radar(db, _publicado(db), com)
    comum = dict(prospect=p, valor_mensal=D("42715.00"), postos=POSTOS, usuario=com, hoje=HOJE)
    with pytest.raises(ErroComercial, match="não é deste prospect"):
        comercial.gerar_estimativa(db, publicado=_publicado(db, "020/2026"), **comum)
    with pytest.raises(ErroComercial, match="não está vigente"):
        comercial.gerar_estimativa(db, publicado=_publicado(db, "031/2024"), **comum)
    with pytest.raises(ErroComercial, match="maior que zero"):
        comercial.gerar_estimativa(db, publicado=_publicado(db), **(comum | {"valor_mensal": D("0")}))
    muitos = [comercial.PostoInformado(f"F{i}", Escala.E6X1, 1, D("1"), 6, D("44")) for i in range(7)]
    with pytest.raises(ErroComercial, match="até 6 grupos"):
        comercial.gerar_estimativa(db, publicado=_publicado(db), **(comum | {"postos": muitos}))
    with pytest.raises(ErroComercial, match="não opera o funil"):
        comercial.gerar_estimativa(db, publicado=_publicado(db), **(comum | {"usuario": usuarios["financeiro"]}))
    assert date.fromisoformat("2027-06-29") > HOJE
