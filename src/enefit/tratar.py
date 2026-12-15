"""Os tratamentos decididos na leitura das bases. O porquê de cada um está no DIARIO.md."""
import pandas as pd

UNKNOWN = 12  # condado sem localização na base
HORA_PREVISTA = ["origin_datetime", "forecast_datetime", "hours_ahead", "data_block_id"]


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


def tempo_por_condado(tempo: pd.DataFrame, pontos: pd.DataFrame, hora: list[str] = HORA_PREVISTA) -> pd.DataFrame:
    """4. Usa só os pontos com condado e tira a média deles, por condado e hora.

    6. O condado 12 não tem ponto: recebe a média simples de todos os pontos com condado.
    """
    # As coordenadas vêm com ruído de ponto flutuante (57.6 x 57.599998): arredondar antes de juntar.
    def chave(df):
        return df.assign(latitude=df.latitude.round(1), longitude=df.longitude.round(1))

    com_condado = chave(pontos.dropna(subset=["county"]))[["latitude", "longitude", "county"]]
    junto = chave(tempo).merge(com_condado.astype({"county": int}), on=["latitude", "longitude"])
    junto = junto.drop(columns=["latitude", "longitude"])
    condados = junto.groupby(["county", *hora], as_index=False).mean()
    pais = junto.drop(columns="county").groupby(hora, as_index=False).mean().assign(county=UNKNOWN)
    return pd.concat([condados, pais], ignore_index=True)[condados.columns]


def precos_no_horario_da_estonia(precos: pd.DataFrame) -> pd.DataFrame:
    """5. A base de preços está no relógio da bolsa (Europa Central), 1 hora atrás da Estônia."""
    return precos.assign(forecast_date=precos.forecast_date + pd.Timedelta(hours=1))
