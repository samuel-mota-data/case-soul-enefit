import numpy as np
import pandas as pd

from enefit.ajuste import correcao, saldo

HORAS = pd.date_range("2022-01-01", periods=24 * 20, freq="h")
REAL = pd.Series(100.0, index=HORAS)


def com_erro(erro_por_dia: dict[str, float]) -> pd.Series:
    """Uma previsão que acerta tudo, menos nos dias pedidos."""
    previsto = REAL.copy()
    for dia, erro in erro_por_dia.items():
        previsto[previsto.index.normalize() == dia] += erro
    return previsto


def do_dia(s: pd.Series, dia: str) -> float:
    valores = s[s.index.normalize() == dia].unique()
    assert len(valores) == 1
    return valores[0]


def test_dois_dias_para_o_mesmo_lado_descontam_metade_no_segundo_dia_depois():
    tirar = correcao(REAL, com_erro({"2022-01-05": -4, "2022-01-06": -8}))
    assert do_dia(tirar, "2022-01-07") == 0  # às 11h do dia 6, o dia 6 ainda não acabou
    assert do_dia(tirar, "2022-01-08") == -3  # metade da média de -4 e -8: a previsão sobe 3


def test_um_dia_so_ou_lados_trocados_nao_corrigem():
    assert (correcao(REAL, com_erro({"2022-01-05": -4})) == 0).all()
    assert (correcao(REAL, com_erro({"2022-01-05": -4, "2022-01-06": 8})) == 0).all()


def test_a_correcao_nao_espia_a_vespera_nem_o_proprio_dia():
    previsto = com_erro({"2022-01-05": -4, "2022-01-06": -8})
    estragado = REAL.where(REAL.index < "2022-01-07", 9999.0)
    antes, depois = correcao(REAL, previsto), correcao(estragado, previsto)
    assert do_dia(antes, "2022-01-08") == do_dia(depois, "2022-01-08") == -3
    assert do_dia(depois, "2022-01-10") != do_dia(antes, "2022-01-10")  # controle: aqui o estrago já podia ser visto


def test_o_saldo_corrige_so_pelas_empresas():
    def linhas(lado, empresa, previsto):
        return pd.DataFrame({"lado": lado, "is_business": empresa, "datetime": HORAS, "target": REAL.to_numpy() * 1000,
                             "linha_base": 0.0, "previsto": previsto.to_numpy() * 1000})
    certo, errado = REAL, com_erro({"2022-01-05": -4, "2022-01-06": -8})
    so_casas = saldo(pd.concat([linhas(1, 1, certo), linhas(1, 0, errado), linhas(0, 1, errado)]))
    so_empresas = saldo(pd.concat([linhas(1, 1, errado), linhas(1, 0, certo), linhas(0, 1, certo)]))
    assert (so_casas.corrigiu == 0).all()
    assert np.isclose(do_dia(so_empresas.previsto - so_empresas.sem_correcao, "2022-01-08"), 3)
