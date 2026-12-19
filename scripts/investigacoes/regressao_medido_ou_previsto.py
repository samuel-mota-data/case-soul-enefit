"""Na produção solar, a regressão deve aprender com o sol medido ou com o previsto?

Ajusta de set/2021 a mai/2022 e mede de jun/2022 a mai/2023. Na hora de prever, só existe o sol previsto.
A linha "impossível na vida real" usa o sol medido também na previsão: mostra quanto se perde porque a previsão
do tempo erra.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.linha_de_base import INICIO_DO_TESTE, ultimo_do_mesmo_tipo as linha_base  # noqa: E402
from enefit.montar import montar, tempo_medido  # noqa: E402
from enefit.producao import SOL as PREVISTO, prever  # noqa: E402

MEDIDO = "shortwave_radiation"


def main():
    d = montar(0)
    d["linha_base"] = linha_base(d)
    d = d.merge(tempo_medido()[["county", "datetime", MEDIDO]], on=["county", "datetime"], how="left", validate="many_to_one")
    d = d.dropna(subset=[PREVISTO, MEDIDO, "installed_capacity", "target"])
    treino, teste = d[d.datetime < INICIO_DO_TESTE], d[d.datetime >= INICIO_DO_TESTE].dropna(subset=["linha_base"])
    print(f"Ajuste: {len(treino):,} linhas | Teste: {len(teste):,} linhas | valor médio {teste.target.mean():.1f}\n")
    previsoes = {
        "linha de base": teste.linha_base,
        "aprende com o MEDIDO, prevê com o previsto": prever(treino, teste, MEDIDO, PREVISTO, neve=None, memoria=None),
        "aprende com o PREVISTO, prevê com o previsto": prever(treino, teste, PREVISTO, PREVISTO, neve=None, memoria=None),
        "impossível na vida real: medido nos dois": prever(treino, teste, MEDIDO, MEDIDO, neve=None, memoria=None),
    }
    erro = pd.DataFrame({n: (teste.target - p).abs() for n, p in previsoes.items()})
    quem = teste.is_business.map({0: "residência", 1: "empresa"})
    print(pd.concat([erro.mean().rename("GERAL").to_frame().T, erro.groupby(quem).mean()]).T.round(1).to_string())
    print("\nPor mês\n", erro.groupby(teste.datetime.dt.to_period("M")).mean().round(0).T.to_string())
    vies = pd.DataFrame({n: p - teste.target for n, p in previsoes.items()})
    print("\nErro com sinal (positivo = prevê a mais)\n", vies.mean().round(1).to_string())


if __name__ == "__main__":
    main()
