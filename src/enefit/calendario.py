"""Calendário da Estônia. É conhecido com antecedência, então pode entrar na previsão sem vazamento."""
import pandas as pd

# Feriados nacionais de set/2021 a mai/2023, incluindo os móveis (Sexta-feira Santa, Páscoa e Pentecostes).
FERIADOS = pd.to_datetime([
    "2021-12-24", "2021-12-25", "2021-12-26", "2022-01-01", "2022-02-24", "2022-04-15", "2022-04-17", "2022-05-01",
    "2022-06-05", "2022-06-23", "2022-06-24", "2022-08-20", "2022-12-24", "2022-12-25", "2022-12-26", "2023-01-01",
    "2023-02-24", "2023-04-07", "2023-04-09", "2023-05-01", "2023-05-28",
])


def dia_de_descanso(datas: pd.Series) -> pd.Series:
    """1 no fim de semana e no feriado, 0 no dia útil."""
    return ((datas.dt.day_of_week >= 5) | datas.dt.normalize().isin(FERIADOS)).astype(int)
