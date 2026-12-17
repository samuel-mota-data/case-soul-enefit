"""Consumo: o que o grupo puxa da rede, já descontado o que o painel dele gerou.

A ideia do modelo: lembrar como foram os últimos dias do mesmo tipo e ajustar pelo que muda amanhã.
"""
import pandas as pd

from enefit.linha_de_base import ATRASO_MINIMO, mesma_hora, por_dia
from enefit.montar import montar
from enefit.producao import SOL

DIAS_LEMBRADOS = 3  # do mesmo tipo: útil ou descanso
ESCALA = "nivel_7d"  # o modelo prevê o consumo em relação ao nível dos últimos 7 dias
# Cada entrada foi testada em scripts/investigacoes/lightgbm_consumo.py.
COLUNAS = [
    "temperature", SOL, "mudou_frio", "mudou_sol",  # tempo previsto, e o que muda em relação aos dias lembrados
    "hora", "dia_de_descanso",
    "ritmo",  # como a mesma hora foi nos dias lembrados, em relação ao nível
    "is_business", "kw_por_ponto",
]


def nivel_recente(d: pd.DataFrame, dias: int) -> pd.Series:
    """Consumo médio por hora do grupo nos últimos `dias` conhecidos, até D-2."""
    diario = por_dia(d).T.groupby("prediction_unit_id").mean().T
    medias = diario.rolling(dias, min_periods=1).mean().shift(ATRASO_MINIMO, freq="D").stack()
    chave = pd.MultiIndex.from_arrays([d.datetime.dt.normalize(), d.prediction_unit_id])
    return pd.Series(medias.reindex(chave).to_numpy(), index=d.index)


def carregar() -> pd.DataFrame:
    """Tabela do consumo com todos os ingredientes."""
    d = montar(is_consumption=1).dropna(subset=[SOL, "installed_capacity"])
    lembrado = mesma_hora(d, DIAS_LEMBRADOS)
    d[ESCALA] = nivel_recente(d, 7)
    d["ritmo"] = lembrado / d[ESCALA].where(d[ESCALA] > 0)
    d["kw_por_ponto"] = d.installed_capacity / d.eic_count
    for nome, coluna in {"mudou_frio": "temperature", "mudou_sol": SOL}.items():
        d[nome] = d[coluna] - mesma_hora(d.assign(target=d[coluna]), DIAS_LEMBRADOS)
    return d.dropna(subset=["ritmo", "mudou_frio", "mudou_sol"])
