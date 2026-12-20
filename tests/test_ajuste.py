import numpy as np
import pandas as pd

from enefit.ajuste import correcao, fator_das_festas, saldo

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


def test_o_aviso_das_festas_segue_o_calendario_e_so_vale_depois_do_inverno_em_que_foi_aprendido():
    dias = pd.to_datetime(["2021-12-24", "2022-12-22", "2022-12-23", "2022-12-31", "2023-01-01", "2023-01-02", "2023-01-09", "2023-01-10"])
    assert fator_das_festas(dias).tolist() == [1, 1, 0.83, 0.94, 0.94, 1.21, 1.21, 1]


def test_nas_festas_vale_o_aviso_e_a_correcao_fica_desligada():
    horas = pd.date_range("2022-12-15", "2023-01-15 23:00", freq="h")
    p = pd.DataFrame({"lado": 1, "is_business": 1, "datetime": horas, "target": 100_000.0, "linha_base": 0.0, "previsto": 90_000.0})
    s = saldo(p)
    assert np.isclose(do_dia(s.corrigiu, "2022-12-22"), 5)  # dia comum: metade do erro que se repete
    assert np.isclose(do_dia(s.corrigiu, "2022-12-24"), 90 * (0.83 - 1))  # festa: só o aviso, sem somar a correção
    assert np.isclose(do_dia(s.corrigiu, "2023-01-05"), 90 * (1.21 - 1))
    assert np.isclose(do_dia(s.corrigiu, "2023-01-10"), 5)
