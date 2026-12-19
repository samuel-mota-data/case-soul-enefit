"""Os dois modelos juntos: produção e consumo.

Cada lado é a média simples de um LightGBM e de três redes GRU. Os dois recebem as mesmas colunas e preveem a mesma
coisa (o valor dividido pela escala do grupo). Juntar ajuda porque, em parte das horas, um erra para cima e o outro
para baixo. Escolhido na validação, antes de olhar o ano de teste: scripts/investigacoes/rede_neural.py.
"""
import pandas as pd

from enefit import arvores, consumo, producao, rede
from enefit.linha_de_base import linha_base

MODELOS = {0: (producao, "installed_capacity"), 1: (consumo, consumo.ESCALA)}
REDES = 3  # cada rede começa de pesos sorteados; a média de três tira a sorte do sorteio


class Conjunto:
    """LightGBM + média de `redes` GRU, para um lado (produção ou consumo)."""

    def __init__(self, treino: pd.DataFrame, colunas: list[str], escala: str, redes: int = REDES):
        self.escala = escala
        self.arvores = arvores.treinar(treino, colunas, escala)
        self.redes = [rede.Modelo(treino, colunas, escala, semente=s) for s in range(redes)]

    def prever(self, d: pd.DataFrame) -> pd.DataFrame:
        """Devolve as três colunas: o LightGBM, a GRU e a média dos dois, que é a previsão em uso."""
        lightgbm = arvores.prever(self.arvores, d, self.escala)
        if not self.redes:  # redes=0: só o LightGBM, para estudos rápidos
            return pd.DataFrame({"lightgbm": lightgbm, "gru": float("nan"), "previsto": lightgbm})
        gru = sum(m.prever(d) for m in self.redes) / len(self.redes)
        return pd.DataFrame({"lightgbm": lightgbm, "gru": gru, "previsto": (lightgbm + gru) / 2})


def carregar() -> dict[int, pd.DataFrame]:
    """Uma tabela para cada modelo: 0 = produção, 1 = consumo. Já vem com a linha de base, para comparar."""
    tabelas = {}
    for lado, (modulo, _) in MODELOS.items():
        d = modulo.carregar()
        tabelas[lado] = d.assign(linha_base=linha_base(d), lado=lado)
    return tabelas


def treinar(tabelas: dict[int, pd.DataFrame], ate: str, redes: int = REDES) -> dict[int, Conjunto]:
    """Treina os dois lados com tudo o que veio antes de `ate`."""
    return {lado: Conjunto(tabelas[lado][tabelas[lado].datetime < ate], modulo.COLUNAS, escala, redes)
            for lado, (modulo, escala) in MODELOS.items()}


COLUNAS_DE_SAIDA = ["lado", "datetime", "prediction_unit_id", "county", "is_business", "product_type", "target", "linha_base"]


def prever(modelos: dict[int, Conjunto], tabelas: dict[int, pd.DataFrame], inicio: str, fim: str) -> pd.DataFrame:
    """Prevê de `inicio` até antes de `fim`, nos dois lados."""
    partes = []
    for lado, modelo in modelos.items():
        d = tabelas[lado]
        alvo = d[(d.datetime >= inicio) & (d.datetime < fim)]
        partes.append(pd.concat([alvo[COLUNAS_DE_SAIDA], modelo.prever(alvo)], axis=1))
    return pd.concat(partes, ignore_index=True)


def treinar_e_prever(tabelas: dict[int, pd.DataFrame], inicio: str, fim: str, redes: int = REDES) -> pd.DataFrame:
    """Treina com tudo antes de `inicio` e prevê de `inicio` até antes de `fim`."""
    return prever(treinar(tabelas, inicio, redes), tabelas, inicio, fim)
