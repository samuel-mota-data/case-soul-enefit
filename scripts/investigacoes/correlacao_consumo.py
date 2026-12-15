"""O que anda junto com o consumo, e o que continua quando a situação é igual?

Consumo aqui é o que o cliente puxa da rede, já descontado o que o painel dele gerou.
Usa o tempo MEDIDO e o preço em vigor em cada hora, só no período de escolha (set/2021 a mai/2022).
Cada produtor é medido em relação à própria média do mês (1 = consumo médio), para juntar grupos de tamanhos diferentes.

O preço tem um controle natural: quem tem contrato Spot paga o preço da hora, quem tem preço Fixo não.
Se o preço fosse causa, só o Spot deveria reagir.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.ler import ler  # noqa: E402
from enefit.linha_de_base import INICIO_DO_TESTE  # noqa: E402
from enefit.montar import montar, tempo_medido  # noqa: E402
from enefit.tratar import precos_no_horario_da_estonia  # noqa: E402

CONTRATO = {0: "Combinado", 1: "Fixo", 2: "Serviço geral", 3: "Spot"}
FATORES = {"temperature": "temperatura", "shortwave_radiation": "sol", "dia_de_descanso": "dia de descanso", "euros_per_mwh": "preço da luz"}


def sem(x, grupos):
    """Tira de cada valor a média do seu grupo. Sobra a diferença entre situações comparáveis."""
    return x - x.groupby(grupos, observed=True).transform("mean")


def carregar():
    fixas = ["prediction_unit_id", "county", "datetime", "target", "is_business", "product_type", "installed_capacity", "eic_count", "hora", "dia_de_descanso"]
    d = montar(1)[fixas]
    d = d[d.datetime < INICIO_DO_TESTE]
    d = d.merge(tempo_medido()[["county", "datetime", "temperature", "shortwave_radiation"]], on=["county", "datetime"], how="left", validate="many_to_one")
    preco = precos_no_horario_da_estonia(ler("precos_luz")).rename(columns={"forecast_date": "datetime"})[["datetime", "euros_per_mwh"]]
    d = d.merge(preco, on="datetime", how="left", validate="many_to_one").dropna()
    d["mes"] = d.datetime.dt.to_period("M").astype(str)
    d["consumo"] = d.target / d.groupby(["prediction_unit_id", "mes"]).target.transform("mean")
    d["frio"] = pd.cut(d.temperature, [-40, -10, -6, -3, 0, 3, 6, 9, 12, 16, 40])
    d["faixa_sol"] = pd.cut(d.shortwave_radiation, [-1, 0.5, 20, 60, 120, 200, 300, 450, 1000])
    return d.replace([np.inf, -np.inf], np.nan).dropna()


def main():
    d = carregar()
    situacao = [d.prediction_unit_id, d.mes, d.hora]
    iguais = {
        "temperature": [*situacao, d.dia_de_descanso, d.faixa_sol],
        "shortwave_radiation": [*situacao, d.dia_de_descanso, d.frio],
        "dia_de_descanso": [*situacao, d.frio, d.faixa_sol],
        "euros_per_mwh": [*situacao, d.dia_de_descanso, d.frio, d.faixa_sol],
    }
    quem = d.is_business.map({0: "residência", 1: "empresa"})
    r = {}
    for coluna, nome in FATORES.items():
        a, b = sem(d[coluna], iguais[coluna]), sem(d.consumo, iguais[coluna])
        for q in ("empresa", "residência"):
            k = quem == q
            r[(nome, q)] = {"tudo junto": d[coluna][k].corr(d.consumo[k]), "situação igual": a[k].corr(b[k])}
    print(f"{len(d):,} linhas")
    print(pd.DataFrame(r).T.round(2).to_string())

    print("\nPreço x consumo em situação igual, por contrato (correlação e efeito de +100 €/MWh)")
    a, b = sem(d.euros_per_mwh, iguais["euros_per_mwh"]), sem(d.consumo, iguais["euros_per_mwh"])
    for (q, c), k in d.groupby([quem, d.product_type.map(CONTRATO)]).groups.items():
        print(f"  {q:10s} {c:14s} {a[k].corr(b[k]):+.2f} | {100 * 100 * (a[k] * b[k]).sum() / (a[k] ** 2).sum():+.1f}%")

    print("\nConsumo por faixa de frio, à noite e em dia útil (100 = média do produtor no período)")
    n = d[(d.shortwave_radiation < 1) & (d.dia_de_descanso == 0)].copy()
    n["rel"] = 100 * n.target / n.eic_count / n.groupby("prediction_unit_id").target.transform("mean") * n.groupby("prediction_unit_id").eic_count.transform("mean")
    print(n.groupby(["frio", quem[n.index]], observed=True).rel.mean().unstack().round(0).to_string())

    print("\nSol x consumo entre 10h e 15h, em dia útil (100 = sem sol forte, mesmo produtor e mês)")
    m = d[d.hora.between(10, 15) & (d.dia_de_descanso == 0)].copy()
    m["rel"] = 100 * (1 + sem(m.consumo, [m.prediction_unit_id, m.mes, m.hora]))
    print(m.groupby(["faixa_sol", quem[m.index]], observed=True).rel.mean().unstack().round(0).to_string())


if __name__ == "__main__":
    main()
