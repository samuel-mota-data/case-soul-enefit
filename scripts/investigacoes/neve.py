"""A neve diminui a produção porque o sol fica mais fraco, ou porque cobre o painel?

Tudo com o tempo MEDIDO, de nov/2021 a mar/2022 (o inverno do período de escolha), só nas horas com sol.
1. Neve caindo agora x sol medido: e quando a quantidade de nuvem é a mesma?
2. Neve dos últimos dias x produção: e quando o sol medido é o mesmo?
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.montar import montar, tempo_medido  # noqa: E402

SOL = "shortwave_radiation"
INICIO, FIM = "2021-11-01", "2022-04-01"


def sem(x, grupos):
    """Tira de cada valor a média do seu grupo. Sobra a diferença entre situações comparáveis."""
    return x - x.groupby(grupos, observed=True).transform("mean")


def tempo_com_neve_acumulada():
    t = tempo_medido().sort_values(["county", "datetime"])
    t["frio"] = pd.cut(t.temperature, [-40, -5, -2, 0, 2, 5, 40])
    for dias in (1, 3, 7):
        # só as horas anteriores: a neve desta hora fica de fora
        t[f"neve_{dias}d"] = t.groupby("county").snowfall.transform(lambda s: s.shift(1).rolling(24 * dias).sum())
    t = t[(t.datetime >= INICIO) & (t.datetime < FIM)]
    return t.assign(hora=t.datetime.dt.hour, mes=t.datetime.dt.to_period("M").astype(str))


def main():
    t = tempo_com_neve_acumulada()
    dia = t[t[SOL] > 20].copy()
    nuvem = pd.cut(dia.cloudcover_total, [-1, 20, 40, 60, 80, 90, 95, 99, 100])
    print(f"1. NEVE x SOL MEDIDO ({len(dia):,} horas com sol)")
    for nome, coluna in {"caindo agora": "snowfall", "caída nos 3 dias antes": "neve_3d"}.items():
        print(f"  {nome:24s} tudo junto {dia[coluna].corr(dia[SOL]):+.2f}", end="")
        for rotulo, g in {"mesma hora e mês": [dia.hora, dia.mes], "e mesma nuvem": [dia.hora, dia.mes, nuvem]}.items():
            print(f" | {rotulo} {sem(dia[coluna], g).corr(sem(dia[SOL], g)):+.2f}", end="")
        print()
    nevando = dia.snowfall > 0
    print(f"  nuvem média: nevando {dia.cloudcover_total[nevando].mean():.0f}%, sem nevar {dia.cloudcover_total[~nevando].mean():.0f}%")
    sobra = sem(dia[SOL], [dia.hora, dia.mes])
    print(f"  sol na mesma hora e mês: nevando {sobra[nevando].mean():+.0f}, sem nevar {sobra[~nevando].mean():+.0f} (sol médio {dia[SOL].mean():.0f})\n")

    d = montar(0)[["prediction_unit_id", "county", "datetime", "target", "is_business", "installed_capacity"]]
    d = d.merge(dia[["county", "datetime", SOL, "neve_3d", "frio", "mes", "hora"]], on=["county", "datetime"], validate="many_to_one").dropna()
    d["por_kw"] = d.target / d.installed_capacity
    d["faixa"] = pd.cut(d[SOL], [20, 40, 60, 80, 110, 150, 200, 260, 330, 420, 800])
    d["neve"] = pd.cut(d.neve_3d, [-0.001, 0.05, 1, 1000], labels=["sem", "pouca", "com"])  # cm nos 3 dias antes

    # Cada grupo é comparado com ele mesmo. Misturar os grupos engana: os condados com mais neve têm
    # clientes diferentes, e a queda das empresas some da conta.
    print("2. NEVE DOS 3 DIAS ANTES x PRODUÇÃO POR kW, cada grupo com ele mesmo")
    base = ["prediction_unit_id", "faixa", "mes"]
    for rotulo, g in {"mesmo sol e mês": base, "e mesma hora": [*base, "hora"], "e mesma temperatura": [*base, "frio"]}.items():
        for quem, x in d.groupby(d.is_business.map({0: "residência", 1: "empresa"})):
            c = x.groupby([*g, "neve"], observed=True).por_kw.agg(["mean", "size"]).unstack("neve")
            c = c[[("mean", "sem"), ("mean", "com"), ("size", "sem"), ("size", "com")]].dropna()
            peso = c["size"].min(axis=1)
            sem_neve, com_neve = [(c["mean"][n] * peso).sum() / peso.sum() for n in ("sem", "com")]
            print(f"  {rotulo:20s} {quem:10s} sem {sem_neve:.3f} | com {com_neve:.3f} | {100 * (com_neve / sem_neve - 1):+.0f}%  ({int(peso.sum()):,} pares)")

    print("\nRendimento por mês: produção ÷ (sol medido x potência)")
    d["energia"] = d[SOL] * d.installed_capacity / 1000
    r = d.groupby(["mes", "neve"], observed=True)[["target", "energia"]].sum()
    print((r.target / r.energia).unstack().round(2).to_string())


if __name__ == "__main__":
    main()
