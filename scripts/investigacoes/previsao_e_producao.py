"""Dá para confiar na previsão do tempo, e a produção segue o sol?

1. Previsão: só a da véspera, que já existe às 11h. O erro é medido por dia e comparado com repetir o último dia medido.
2. Produção: kWh do dia divididos pela potência dos painéis (kW), contra o sol medido e contra o previsto.
3. Com o mesmo sol: descanso contra dia útil, e dias com neve contra dias sem neve, na mesma temperatura.

Com --sorteio, sorteia os dias de novo 300 vezes para ver quanto o número da neve balança.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.calendario import dia_de_descanso  # noqa: E402
from enefit.ler import ler  # noqa: E402
from enefit.montar import tempo_medido, tempo_previsto  # noqa: E402
from enefit.tratar import tirar_horas_vazias  # noqa: E402

CHAVE = ["county", "is_business", "product_type", "date"]
UNIDADE_MES = ["prediction_unit_id", "mes"]
NOMES = {0: "casas", 1: "empresas"}


def tempo_por_dia():
    """Uma linha por condado e dia: sol previsto na véspera, sol medido, temperatura e neve dos 3 dias antes."""
    p = tempo_previsto().rename(columns={"surface_solar_radiation_downwards": "previsto"})
    p["date"] = p.forecast_datetime.dt.normalize()
    p = p[p.date == p.origin_datetime.dt.normalize() + pd.Timedelta(days=1)]
    p = p.drop_duplicates(["county", "forecast_datetime"])  # a hora que se repete na volta do horário de verão
    p = p.groupby(["county", "date"]).agg(previsto=("previsto", "mean"), temp_prevista=("temperature", "mean"))

    m = tempo_medido().assign(date=lambda x: x.datetime.dt.normalize())
    m = m.groupby(["county", "date"]).agg(medido=("shortwave_radiation", "mean"), temp=("temperature", "mean"),
                                          neve=("snowfall", "sum"), horas=("datetime", "size"))
    por_condado = m.groupby(level="county")
    m["neve_antes"] = por_condado.neve.transform(lambda s: s.rolling(3).sum().shift(1))
    m["ultimo_medido"] = por_condado.medido.shift(2)  # às 11h da véspera, o último dia completo é o anterior a ela
    return p.join(m[m.horas >= 23], how="inner").reset_index()


def producao_por_dia(tempo):
    d = tirar_horas_vazias(ler("consumo"))
    d = d[d.is_consumption == 0].assign(date=lambda x: x.datetime.dt.normalize())
    d = d.merge(ler("clientes")[[*CHAVE, "installed_capacity"]], on=CHAVE, how="left", validate="many_to_one")
    d = d.dropna(subset=["installed_capacity"])
    d = d.groupby(["prediction_unit_id", "county", "is_business", "date"]).agg(
        kwh=("target", "sum"), kw=("installed_capacity", "first"), horas=("target", "size")).reset_index()
    d = d[d.horas >= 23].drop(columns="horas").merge(tempo, on=["county", "date"])
    return d.assign(por_kw=d.kwh / d.kw, mes=d.date.dt.to_period("M"), descanso=dia_de_descanso(d.date))


def resumo(s, empresa, casas=1):
    return " | ".join(f"{NOMES[e]} {v:.{casas}f}" for e, v in s.groupby(empresa).median().items())


def quadro_da_neve(d):
    """Pares de dias da mesma unidade, mês, faixa de sol e faixa de 2 °C. Com neve em % de sem neve."""
    base = ["is_business", "gelo", *UNIDADE_MES, "faixa_sol", "faixa_temp", "com_neve"]
    c = d.groupby(base).por_kw.agg(["mean", "size"]).unstack("com_neve").dropna()
    peso = c["size"].min(axis=1)
    g = [c.index.get_level_values(0), c.index.get_level_values(1)]
    return 100 * (c[("mean", True)] * peso).groupby(g).sum() / (c[("mean", False)] * peso).groupby(g).sum()


def main():
    t = tempo_por_dia()
    c = t.dropna(subset=["ultimo_medido"])
    erro, copia = (c.previsto - c.medido).abs(), (c.ultimo_medido - c.medido).abs()
    print(f"1. PREVISÃO DA VÉSPERA ({len(t):,} dias x condados)")
    print(f"  temperatura: erro médio {(t.temp_prevista - t.temp).abs().mean():.2f} °C")
    print(f"  sol: erro {erro.mean():.1f} em {c.medido.mean():.0f} ({100 * erro.sum() / c.medido.sum():.0f}%)", end="")
    print(f" | repetir o último dia medido: {100 * copia.sum() / c.medido.sum():.0f}%")
    for nome, meses in {"jun a ago": [6, 7, 8], "dez a fev": [12, 1, 2]}.items():
        x = c.date.dt.month.isin(meses)
        print(f"  {nome}: erro de {100 * erro[x].sum() / c.medido[x].sum():.0f}% do sol médio")

    d = producao_por_dia(t)
    empresa = d.groupby("prediction_unit_id").is_business.first()
    print("\n2. PRODUÇÃO POR kW")
    for sol in ("medido", "previsto"):
        cor = d.groupby("prediction_unit_id").apply(lambda x: x.por_kw.corr(x[sol]), include_groups=False)
        print(f"  correlação com o sol {sol}: {resumo(cor, empresa, 2)}")
    claro = d[d.date.dt.month.between(4, 9)].copy()  # abril a setembro, sem neve
    indice = 100 * claro.por_kw / claro.groupby(UNIDADE_MES).por_kw.transform("mean")
    for sol in ("medido", "previsto"):
        terco = pd.cut(claro.groupby(UNIDADE_MES)[sol].rank(pct=True), [0, 1 / 3, 2 / 3, 1], labels=["pouco", "médio", "muito"])
        x = indice.groupby([claro.prediction_unit_id, terco], observed=True).mean().unstack()
        sobe = ((x["muito"] > x["médio"]) & (x["médio"] > x["pouco"])).sum()
        print(f"  pouco, médio e muito sol {sol}: " + " / ".join(resumo(x[k], empresa, 0) for k in x) + f" (sobe em {sobe} de {len(x)})")

    print("\n3. COM O MESMO SOL")
    claro["faixa_sol"] = claro.medido // 40
    x = claro.groupby([*UNIDADE_MES, "faixa_sol", "descanso"]).por_kw.mean().unstack().dropna()
    x.columns = ["util", "descanso"]
    r = (100 * x.descanso / x.util).groupby("prediction_unit_id").median()
    print(f"  descanso, com o dia útil em 100: {resumo(r, empresa, 0)} (sobe em {(r > 100).groupby(empresa).sum().to_dict()})")

    n = d[d.date.dt.month.isin([11, 12, 1, 2, 3]) & ((d.neve_antes >= 1) | (d.neve_antes < 0.1))]  # cm
    n = n.assign(com_neve=n.neve_antes >= 1, gelo=np.where(n.temp < 0, "abaixo de 0 °C", "acima de 0 °C"),
                 faixa_sol=n.medido // 15, faixa_temp=n.temp // 2)
    q = quadro_da_neve(n)
    print("  neve nos 3 dias antes, com um dia parecido sem neve em 100:")
    for (e, gelo), v in q.items():
        print(f"    {NOMES[e]:9s} {gelo}: {v:.0f}")
    if "--sorteio" in sys.argv:
        grupos = dict(list(n.groupby("date")))
        dias, sorteio = list(grupos), np.random.default_rng(0)
        s = pd.DataFrame([quadro_da_neve(pd.concat([grupos[dias[i]] for i in sorteio.integers(len(dias), size=len(dias))]))
                          for _ in range(300)])
        print("  sorteando os dias de novo, 90% dos resultados ficam entre:")
        print(s.quantile([.05, .95]).round(0).T.to_string())


if __name__ == "__main__":
    main()
