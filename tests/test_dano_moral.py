"""A leitura do dano moral em sentenças inventadas: nenhum texto, nome ou número daqui vem de processo real."""

import pandas as pd
import pytest

from jusparser import DanoMoral, ler_dano_moral, ler_tabela

RELATORIO = "Vistos. A autora diz que seu nome foi negativado sem dívida e pede danos morais de R$ 50.000,00. Decido. "

CASOS = {
    "valor_no_dispositivo": (
        "Ante o exposto, JULGO PROCEDENTE o pedido para declarar inexigível o débito de R$ 1.234,56 e condenar a ré "
        "ao pagamento de R$ 8.000,00 a título de danos morais. Condeno a ré em custas e honorários de R$ 1.500,00.",
        DanoMoral(True, 8000, None, "dispositivo"),
    ),
    "valor_por_extenso": (
        "Diante do exposto, julgo procedente o pedido e condeno a ré a pagar dez mil reais por danos morais.",
        DanoMoral(True, 10000, None, "dispositivo"),
    ),
    "outra_verba_antes": (
        "Posto isso, julgo procedente a ação e condeno a ré a restituir R$ 3.000,00 por dano material e a pagar "
        "indenização por dano moral de R$ 5.000,00, sob pena de multa diária de R$ 500,00.",
        DanoMoral(True, 5000, None, "dispositivo"),
    ),
    "salarios_minimos": (
        "Isto posto, julgo procedente o pedido e condeno o réu a indenizar o dano moral em dez salários mínimos.",
        DanoMoral(True, None, 10, "salario minimo"),
    ),
    "negado_na_parcial": (
        "Ante o exposto, julgo parcialmente procedente o pedido para declarar inexigível o débito de R$ 900,00. "
        "Improcedente o pedido de danos morais.",
        DanoMoral(False, via="negado"),
    ),
    "improcedente": (
        "Ante o exposto, JULGO IMPROCEDENTE o pedido. Condeno a autora em custas e honorários de R$ 2.000,00.",
        DanoMoral(False, via="improcedente"),
    ),
    "acordo": (
        "Ante o exposto, homologo o acordo celebrado entre as partes, pelo valor de R$ 4.000,00, e julgo extinto o "
        "processo.",
        DanoMoral(False, via="homologacao"),
    ),
    "valor_so_na_fundamentacao": (
        "Há dano moral, e fixo a indenização em R$ 6.000,00. Ante o exposto, julgo procedente o pedido e condeno a ré "
        "a pagar indenização por dano moral, no montante acima indicado.",
        DanoMoral(True, 6000, None, "fundamentacao"),
    ),
}


@pytest.mark.parametrize(("sentenca", "esperado"), CASOS.values(), ids=CASOS)
def test_ler_dano_moral(sentenca, esperado):
    assert ler_dano_moral(RELATORIO + sentenca) == esperado


@pytest.mark.parametrize("texto", [None, "", "Vistos. Manifeste-se a parte."])
def test_sem_dispositivo(texto):
    assert ler_dano_moral(texto) == DanoMoral(False, via="sem dispositivo")


def test_ler_tabela_mantem_a_entrada_e_deixa_vazia_a_linha_sem_texto():
    sentenca, _ = CASOS["valor_no_dispositivo"]
    tabela = pd.DataFrame({"id_processo": ["a", "b"], "decisao": [sentenca, None]}, index=[7, 9])
    lida = ler_tabela(tabela)
    assert list(tabela.columns) == ["id_processo", "decisao"]
    assert list(lida.index) == [7, 9]
    assert lida.loc[7, "dano_moral_condena"]
    assert lida.loc[7, "dano_moral_valor"] == 8000
    assert lida.loc[9, ["dano_moral_condena", "dano_moral_valor", "dano_moral_via"]].isna().all()


def test_ler_tabela_vazia():
    lida = ler_tabela(pd.DataFrame({"julgado": pd.Series(dtype="string")}), coluna="julgado")
    assert lida.empty
    assert "dano_moral_valor" in lida.columns
