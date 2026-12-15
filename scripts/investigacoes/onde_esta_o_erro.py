"""Em quais grupos de empresas o modelo do consumo mais erra? Só no período de escolha (dez/2021 a mai/2022)."""
import sys
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "src"))
from enefit import arvores, consumo  # noqa: E402
from enefit.linha_de_base import INICIO_DO_TESTE  # noqa: E402

UNIDADE = "prediction_unit_id"


def main():
    d = consumo.carregar()
    d = d[d.datetime < INICIO_DO_TESTE]
    mes = d.datetime.dt.to_period("M").astype(str)
    previsto = []
    for m in [m for m in sorted(mes.unique()) if m >= "2021-12"]:
        modelo = arvores.treinar(d[mes < m], consumo.COLUNAS, consumo.ESCALA)
        previsto.append(arvores.prever(modelo, d[mes == m], consumo.ESCALA))
    d["erro"] = (pd.concat(previsto) - d.target).abs()

    e = d[d.erro.notna() & (d.is_business == 1)]
    g = e.groupby(UNIDADE).agg(condado=("county", "first"), pontos=("eic_count", "median"), consumo=("target", "sum"), erro=("erro", "sum"))
    r = pd.DataFrame({"condado": g.condado, "pontos": g.pontos, "% do consumo": 100 * g.consumo / g.consumo.sum(),
                      "% do erro": 100 * g.erro / g.erro.sum(), "erro / consumo (%)": 100 * g.erro / g.consumo})
    r = r.sort_values("% do erro", ascending=False)
    print(r.head(8).round(1).to_string())

    pior = r.index[0]
    resto = g.drop(index=pior)
    igual_aos_outros = g.consumo[pior] * resto.erro.sum() / resto.consumo.sum()
    print(f"\nSe o grupo {pior} errasse na mesma proporção dos outros, o erro das empresas cairia {100 * (g.erro[pior] - igual_aos_outros) / g.erro.sum():.0f}%")
    x = d[d[UNIDADE] == pior].set_index("datetime")
    print(f"\nGrupo {pior}: consumo médio por hora, por semana, e número de pontos")
    print(x[["target", "eic_count"]].resample("W").mean().round(0).to_string())


if __name__ == "__main__":
    main()
