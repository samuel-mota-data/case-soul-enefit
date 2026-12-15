"""Existem tipos de produtor além de empresa e residência? E a neve pesa diferente conforme o tamanho?

A base não traz cliente por cliente: traz 69 grupos (condado x empresa ou residência x contrato). O tamanho aqui é a
potência média por ponto do grupo. Tudo com o tempo MEDIDO e só no período de escolha (set/2021 a mai/2022).

1. Efeito da neve dos 3 dias antes por tamanho e por tipo, cada grupo comparado com ele mesmo.
2. k-médias dos grupos só pelo comportamento da produção; depois olhamos quem caiu em cada um.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from neve import SOL  # noqa: E402
from periodos_do_ano import INICIO_DO_TESTE, k_medias  # noqa: E402

from enefit.montar import montar, tempo_medido  # noqa: E402

UNIDADE = "prediction_unit_id"


def carregar():
    """Horas com sol medido, com a produção por kW e a neve dos 3 dias antes."""
    t = tempo_medido().sort_values(["county", "datetime"])
    t["neve_3d"] = t.groupby("county").snowfall.transform(lambda s: s.shift(1).rolling(72).sum())
    d = montar(0)[[UNIDADE, "county", "datetime", "target", "is_business", "product_type", "installed_capacity", "eic_count", "dia_de_descanso", "hora"]]
    d = d[d.datetime < INICIO_DO_TESTE].merge(t[["county", "datetime", SOL, "neve_3d"]], on=["county", "datetime"], validate="many_to_one").dropna()
    d = d[d[SOL] > 20]
    d["por_kw"], d["mes"] = d.target / d.installed_capacity, d.datetime.dt.to_period("M").astype(str)
    d["energia"] = d[SOL] * d.installed_capacity / 1000
    d["faixa"] = pd.cut(d[SOL], [20, 40, 60, 80, 110, 150, 200, 260, 330, 420, 1000])
    d["com_neve"] = np.select([d.neve_3d <= 0.05, d.neve_3d > 1], [0, 1], -1)
    return d


def efeito(x, coluna, minimo=1):
    """Diferença (%) entre coluna = 1 e coluna = 0, com a mesma unidade, o mesmo sol e o mesmo mês."""
    c = x[x[coluna] >= 0].groupby([UNIDADE, "faixa", "mes", coluna], observed=True).por_kw.agg(["mean", "size"]).unstack(coluna).dropna()
    if len(c) < minimo:
        return np.nan
    peso = c["size"].min(axis=1)
    zero, um = [(c["mean"][n] * peso).sum() / peso.sum() for n in (0, 1)]
    return 100 * (um / zero - 1)


def perfil(d):
    u = d.groupby(UNIDADE).agg(empresa=("is_business", "first"), potencia=("installed_capacity", "median"),
                               produziu=("target", "sum"), energia=("energia", "sum"), horas=("target", "size"))
    u["kw_por_ponto"] = (d.installed_capacity / d.eic_count).groupby(d[UNIDADE]).median()
    u["rende"] = u.produziu / u.energia
    for nome, coluna in {"neve": "com_neve", "descanso": "dia_de_descanso"}.items():
        u[nome] = pd.Series({unidade: efeito(x, coluna, minimo=5) for unidade, x in d.groupby(UNIDADE)})
    return u


def main():
    d = carregar()
    u = perfil(d)
    print("1. EFEITO DA NEVE (mesmo produtor, mesmo sol medido, mesmo mês)")
    inverno = d[d.datetime >= "2021-11-01"]
    d["tamanho"] = pd.cut(d[UNIDADE].map(u.kw_por_ponto), [0, 12, 30, 1000], labels=["até 12 kW", "12 a 30 kW", "mais de 30 kW"])
    inverno = d.loc[inverno.index]
    for quem, x in inverno.groupby(inverno.is_business.map({0: "residência", 1: "empresa"})):
        print(f"  {quem:10s} {efeito(x, 'com_neve'):+.0f}%", {t: f"{efeito(g, 'com_neve'):+.0f}% ({g[UNIDADE].nunique()} grupos)" for t, g in x.groupby("tamanho", observed=True)})

    print("\n2. GRUPOS PELO COMPORTAMENTO (rendimento, efeito da neve, efeito do descanso)")
    b = u.dropna(subset=["rende", "neve", "descanso"])
    colunas = ["rende", "neve", "descanso"]
    x = b[colunas].clip(b[colunas].quantile(0.05), b[colunas].quantile(0.95), axis=1)
    x = ((x - x.mean()) / x.std()).to_numpy()
    print(f"  {len(b)} dos {len(u)} produtores têm neve suficiente para comparar")
    for k in (2, 3, 4):
        grupo = ((x[:, None] - k_medias(x, k)) ** 2).sum(2).argmin(1)
        r = b.assign(grupo=grupo).groupby("grupo").agg(produtores=("empresa", "size"), empresas=("empresa", "sum"), kw_por_ponto=("kw_por_ponto", "median"),
                                                     potencia=("potencia", "median"), rende=("rende", "median"), neve=("neve", "median"), descanso=("descanso", "median"))
        print(f"\n  k = {k}\n" + r.round(2).to_string())
    print("\nCorrelação com o tamanho (log kW por ponto):", b[colunas].corrwith(np.log(b.kw_por_ponto)).round(2).to_dict())


if __name__ == "__main__":
    main()
