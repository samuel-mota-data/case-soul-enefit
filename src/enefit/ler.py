"""Lê as bases originais, sem alterar nada."""
from pathlib import Path

import pandas as pd

BRUTOS = Path(__file__).resolve().parents[2] / "dados" / "brutos"

ARQUIVOS = {
    "consumo": ("train.csv", ["datetime"]),
    "clientes": ("client.csv", ["date"]),
    "precos_luz": ("electricity_prices.csv", ["forecast_date", "origin_date"]),
    "precos_gas": ("gas_prices.csv", ["forecast_date", "origin_date"]),
    "tempo_previsto": ("forecast_weather.csv", ["origin_datetime", "forecast_datetime"]),
    "tempo_medido": ("historical_weather.csv", ["datetime"]),
    "pontos": ("weather_station_to_county_mapping.csv", []),
}


def ler(base: str, **opcoes) -> pd.DataFrame:
    arquivo, datas = ARQUIVOS[base]
    return pd.read_csv(BRUTOS / arquivo, parse_dates=datas, **opcoes)
