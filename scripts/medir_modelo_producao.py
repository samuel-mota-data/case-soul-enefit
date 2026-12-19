"""Compara os modelos da produção solar com a linha de base, nas mesmas linhas do ano de teste.

`lightgbm_mensal` treina de novo a cada mês com tudo o que já passou, como seria em uso real.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from enefit import arvores, producao  # noqa: E402
from enefit.linha_de_base import INICIO_DO_TESTE, linha_base  # noqa: E402


def main():
    d = producao.carregar()
    d["linha_base"], d["mes_ano"] = linha_base(d), d.datetime.dt.to_period("M").astype(str)
    treino, teste = d[d.datetime < INICIO_DO_TESTE], d[(d.datetime >= INICIO_DO_TESTE) & d.linha_base.notna()]

    def lightgbm(antes, depois):
        return arvores.prever(arvores.treinar(antes, producao.COLUNAS), depois)

    previsto = pd.DataFrame({
        "linha_base": teste.linha_base,
        "regressao": producao.prever(treino, teste),
        "lightgbm": lightgbm(treino, teste),
        "lightgbm_mensal": pd.concat([lightgbm(d[d.mes_ano < m], g) for m, g in teste.groupby("mes_ano")]),
    })
    erro = previsto.sub(teste.target, axis=0).abs()
    print(f"Treino: {len(treino):,} linhas | Teste: {len(teste):,} linhas | valor médio {teste.target.mean():.1f}\n")
    quem = teste.is_business.map({0: "residência", 1: "empresa"})
    r = pd.concat([erro.mean().rename("GERAL").to_frame().T, erro.groupby(quem).mean(), erro.groupby(teste.mes_ano).mean()])
    print(r.assign(**{"melhora_%": 100 * (1 - r.lightgbm / r.linha_base)}).round(1).to_string())
    print("\nErro com sinal (positivo = prevê a mais)\n" + previsto.sub(teste.target, axis=0).mean().round(1).to_string())


if __name__ == "__main__":
    main()
