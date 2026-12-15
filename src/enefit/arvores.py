"""LightGBM: muitas árvores pequenas, cada uma corrigindo o erro das anteriores.

Prevê quanto cada kW instalado produz e multiplica pela potência do grupo. Assim ele não precisa aprender de novo
cada vez que os clientes instalam mais painéis. O peso de cada linha é a potência, para o erro ser o mesmo da linha de base.
"""
import lightgbm as lgb
import pandas as pd

CATEGORIAS = ["prediction_unit_id"]  # é um nome, não uma quantidade
PADRAO = {"objective": "mae", "learning_rate": 0.05, "num_leaves": 31, "min_data_in_leaf": 200, "verbose": -1, "seed": 0}


def _entrada(d: pd.DataFrame, colunas: list[str]) -> pd.DataFrame:
    return d[colunas].astype({c: "category" for c in CATEGORIAS if c in colunas})


def treinar(treino: pd.DataFrame, colunas: list[str], arvores: int = 200, **opcoes) -> lgb.Booster:
    dados = lgb.Dataset(_entrada(treino, colunas), treino.target / treino.installed_capacity, weight=treino.installed_capacity)
    return lgb.train(PADRAO | opcoes, dados, num_boost_round=arvores)


def prever(modelo: lgb.Booster, teste: pd.DataFrame) -> pd.Series:
    """A produção nunca é negativa. Produtor que não estava no treino entra como desconhecido."""
    por_kw = pd.Series(modelo.predict(_entrada(teste, modelo.feature_name())), index=teste.index)
    return (por_kw * teste.installed_capacity).clip(lower=0)
