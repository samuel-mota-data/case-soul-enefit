"""Mede, nas mesmas linhas, o erro de copiar 2 dias antes, 7 dias antes, o último dia do mesmo tipo e a linha de base."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from enefit.ler import ler  # noqa: E402
from enefit.linha_de_base import INICIO_DO_TESTE, copiar, linha_base, ultimo_do_mesmo_tipo  # noqa: E402
from enefit.tratar import tirar_horas_vazias  # noqa: E402

INICIO_DAS_PROVAS = pd.Timestamp("2021-12-01")
PREVISOES = {"2_dias": lambda d: copiar(d, 2), "7_dias": lambda d: copiar(d, 7), "mesmo_tipo": ultimo_do_mesmo_tipo, "linha_base": linha_base}


def erros(d):
    """Erro médio (MAE), e quanto ele pesa sobre o valor médio."""
    r = {c: (d.target - d[c]).abs().mean() for c in PREVISOES}
    return pd.Series({**r, "valor_medio": d.target.mean(), **{f"{c}_%": 100 * v / d.target.mean() for c, v in r.items()}})


def main():
    d = tirar_horas_vazias(ler("consumo"))
    d = d.assign(**{nome: prever(d) for nome, prever in PREVISOES.items()})
    # A linha de base foi escolhida neste período. O ano de teste, logo abaixo, só confere.
    provas = d[(d.datetime >= INICIO_DAS_PROVAS) & (d.datetime < INICIO_DO_TESTE)].dropna(subset=list(PREVISOES))
    print("NAS SEIS PROVAS, dez/2021 a mai/2022\n", erros(provas)[list(PREVISOES)].round(1).to_string(), "\n")
    d = d[d.datetime >= INICIO_DO_TESTE]
    total = len(d)
    d = d.dropna(subset=list(PREVISOES))
    print(f"Linhas comparadas: {len(d):,} de {total:,} (as outras não têm o dia a copiar)")
    print(f"Período: {d.datetime.min()} a {d.datetime.max()}\n")
    d["quem"] = d.is_business.map({0: "residência", 1: "empresa"})
    d["sentido"] = d.is_consumption.map({0: "manda", 1: "puxa"})
    d["dia"] = d.datetime.dt.day_of_week.map(dict(enumerate("seg ter qua qui sex sáb dom".split())))
    print("GERAL\n", erros(d).round(1).to_string(), "\n")
    for por in (["sentido"], ["quem", "sentido"]):
        print(d.groupby(por)[["target", *PREVISOES]].apply(erros).round(1).to_string(), "\n")
    empresas = d[(d.is_business == 1) & (d.is_consumption == 1)]
    print("EMPRESAS, PUXA, POR DIA\n", empresas.groupby("dia")[["target", *PREVISOES]].apply(erros).round(1).loc["seg ter qua qui sex sáb dom".split()].to_string(), "\n")
    print("POR MÊS\n", d.groupby([d.datetime.dt.strftime("%Y-%m"), "sentido"])[["target", *PREVISOES]].apply(erros)[list(PREVISOES)].round(1).unstack().to_string())


if __name__ == "__main__":
    main()
