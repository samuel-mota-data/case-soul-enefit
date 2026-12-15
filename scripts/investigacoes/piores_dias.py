"""Os dias em que o modelo mais errou: o que aconteceu de diferente neles?

Usa as previsões guardadas por scripts/medir_tudo.py. Aqui só se entende o erro; nada é escolhido por este resultado.
"""
import sys
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]
from enefit.calendario import dia_de_descanso, feriados  # noqa: E402
from enefit.ler import ler  # noqa: E402
from enefit.montar import PROCESSADOS, tempo_previsto  # noqa: E402
from simular_ao_vivo import saldo  # noqa: E402

UM_DIA = pd.Timedelta(days=1)


def main():
    s = saldo()
    erro = (s.previsto - s.target).abs().groupby(s.index.normalize()).mean()
    piores = erro.sort_values(ascending=False).head(5).index

    p = pd.read_parquet(PROCESSADOS / "previsoes_teste.parquet").dropna()
    p["grupo"] = p.lado.map({0: "sol ", 1: "consumo "}) + p.is_business.map({0: "casas", 1: "empresas"})
    p["erro"], p["dia"] = (p.previsto - p.target) / 1000, p.datetime.dt.normalize()
    grupos = p.groupby(["dia", "datetime", "grupo"]).erro.sum().unstack().groupby("dia").mean()

    previsto = tempo_previsto().groupby("forecast_datetime").surface_solar_radiation_downwards.mean()
    medido = ler("tempo_medido", usecols=["datetime", "shortwave_radiation"]).groupby("datetime").shortwave_radiation.mean()
    sol = pd.DataFrame({"sol previsto": previsto.groupby(previsto.index.normalize()).mean(), "sol medido": medido.groupby(medido.index.normalize()).mean()})
    print("Os 5 piores dias: erro do saldo e, por grupo, previsto menos real (MWh por hora)")
    print(erro.rename("saldo").to_frame().join(grupos).join(sol).loc[piores].round(1).to_string())

    dias = pd.Series(erro.index, index=erro.index)
    util, feriado = dia_de_descanso(dias) == 0, feriados([2022, 2023])
    tipo = pd.Series("fim de semana", index=erro.index).mask(util, "dia útil comum").mask(dias.isin(feriado), "feriado")
    tipo = tipo.mask(util & (dias - UM_DIA).isin(feriado), "dia útil depois de feriado").mask(util & (dias + UM_DIA).isin(feriado), "véspera de feriado, dia útil")
    print("\nErro por tipo de dia")
    print(erro.groupby(tipo).agg(["mean", "size"]).round(1).to_string())


if __name__ == "__main__":
    main()
