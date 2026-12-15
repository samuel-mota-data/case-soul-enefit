"""Produção solar: os ingredientes e os dois modelos.

- Regressão linear: sol previsto x potência, com pesos para descanso, neve e rendimento recente. Serve de comparação.
- LightGBM (`arvores.py`) com as colunas de `COLUNAS`. É o modelo escolhido.
"""
import numpy as np
import pandas as pd

from enefit.calendario import horas_de_luz
from enefit.ler import ler
from enefit.linha_de_base import ATRASO_MINIMO
from enefit.montar import montar
from enefit.tratar import UNKNOWN

SOL = "surface_solar_radiation_downwards"
NEVE = "neve_96h"
MEMORIA = "rendimento_14d"
DIAS_DE_MEMORIA = 14  # escolhido em scripts/investigacoes/memoria_na_regressao.py

# O que o LightGBM enxerga. Cada entrada foi testada em scripts/investigacoes/lightgbm_producao.py e grupos_no_modelo.py.
COLUNAS = [
    SOL, "direct_solar_radiation", "cloudcover_total", "cloudcover_low", "temperature",  # tempo previsto
    "luz", "hora", "dia_de_descanso",  # calendário
    NEVE, MEMORIA,  # passado recente
    "installed_capacity", "is_business", "prediction_unit_id",  # quem é o produtor
]


def ingredientes(d: pd.DataFrame, sol: str = SOL, neve: str | None = NEVE, memoria: str | None = MEMORIA) -> np.ndarray:
    energia = d[sol] * d.installed_capacity
    colunas = [energia, energia * d.dia_de_descanso, d.installed_capacity, np.ones(len(d))]
    if neve:
        # log: o primeiro centímetro pesa mais que o décimo
        colunas.append(energia * np.log1p(d[neve]))
    if memoria:
        colunas.append(energia * d[memoria])
    return np.column_stack(colunas)


def prever(treino: pd.DataFrame, teste: pd.DataFrame, sol_treino: str = SOL, sol_teste: str = SOL, **opcoes) -> pd.Series:
    """Ajusta no treino e prevê o teste. A produção nunca é negativa. `opcoes` vai para `ingredientes`."""
    previsto = pd.Series(np.nan, index=teste.index)
    for quem, g in treino.groupby("is_business"):
        t = teste[teste.is_business == quem]
        pesos, *_ = np.linalg.lstsq(ingredientes(g, sol_treino, **opcoes), g.target, rcond=None)
        previsto[t.index] = ingredientes(t, sol_teste, **opcoes) @ pesos
    return previsto.clip(lower=0)


def rendimento_recente(d: pd.DataFrame, dias: int) -> pd.Series:
    """Quanto o sol rendeu no grupo nos últimos `dias` conhecidos: produção ÷ (sol previsto x potência).

    O dia mais novo é o D-2, o último completo às 11h da véspera. Sem histórico, usa a mediana do mesmo tipo de
    cliente naquele dia.
    """
    dia = d.datetime.dt.normalize()
    diario = pd.DataFrame({"grupo": d.prediction_unit_id, "dia": dia, "produziu": d.target, "energia": d[SOL] * d.installed_capacity})
    diario = diario.dropna().groupby(["dia", "grupo"])[["produziu", "energia"]].sum().unstack("grupo").asfreq("D")
    somas = diario.rolling(dias, min_periods=1).sum().shift(ATRASO_MINIMO, freq="D")
    rendimento = (somas["produziu"] / somas["energia"].where(somas["energia"] > 0)).stack().rename("rendimento")
    r = pd.DataFrame({"dia": dia, "grupo": d.prediction_unit_id}).join(rendimento, on=["dia", "grupo"]).rendimento
    return r.fillna(r.groupby([dia, d.is_business]).transform("median"))


def carregar() -> pd.DataFrame:
    """Tabela da produção com todos os ingredientes. Saem só as linhas sem previsão do tempo, sem cliente ou sem passado."""
    d = montar(is_consumption=0).dropna(subset=[SOL, NEVE, "installed_capacity"])
    pontos = ler("pontos").dropna(subset=["county"])
    latitude = pontos.groupby(pontos.county.astype(int)).latitude.mean()
    latitude[UNKNOWN] = pontos.latitude.mean()
    d["luz"] = horas_de_luz(d.datetime, d.county.map(latitude))
    return d.assign(**{MEMORIA: rendimento_recente(d, DIAS_DE_MEMORIA)}).dropna(subset=[MEMORIA])
