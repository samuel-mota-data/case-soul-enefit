"""Os dois modelos juntos: produção e consumo."""
import pandas as pd

from enefit import arvores, consumo, producao
from enefit.linha_de_base import regua

MODELOS = {0: (producao, "installed_capacity"), 1: (consumo, consumo.ESCALA)}


def carregar() -> dict[int, pd.DataFrame]:
    """Uma tabela para cada modelo: 0 = produção, 1 = consumo. Já vem com a linha de base, para comparar."""
    tabelas = {}
    for lado, (modulo, _) in MODELOS.items():
        d = modulo.carregar()
        tabelas[lado] = d.assign(regua=regua(d), lado=lado)
    return tabelas


def treinar_e_prever(tabelas: dict[int, pd.DataFrame], inicio: str, fim: str) -> pd.DataFrame:
    """Treina com tudo antes de `inicio` e prevê de `inicio` até antes de `fim`."""
    partes = []
    for lado, (modulo, escala) in MODELOS.items():
        d = tabelas[lado]
        treino, alvo = d[d.datetime < inicio], d[(d.datetime >= inicio) & (d.datetime < fim)]
        modelo = arvores.treinar(treino, modulo.COLUNAS, escala)
        partes.append(alvo.assign(previsto=arvores.prever(modelo, alvo, escala)))
    colunas = ["lado", "datetime", "prediction_unit_id", "county", "is_business", "product_type", "target", "regua", "previsto"]
    return pd.concat([p[colunas] for p in partes], ignore_index=True)
