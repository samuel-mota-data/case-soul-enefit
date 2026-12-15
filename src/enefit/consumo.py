"""Consumo: o que o grupo puxa da rede, já descontado o que o painel dele gerou.

A ideia do modelo: lembrar como foram os últimos dias do mesmo tipo e ajustar pelo que muda amanhã.
"""
import pandas as pd

from enefit.calendario import dia_de_descanso
from enefit.linha_de_base import ATRASO_MINIMO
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


def _por_dia(d: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por dia, uma coluna por produtor e hora."""
    chave = [d.datetime.dt.normalize().rename("dia"), d.prediction_unit_id, d.datetime.dt.hour.rename("hora")]
    return d.target.groupby(chave).first().unstack(["prediction_unit_id", "hora"]).asfreq("D")


def _para_linhas(d: pd.DataFrame, tabela: pd.DataFrame) -> pd.Series:
    chave = pd.MultiIndex.from_arrays([d.datetime.dt.normalize(), d.prediction_unit_id, d.datetime.dt.hour])
    return pd.Series(tabela.stack(["prediction_unit_id", "hora"]).reindex(chave).to_numpy(), index=d.index)


def mesma_hora(d: pd.DataFrame, vezes: int) -> pd.Series:
    """Média da mesma hora nos últimos `vezes` dias do mesmo tipo (útil ou descanso) já conhecidos, até D-2.

    Com vezes=1 é a linha de base, mas sabendo dos feriados.
    """
    dias = _por_dia(d)
    tipo = pd.Series(dia_de_descanso(pd.Series(dias.index)).to_numpy(), index=dias.index)
    partes = []
    for t in (0, 1):
        medias = dias[tipo == t].rolling(vezes, min_periods=1).mean()
        conhecidas = medias.reindex(dias.index).ffill(limit=10).shift(ATRASO_MINIMO, freq="D")
        partes.append(conhecidas.reindex(dias.index)[tipo == t])
    return _para_linhas(d, pd.concat(partes).sort_index())


def nivel_recente(d: pd.DataFrame, dias: int) -> pd.Series:
    """Consumo médio por hora do grupo nos últimos `dias` conhecidos, até D-2."""
    diario = _por_dia(d).T.groupby("prediction_unit_id").mean().T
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
