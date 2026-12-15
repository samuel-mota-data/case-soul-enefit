"""Mede produção e consumo juntos no ano de teste, treinando de novo a cada mês, como seria em uso real.

Guarda as previsões em dados/processados/previsoes_teste.parquet.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from enefit import previsao  # noqa: E402
from enefit.montar import PROCESSADOS  # noqa: E402


def main():
    tabelas = previsao.carregar()
    meses = pd.period_range("2022-06", "2023-05", freq="M")
    unico = previsao.treinar_e_prever(tabelas, "2022-06-01", "2023-06-01")
    mensal = pd.concat([previsao.treinar_e_prever(tabelas, str(m.start_time), str((m + 1).start_time)) for m in meses], ignore_index=True)
    mensal.to_parquet(PROCESSADOS / "previsoes_teste.parquet")

    chave = ["lado", "datetime", "prediction_unit_id"]
    p = unico.merge(mensal[[*chave, "previsto"]], on=chave, suffixes=("_unico", "_mensal"), validate="one_to_one").dropna()
    erro = pd.DataFrame({"regua": p.regua, "modelo": p.previsto_unico, "modelo_mensal": p.previsto_mensal}).sub(p.target, axis=0).abs()
    lado = p.lado.map({0: "produção", 1: "consumo"})
    quem = p.is_business.map({0: "residência", 1: "empresa"})
    print(f"{len(p):,} linhas, valor médio {p.target.mean():.1f}")
    print(pd.concat([erro.mean().rename("TUDO").to_frame().T, erro.groupby(lado).mean(), erro.groupby(lado + " " + quem).mean()]).round(1).to_string())
    print("\n" + erro.groupby([lado, p.datetime.dt.to_period("M")]).mean().round(1).to_string())


if __name__ == "__main__":
    main()
