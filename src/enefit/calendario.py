"""Calendário da Estônia. É conhecido com antecedência, então pode entrar na previsão sem vazamento."""
import numpy as np
import pandas as pd
from dateutil.easter import easter

FIXOS = {(1, 1), (2, 24), (5, 1), (6, 23), (6, 24), (8, 20), (12, 24), (12, 25), (12, 26)}  # (mês, dia)
DEPOIS_DA_PASCOA = (-2, 0, 49)  # Sexta-feira Santa, Páscoa e Pentecostes


def feriados(anos) -> pd.DatetimeIndex:
    """Feriados nacionais de qualquer ano, calculados. Uma lista pronta deixaria de funcionar no ano seguinte."""
    datas = [pd.Timestamp(ano, mes, dia) for ano in anos for mes, dia in FIXOS]
    datas += [pd.Timestamp(easter(ano)) + pd.Timedelta(days=d) for ano in anos for d in DEPOIS_DA_PASCOA]
    return pd.DatetimeIndex(sorted(datas))


def dia_de_descanso(datas: pd.Series) -> pd.Series:
    """1 no fim de semana e no feriado, 0 no dia útil."""
    dias = datas.dt.normalize()
    return ((datas.dt.day_of_week >= 5) | dias.isin(feriados(dias.dt.year.dropna().astype(int).unique()))).astype(int)


def horas_de_luz(datas: pd.Series, latitude: pd.Series) -> pd.Series:
    """Do nascer ao pôr do sol, em horas. É astronomia: dá para saber com anos de antecedência, sem vazamento."""
    inclinacao = -np.radians(23.44) * np.cos(2 * np.pi * (datas.dt.day_of_year + 10) / 365.25)
    lat, horizonte = np.radians(latitude), np.radians(-0.833)  # -0,833: o sol "nasce" quando a borda dele aparece
    cosseno = (np.sin(horizonte) - np.sin(lat) * np.sin(inclinacao)) / (np.cos(lat) * np.cos(inclinacao))
    return 2 * np.degrees(np.arccos(cosseno.clip(-1, 1))) / 15
