"""LightGBM: muitas árvores pequenas, cada uma corrigindo o erro das anteriores.

Prevê o valor dividido por uma escala do grupo e depois multiplica de volta. Assim ele não precisa aprender de novo
quando o grupo cresce. Na produção, a escala é a potência instalada. O peso de cada linha é a própria escala, para o
erro ser o mesmo da linha de base.
"""
import lightgbm as lgb
import pandas as pd

CATEGORIAS = ["prediction_unit_id"]  # é um nome, não uma quantidade
PADRAO = {"objective": "mae", "learning_rate": 0.05, "num_leaves": 31, "min_data_in_leaf": 200, "verbose": -1, "seed": 0}


def _entrada(d: pd.DataFrame, colunas: list[str]) -> pd.DataFrame:
    return d[colunas].astype({c: "category" for c in CATEGORIAS if c in colunas})


def treinar(treino: pd.DataFrame, colunas: list[str], escala: str = "installed_capacity", arvores: int = 200, **opcoes) -> lgb.Booster:
    dados = lgb.Dataset(_entrada(treino, colunas), treino.target / treino[escala], weight=treino[escala])
    return lgb.train(PADRAO | opcoes, dados, num_boost_round=arvores)


def prever(modelo: lgb.Booster, teste: pd.DataFrame, escala: str = "installed_capacity") -> pd.Series:
    """O valor nunca é negativo. Produtor que não estava no treino entra como desconhecido."""
    relativo = pd.Series(modelo.predict(_entrada(teste, modelo.feature_name())), index=teste.index)
    return (relativo * teste[escala]).clip(lower=0)
