import pandas as pd

from enefit.calendario import dia_de_descanso


def test_fim_de_semana_e_feriado_sao_descanso_e_dia_util_nao():
    horas = pd.Series(pd.to_datetime([
        "2022-02-22 14:00",  # terça comum
        "2022-02-24 14:00",  # quinta, Dia da Independência
        "2022-02-26 00:00",  # sábado
        "2022-02-27 23:00",  # domingo
    ]))
    assert dia_de_descanso(horas).tolist() == [0, 1, 1, 1]
