"""Muitas colunas de passado, a ideia do 1º lugar do Kaggle: dar ao modelo vários dias para lembrar, e deixar ele escolher.

Só entra o que se conhece às 11h da véspera: o consumo e a produção vão até D-2, o preço até D-1, e o tempo medido até D-2.
As quantidades de energia entram divididas pela potência, para a unidade grande e a pequena ficarem na mesma medida.
"""
import numpy as np
import pandas as pd

from enefit.calendario import feriados
from enefit.ler import ler
from enefit.linha_de_base import ATRASO_MINIMO
from enefit.montar import tempo_medido
from enefit.producao import SOL
from enefit.tratar import precos_no_horario_da_estonia, tirar_horas_vazias

TEMPO = [
    "temperature", "dewpoint", "cloudcover_high", "cloudcover_low", "cloudcover_mid", "cloudcover_total",
    "10_metre_u_wind_component", "10_metre_v_wind_component", "direct_solar_radiation", SOL, "snowfall", "total_precipitation",
]
DIAS_DO_PROPRIO = (2, 3, 4, 5, 6, 7, 8, 14)
DIAS_DO_OUTRO = (2, 3, 7)  # na tabela do consumo, o outro é a produção; e vice-versa


def _em_tabela(d: pd.DataFrame, valor: str) -> pd.DataFrame:
    """Uma linha por dia, uma coluna por unidade e hora."""
    chave = [d.datetime.dt.normalize().rename("dia"), d.prediction_unit_id, d.datetime.dt.hour.rename("hora")]
    return d[valor].groupby(chave).first().unstack(["prediction_unit_id", "hora"]).asfreq("D")


def _da_hora(d: pd.DataFrame, t: pd.DataFrame) -> np.ndarray:
    chave = pd.MultiIndex.from_arrays([d.datetime.dt.normalize(), d.prediction_unit_id, d.hora])
    return t.stack(["prediction_unit_id", "hora"]).reindex(chave).to_numpy(np.float32)


def _do_dia(d: pd.DataFrame, t: pd.DataFrame) -> np.ndarray:
    chave = pd.MultiIndex.from_arrays([d.datetime.dt.normalize(), d.prediction_unit_id])
    return t.stack().reindex(chave).to_numpy(np.float32)


def _atrasar(t: pd.DataFrame, dias: int) -> pd.DataFrame:
    if dias < ATRASO_MINIMO:
        raise ValueError(f"{dias} dia(s) antes é vazamento: o valor ainda não existe às 11h.")
    return t.shift(dias, freq="D")


def _energia(d: pd.DataFrame, t: pd.DataFrame, nome: str, dias: tuple[int, ...]) -> dict[str, np.ndarray]:
    """A mesma hora em dias que já passaram, a média e o sobe e desce dos últimos 7 e 14 dias, e o total de cada dia."""
    c = {f"{nome}_{n}d": _da_hora(d, _atrasar(t, n)) for n in dias}
    for janela in (7, 14):
        ultimos = t.rolling(janela, min_periods=max(2, janela // 3))
        c[f"{nome}_media_{janela}d"] = _da_hora(d, _atrasar(ultimos.mean(), ATRASO_MINIMO))
        c[f"{nome}_desvio_{janela}d"] = _da_hora(d, _atrasar(ultimos.std(), ATRASO_MINIMO))
    dia = t.T.groupby("prediction_unit_id").mean().T
    for n in (2, 3, 7):
        c[f"{nome}_dia_{n}d"] = _do_dia(d, _atrasar(dia, n))
    c[f"{nome}_dia_media_7d"] = _do_dia(d, _atrasar(dia.rolling(7, min_periods=2).mean(), ATRASO_MINIMO))
    return {k: v / d.installed_capacity.to_numpy(np.float32) for k, v in c.items()}


def _tempo(d: pd.DataFrame, coluna: str, nome: str) -> dict[str, np.ndarray]:
    """A previsão do tempo dos dias lembrados, o que muda amanhã, e as horas vizinhas."""
    t = _em_tabela(d, coluna)
    dia = t.T.groupby("prediction_unit_id")
    media, maior = dia.mean().T, dia.max().T
    c = {f"{nome}_{n}d": _da_hora(d, _atrasar(t, n)) for n in (2, 3, 7)}
    c[f"{nome}_muda"] = d[coluna].to_numpy(np.float32) - c[f"{nome}_2d"]
    c[f"{nome}_dia"], c[f"{nome}_dia_maior"] = _do_dia(d, media), _do_dia(d, maior)
    c[f"{nome}_dia_muda"] = _do_dia(d, media - _atrasar(media.rolling(7, min_periods=2).mean(), ATRASO_MINIMO))
    horas = t.T.groupby("prediction_unit_id")
    c[f"{nome}_hora_antes"], c[f"{nome}_hora_depois"] = _da_hora(d, horas.shift(1).T), _da_hora(d, horas.shift(-1).T)
    return c


def colunas_do_passado(d: pd.DataFrame, lado: int, medicoes: pd.DataFrame | None = None) -> pd.DataFrame:
    """Devolve só as colunas novas, na mesma ordem de linhas de `d`. `lado`: 0 = produção, 1 = consumo."""
    medicoes = tirar_horas_vazias(ler("consumo")) if medicoes is None else medicoes
    proprio, outro = (_em_tabela(medicoes[medicoes.is_consumption == x], "target") for x in (lado, 1 - lado))
    c = _energia(d, proprio, "proprio", DIAS_DO_PROPRIO) | _energia(d, outro, "outro", DIAS_DO_OUTRO)
    for coluna, nome in ((SOL, "sol"), ("temperature", "temperatura"), ("direct_solar_radiation", "sol_direto")):
        c |= _tempo(d, coluna, nome)
    producao = "proprio" if lado == 0 else "outro"
    for n in (2, 7):
        c[f"rendeu_{n}d"] = c[f"{producao}_{n}d"] / (c[f"sol_{n}d"] + 20)  # + 20 para não dividir por quase zero à noite
    c["parte_direta"] = d.direct_solar_radiation / (d[SOL] + 1)  # céu limpo ou céu branco? Ideia do 2º lugar
    c["sol_e_frio"] = d[SOL] / (d.temperature + 273.15)  # painel frio rende mais. Ideia do 1º lugar

    medido = tempo_medido()[["county", "datetime", "temperature", "shortwave_radiation", "cloudcover_total"]].drop_duplicates(["county", "datetime"])
    medido = d[["county", "datetime"]].merge(medido.assign(datetime=medido.datetime + pd.Timedelta(days=ATRASO_MINIMO)), on=["county", "datetime"], how="left")
    c |= {f"medido_{x}_2d": medido[x].to_numpy() for x in ("temperature", "shortwave_radiation", "cloudcover_total")}
    preco = precos_no_horario_da_estonia(ler("precos_luz")).drop_duplicates("forecast_date").set_index("forecast_date").euros_per_mwh
    c["preco_vespera"] = (d.datetime - pd.Timedelta(days=1)).map(preco)

    dia = d.datetime.dt.normalize()
    folga = feriados(sorted({a + n for a in d.datetime.dt.year.unique() for n in (-1, 0, 1)}))
    c["dia_semana"] = d.datetime.dt.day_of_week
    c |= {nome: (dia + pd.Timedelta(days=n)).isin(folga) for nome, n in (("feriado", 0), ("vespera_de_feriado", 1), ("depois_de_feriado", -1))}
    return pd.DataFrame({k: np.asarray(v, dtype=np.float32) for k, v in c.items()}, index=d.index)
