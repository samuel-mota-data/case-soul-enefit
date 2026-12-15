"""Monta a tabela do modelo: uma linha por grupo e hora, só com o que já se conhecia às 11h da véspera.

O `data_block_id` do Kaggle diz o que estava disponível junto. Para prever o dia D:
- a previsão do tempo é a da madrugada de D-1;
- a base de clientes é a de D-2;
- a neve é a medida nas 96 horas até as 10h de D-1;
- os preços são os de D-1 (os de D ainda não saíram às 11h).
"""
from pathlib import Path

import pandas as pd

from enefit import tratar
from enefit.calendario import dia_de_descanso, horas_de_luz
from enefit.ler import BRUTOS, ler

PROCESSADOS = BRUTOS.parent / "processados"
GRUPO = ["county", "is_business", "product_type"]
HORAS_DE_NEVE = 96  # escolhido em scripts/investigacoes/neve_na_regressao.py


def tempo_previsto() -> pd.DataFrame:
    """Previsão do tempo por condado. Fica guardada em dados/processados, porque demora para montar."""
    guardado = PROCESSADOS / "tempo_previsto.parquet"
    if not guardado.exists():
        guardado.parent.mkdir(parents=True, exist_ok=True)
        tratar.tempo_por_condado(ler("tempo_previsto"), ler("pontos")).to_parquet(guardado)
    return pd.read_parquet(guardado)


def tempo_medido() -> pd.DataFrame:
    """O tempo que aconteceu, por condado. Serve para entender causas e erros.

    O tempo do dia previsto nunca entra na previsão, porque às 11h da véspera ele ainda não existe.
    O que já passou pode entrar: ver `neve_acumulada`.
    """
    medido = ler("tempo_medido").drop(columns=["data_block_id", "winddirection_10m"])
    return tratar.tempo_por_condado(medido, ler("pontos"), hora=["datetime"])


def neve_acumulada(medido: pd.DataFrame, horas: int) -> pd.DataFrame:
    """Neve medida (cm) nas últimas `horas`, até as 10h da véspera: a última medição que já chegou às 11h.

    Devolve uma linha por condado e dia previsto.
    """
    soma = medido.set_index("datetime").sort_index().groupby("county").snowfall.rolling(f"{horas}h").sum().reset_index()
    soma = soma[soma.datetime.dt.hour == 10]
    return pd.DataFrame({"county": soma.county, "dia": soma.datetime.dt.normalize() + pd.Timedelta(days=1), "neve": soma.snowfall})


def montar(is_consumption: int) -> pd.DataFrame:
    """1 = o que o grupo puxa da rede; 0 = o que manda para ela."""
    d = tratar.tirar_horas_vazias(ler("consumo").query("is_consumption == @is_consumption"))
    clientes = ler("clientes")[[*GRUPO, "data_block_id", "eic_count", "installed_capacity"]]
    tempo = tempo_previsto().rename(columns={"forecast_datetime": "datetime"}).drop(columns=["origin_datetime", "hours_ahead"])
    # No fim do horário de verão a 3h se repete. O consumo dessa hora já saiu, então basta ficar com a primeira.
    tempo = tempo.drop_duplicates(["county", "data_block_id", "datetime"])
    d = d.merge(clientes, on=[*GRUPO, "data_block_id"], how="left", validate="many_to_one")
    d = d.merge(tempo, on=["county", "data_block_id", "datetime"], how="left", validate="many_to_one")
    neve = neve_acumulada(tempo_medido(), HORAS_DE_NEVE).rename(columns={"neve": f"neve_{HORAS_DE_NEVE}h"})
    d = d.assign(dia=d.datetime.dt.normalize()).merge(neve, on=["county", "dia"], how="left", validate="many_to_one").drop(columns="dia")
    pontos = ler("pontos").dropna(subset=["county"])
    latitude = pontos.groupby(pontos.county.astype(int)).latitude.mean()
    latitude[tratar.UNKNOWN] = pontos.latitude.mean()
    d["luz"] = horas_de_luz(d.datetime, d.county.map(latitude))
    return d.assign(hora=d.datetime.dt.hour, mes=d.datetime.dt.month, dia_de_descanso=dia_de_descanso(d.datetime))
