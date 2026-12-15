"""Mede o erro de copiar 2 dias antes (A) e 7 dias antes (B), nas mesmas linhas."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from enefit.ler import ler  # noqa: E402
from enefit.linha_de_base import copiar  # noqa: E402
from enefit.tratar import tirar_horas_vazias  # noqa: E402

COPIAS = {"A_2_dias": 2, "B_7_dias": 7}


def erros(d):
    """Erro médio (MAE), e quanto ele pesa sobre o valor médio."""
    r = {c: (d.target - d[c]).abs().mean() for c in COPIAS}
    return pd.Series({**r, "valor_medio": d.target.mean(), **{f"{c}_%": 100 * v / d.target.mean() for c, v in r.items()}})


def main():
    d = tirar_horas_vazias(ler("consumo"))
    total = len(d)
    d = d.assign(**{nome: copiar(d, dias) for nome, dias in COPIAS.items()}).dropna(subset=list(COPIAS))
    print(f"Linhas comparadas: {len(d):,} de {total:,} (as outras não têm as duas cópias)")
    print(f"Período: {d.datetime.min()} a {d.datetime.max()}\n")
    d["quem"] = d.is_business.map({0: "residência", 1: "empresa"})
    d["sentido"] = d.is_consumption.map({0: "manda", 1: "puxa"})
    d["fim_de_semana"] = d.datetime.dt.day_of_week >= 5
    d["dia"] = d.datetime.dt.day_of_week.map(dict(enumerate("seg ter qua qui sex sáb dom".split())))
    print("GERAL\n", erros(d).round(1).to_string(), "\n")
    for por in (["sentido"], ["quem", "sentido"]):
        print(d.groupby(por)[["target", *COPIAS]].apply(erros).round(1).to_string(), "\n")
    empresas = d[(d.is_business == 1) & (d.is_consumption == 1)]
    print("EMPRESAS, PUXA, POR DIA\n", empresas.groupby("dia")[["target", *COPIAS]].apply(erros).round(1).loc["seg ter qua qui sex sáb dom".split()].to_string(), "\n")
    print("POR MÊS\n", d.groupby([d.datetime.dt.strftime("%Y-%m"), "sentido"])[["target", *COPIAS]].apply(erros)[list(COPIAS)].round(1).unstack().to_string())


if __name__ == "__main__":
    main()
