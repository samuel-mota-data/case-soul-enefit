"""Compara o modelo da produção solar com a linha de base, nas mesmas linhas do ano de teste."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from enefit.linha_de_base import INICIO_DO_TESTE, regua  # noqa: E402
from enefit.montar import montar  # noqa: E402
from enefit.producao import NEVE, SOL, prever  # noqa: E402


def main():
    d = montar(is_consumption=0)
    d["regua"] = regua(d)
    d = d.dropna(subset=[SOL, NEVE, "installed_capacity"])
    treino, teste = d[d.datetime < INICIO_DO_TESTE], d[(d.datetime >= INICIO_DO_TESTE) & d.regua.notna()]
    erro = pd.DataFrame({"regua": teste.regua, "modelo": prever(treino, teste)}).sub(teste.target, axis=0).abs()
    print(f"Treino: {len(treino):,} linhas | Teste: {len(teste):,} linhas | valor médio {teste.target.mean():.1f}\n")
    quem = teste.is_business.map({0: "residência", 1: "empresa"})
    r = pd.concat([erro.mean().rename("GERAL").to_frame().T, erro.groupby(quem).mean(), erro.groupby(teste.datetime.dt.to_period("M").astype(str)).mean()])
    print(r.assign(**{"melhora_%": 100 * (1 - r.modelo / r.regua)}).round(1).to_string())


if __name__ == "__main__":
    main()
