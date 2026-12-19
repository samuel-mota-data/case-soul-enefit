"""O feriado da Estônia se comporta como fim de semana no consumo das empresas?

Para cada feriado que cai em dia útil, compara o consumo das empresas com o dos mesmos dias da semana
e com o dos domingos, nas três semanas antes e depois.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.calendario import feriados  # noqa: E402
from enefit.ler import ler  # noqa: E402
from enefit.linha_de_base import INICIO_DO_TESTE, ultimo_do_mesmo_tipo as linha_base  # noqa: E402
from enefit.tratar import tirar_horas_vazias  # noqa: E402

FERIADOS = feriados([2021, 2022, 2023])
FERIADOS = FERIADOS[(FERIADOS >= "2021-09-01") & (FERIADOS < "2023-06-01")]  # o período da base


def main():
    d = tirar_horas_vazias(ler("consumo"))
    d["dia"] = d.datetime.dt.normalize()
    empresas = d[(d.is_business == 1) & (d.is_consumption == 1)].groupby("dia").target.sum() / 24
    linhas = []
    for f in FERIADOS[FERIADOS.day_of_week < 5]:
        perto = empresas[(abs(empresas.index - f) <= pd.Timedelta(days=21)) & ~empresas.index.isin(FERIADOS)]
        igual, domingo = perto[perto.index.day_of_week == f.day_of_week].mean(), perto[perto.index.day_of_week == 6].mean()
        linhas.append((f.date(), "seg ter qua qui sex".split()[f.day_of_week], empresas[f], igual, domingo))
    r = pd.DataFrame(linhas, columns=["feriado", "dia", "no_feriado", "dia_util_igual", "domingo"])
    r["queda_%"] = 100 * (1 - r.no_feriado / r.dia_util_igual)
    print(r.round(0).to_string(index=False))
    print("Média:", r[["no_feriado", "dia_util_igual", "domingo", "queda_%"]].mean().round(0).to_dict(), "\n")

    e = d[(d.is_business == 1) & (d.is_consumption == 1)].copy()
    e["erro"] = (d.target - linha_base(d)).abs()
    e = e[e.datetime >= INICIO_DO_TESTE].dropna()
    util = e.dia.dt.day_of_week < 5
    feriado = e.dia.isin(FERIADOS)
    print("Erro da linha de base no consumo das empresas, ano de teste")
    print("  dia útil comum:", round(e.erro[util & ~feriado].mean()), "| feriado em dia útil:", round(e.erro[util & feriado].mean()),
          "| dias:", e.dia[util & feriado].nunique(), "de", e.dia.nunique())


if __name__ == "__main__":
    main()
