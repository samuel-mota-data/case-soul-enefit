"""Modelo da produção solar: regressão linear, uma para empresas e outra para residências.

Ingredientes: sol previsto x potência instalada, com pesos extras para o dia de descanso e para a neve recente.
"""
import numpy as np
import pandas as pd

SOL = "surface_solar_radiation_downwards"
NEVE = "neve_96h"


def ingredientes(d: pd.DataFrame, sol: str = SOL, neve: str | None = NEVE) -> np.ndarray:
    energia = d[sol] * d.installed_capacity
    colunas = [energia, energia * d.dia_de_descanso, d.installed_capacity, np.ones(len(d))]
    if neve:
        # log: o primeiro centímetro pesa mais que o décimo
        colunas.append(energia * np.log1p(d[neve]))
    return np.column_stack(colunas)


def prever(treino: pd.DataFrame, teste: pd.DataFrame, sol_treino: str = SOL, sol_teste: str = SOL, neve: str | None = NEVE) -> pd.Series:
    """Ajusta no treino e prevê o teste. A produção nunca é negativa."""
    previsto = pd.Series(np.nan, index=teste.index)
    for quem, g in treino.groupby("is_business"):
        t = teste[teste.is_business == quem]
        pesos, *_ = np.linalg.lstsq(ingredientes(g, sol_treino, neve), g.target, rcond=None)
        previsto[t.index] = ingredientes(t, sol_teste, neve) @ pesos
    return previsto.clip(lower=0)
