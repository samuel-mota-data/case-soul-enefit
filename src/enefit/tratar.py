"""Os cinco tratamentos decididos em 15/12/2026. O porquê de cada um está no DIARIO.md."""
import pandas as pd


def tirar_horas_vazias(consumo: pd.DataFrame) -> pd.DataFrame:
    """1. Na mudança do horário de verão o consumo vem vazio. Tiramos a linha, não inventamos valor."""
    return consumo.dropna(subset=["target"]).reset_index(drop=True)


# 2. O pico de 4.000 €/MWh em 17/08/2022 é real. Fica como está: não há código aqui de propósito.


def radiacao(tempo: pd.DataFrame, zerar_negativos: bool = False) -> pd.DataFrame:
    """3. Versão 1: a radiação prevista fica como veio. Versão 2 (teste): negativo vira zero."""
    if not zerar_negativos:
        return tempo
    colunas = ["direct_solar_radiation", "surface_solar_radiation_downwards"]
    return tempo.assign(**{c: tempo[c].clip(lower=0) for c in colunas})


def tempo_por_condado(tempo: pd.DataFrame, pontos: pd.DataFrame) -> pd.DataFrame:
    """4. Usa só os pontos com condado e tira a média deles, por condado e hora prevista."""
    # As coordenadas vêm com ruído de ponto flutuante (57.6 x 57.599998): arredondar antes de juntar.
    def chave(df):
        return df.assign(latitude=df.latitude.round(1), longitude=df.longitude.round(1))

    com_condado = chave(pontos.dropna(subset=["county"]))[["latitude", "longitude", "county"]]
    junto = chave(tempo).merge(com_condado.astype({"county": int}), on=["latitude", "longitude"])
    por = ["county", "origin_datetime", "forecast_datetime", "hours_ahead", "data_block_id"]
    return junto.drop(columns=["latitude", "longitude"]).groupby(por, as_index=False).mean()


def precos_no_horario_da_estonia(precos: pd.DataFrame) -> pd.DataFrame:
    """5. A base de preços está no relógio da bolsa (Europa Central), 1 hora atrás da Estônia."""
    return precos.assign(forecast_date=precos.forecast_date + pd.Timedelta(hours=1))
