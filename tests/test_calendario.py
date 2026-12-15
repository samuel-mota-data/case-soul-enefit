import pandas as pd

from enefit.calendario import dia_de_descanso, feriados


def test_fim_de_semana_e_feriado_sao_descanso_e_dia_util_nao():
    horas = pd.Series(pd.to_datetime([
        "2022-02-22 14:00",  # terça comum
        "2022-02-24 14:00",  # quinta, Dia da Independência
        "2022-02-26 00:00",  # sábado
        "2022-02-27 23:00",  # domingo
    ]))
    assert dia_de_descanso(horas).tolist() == [0, 1, 1, 1]


def test_feriados_calculados_batem_com_a_lista_conferida():
    """Lista conferida nas fontes do DIARIO.md, para o período da base."""
    conferida = [
        "2021-12-24", "2021-12-25", "2021-12-26", "2022-01-01", "2022-02-24", "2022-04-15", "2022-04-17", "2022-05-01",
        "2022-06-05", "2022-06-23", "2022-06-24", "2022-08-20", "2022-12-24", "2022-12-25", "2022-12-26", "2023-01-01",
        "2023-02-24", "2023-04-07", "2023-04-09", "2023-05-01", "2023-05-28",
    ]
    calculados = feriados([2021, 2022, 2023])
    no_periodo = calculados[(calculados >= "2021-09-01") & (calculados < "2023-06-01")]
    assert list(no_periodo) == list(pd.to_datetime(conferida))


def test_feriado_funciona_em_ano_que_nao_esta_na_base():
    """Ao vivo, o modelo vai ver anos novos. 24/02/2027 é uma quarta-feira e feriado nacional."""
    assert list(dia_de_descanso(pd.Series(pd.to_datetime(["2027-02-24 10:00", "2027-02-25 10:00"])))) == [1, 0]
