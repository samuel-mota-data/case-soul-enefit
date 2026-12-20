"""Quanto o consumo das casas muda quando o tempo muda em relação aos três dias lembrados? Só set/2021 a mai/2022.

`mudou_frio` (°C) e `mudou_sol` (W/m²) são uma subtração: a previsão do tempo para a hora, menos a média dela nos três dias lembrados.
Precisa de dados/processados/tabela_1.parquet (enefit.servico).
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.consumo import ESCALA  # noqa: E402
from enefit.linha_de_base import INICIO_DO_TESTE  # noqa: E402
from enefit.montar import PROCESSADOS  # noqa: E402
from enefit.producao import SOL  # noqa: E402


def efeito(d: pd.DataFrame, coluna: str, cortes: list[float]) -> pd.DataFrame:
    g = d.groupby(pd.cut(d[coluna], cortes), observed=True)
    return pd.DataFrame({"dias": g.datetime.agg(lambda x: x.dt.normalize().nunique()), "consumo a mais ou a menos (%)": (g.target.sum() / g.lembrado.sum() - 1) * 100}).round(1)


def main():
    d = pd.read_parquet(PROCESSADOS / "tabela_1.parquet")
    d["lembrado"] = d.ritmo * d[ESCALA]
    hora = d.datetime.dt.hour

    um = d[(d.prediction_unit_id == 0) & (d.datetime == "2021-12-06 13:00")].iloc[0]
    print("A conta de uma hora: unidade 0 (casas), 6 de dezembro de 2021, 13h")
    for nome, coluna, mudou in (("frio, °C", "temperature", "mudou_frio"), ("sol, W/m²", SOL, "mudou_sol")):
        print(f"  {nome}: {um[coluna]:.1f} previsto, {um[coluna] - um[mudou]:.1f} nos dias lembrados, mudou {um[mudou]:+.1f}")

    casas = d[(d.is_business == 0) & (d.lembrado > 0) & (d.datetime < INICIO_DO_TESTE)]
    noite, dia = casas[(hora >= 22) | (hora <= 5)], casas[hora.between(10, 15)]
    print("\nMudança no frio, das 22h às 5h (°C)\n" + efeito(noite, "mudou_frio", [-40, -5, -2, 2, 5, 40]).to_string())
    print("\nMudança no sol, das 10h às 15h (W/m²)\n" + efeito(dia, "mudou_sol", [-900, -150, -50, 50, 150, 900]).to_string())
    parecidos = dia[dia.mudou_frio.abs() <= 2]
    print("\nO mesmo, só quando o frio quase não mudou (até 2 °C)\n" + efeito(parecidos, "mudou_sol", [-900, -150, -50, 50, 150, 900]).to_string())


if __name__ == "__main__":
    main()
