"""Regra inegociável 7 (LGPD): cifra em repouso e minimização de dados pessoais."""

import pytest
from cryptography.fernet import Fernet

from app.ingestao.privacidade import MARCA_CPF, mascarar_nome, ocultar_cpf, retirar_nomes
from app.ingestao.texto import montar_documento, trecho_esta_na_pagina
from app.servicos.cofre import Cofre, ErroDeCofre


def test_cifra_e_decifra_e_o_cifrado_nao_contem_o_original():
    cofre = Cofre(Fernet.generate_key().decode())
    original = b"FOLHA DE PAGAMENTO - Maria da Silva - 1.720,00"
    cifrado = cofre.cifrar(original)
    assert original not in cifrado and b"Maria" not in cifrado
    assert cofre.decifrar(cifrado) == original


def test_sem_chave_ou_com_chave_invalida_o_cofre_nao_abre():
    with pytest.raises(ErroDeCofre, match="FERNET_KEY não está configurada"):
        Cofre("")
    with pytest.raises(ErroDeCofre, match="FERNET_KEY inválida"):
        Cofre("chave-curta")


def test_chave_errada_nao_decifra():
    cifrado = Cofre(Fernet.generate_key().decode()).cifrar(b"segredo")
    with pytest.raises(ErroDeCofre, match="não pôde ser decifrado"):
        Cofre(Fernet.generate_key().decode()).decifrar(cifrado)


def test_troca_de_chave_a_nova_cifra_e_a_antiga_ainda_abre_o_acervo():
    antiga, nova = Fernet.generate_key().decode(), Fernet.generate_key().decode()
    acervo = Cofre(antiga).cifrar(b"documento antigo")
    rotacao = Cofre(f"{nova}, {antiga}")
    assert rotacao.decifrar(acervo) == b"documento antigo"
    recente = rotacao.cifrar(b"documento novo")
    assert Cofre(nova).decifrar(recente) == b"documento novo"
    with pytest.raises(ErroDeCofre):
        Cofre(antiga).decifrar(recente)


@pytest.mark.parametrize(
    "texto",
    ["CPF 123.456.789-09", "CPF: 123456789-09", "cpf 123.456.789 - 09", "matrícula 0101 52998224725 servente"],
)
def test_cpf_e_trocado_por_marca(texto):
    limpo = ocultar_cpf(texto)
    assert MARCA_CPF in limpo
    assert "789" not in limpo and "52998224725" not in limpo


def test_o_que_nao_e_cpf_fica_como_esta():
    texto = "CNPJ 11.222.333/0001-81 valor 12.345.678,90 telefone 96991234567 NF 00012345678 contrato 012/2026"
    assert ocultar_cpf(texto) == texto


def test_mascara_o_nome_para_iniciais():
    assert mascarar_nome("Maria Aparecida de Souza") == "M. A. S."
    assert mascarar_nome("  josé   dos santos ") == "J. S."
    assert mascarar_nome("  ") == "—"


def test_retira_nomes_de_dentro_de_um_trecho():
    trecho = "0103 DEUSA MARIA DOS SANTOS [CPF] Servente 1.720,00"
    assert retirar_nomes(trecho, ["Deusa Maria dos Santos"]) == "0103 D. M. S. [CPF] Servente 1.720,00"
    assert retirar_nomes(None, ["Ana"]) is None
    # o nome mais longo sai primeiro, para não sobrar pedaço
    assert retirar_nomes("Ana Beatriz Lima e Ana Beatriz", ["Ana Beatriz", "Ana Beatriz Lima"]) == "A. B. L. e A. B."


def test_trecho_e_conferido_na_pagina_citada():
    paginas = ["CLÁUSULA PRIMEIRA\nO valor mensal é de R$ 42.715,00.", "CLÁUSULA SÉTIMA — reajuste pelo IPCA"]
    assert trecho_esta_na_pagina("o valor   mensal é de r$ 42.715,00", 1, paginas)  # caixa e espaços não importam
    assert not trecho_esta_na_pagina("O valor mensal é de R$ 42.715,00", 2, paginas)  # página errada
    assert not trecho_esta_na_pagina("O valor mensal é de R$ 99.999,00", 1, paginas)  # trecho inventado
    assert not trecho_esta_na_pagina("reajuste pelo IPCA", 3, paginas)  # página que não existe
    assert not trecho_esta_na_pagina(None, 1, paginas) and not trecho_esta_na_pagina("x", None, paginas)


def test_documento_vai_para_a_ia_com_a_marca_de_cada_pagina():
    texto = montar_documento(["primeira", "segunda"])
    assert texto.startswith("<documento>\n=== PÁGINA 1 ===\nprimeira") and "=== PÁGINA 2 ===\nsegunda" in texto
    assert texto.endswith("</documento>")
