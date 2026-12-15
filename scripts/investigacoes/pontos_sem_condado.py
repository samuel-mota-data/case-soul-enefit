"""Onde caem os 63 pontos do tempo sem condado, e há sinal de painel solar no mar?

Precisa do contorno dos países (Natural Earth, domínio público) em dados/mapa/:
https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson

Ideia do teste: se houvesse muito painel no mar, o sol de lá explicaria a produção de algum
condado melhor do que o sol dos pontos do próprio condado.
- Produção por kW instalado, das 10h às 15h, de abril a setembro.
- Descontamos o nível de cada mês e hora e o que o sol e a produção do país já explicam.
  Sobra só a diferença local de tempo.
- O melhor ponto do mar é escolhido em 2022 e avaliado em 2021 e 2023, para não ganhar por sorte.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "src"))
from enefit.ler import BRUTOS, ler  # noqa: E402

MAPA = RAIZ / "dados" / "mapa" / "ne_50m_admin_0_countries.geojson"
UNKNOWN = 12


def dentro(x, y, anel):
    """Conta quantas bordas uma reta para a direita cruza: ímpar = dentro."""
    cruzou = False
    for (xa, ya, *_), (xb, yb, *_) in zip(anel, anel[-1:] + anel[:-1]):
        if (ya > y) != (yb > y) and x < (xb - xa) * (y - ya) / (yb - ya) + xa:
            cruzou = not cruzou
    return cruzou


def onde_cai(x, y, paises):
    for nome, poligonos in paises.items():
        for externo, *buracos in poligonos:
            if dentro(x, y, externo) and not any(dentro(x, y, b) for b in buracos):
                return nome
    return "mar"


def sem_nivel(tabela):
    t = tabela.index
    return tabela - tabela.groupby([t.year, t.month, t.hour]).transform("mean")


def sobra(v, explicado):
    coef, *_ = np.linalg.lstsq(explicado, v, rcond=None)
    return v - explicado @ coef


def main():
    paises = {}
    for f in json.loads(MAPA.read_text(encoding="utf-8"))["features"]:
        if f["properties"]["ADM0_A3"] in ("EST", "LVA", "RUS", "FIN"):
            g = f["geometry"]
            paises[f["properties"]["ADM0_A3"]] = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    pontos = ler("pontos").round({"longitude": 1, "latitude": 1})
    pontos["onde"] = [onde_cai(x, y, paises) for x, y in zip(pontos.longitude, pontos.latitude)]
    print("Pontos sem condado:", pontos[pontos.county.isna()].onde.value_counts().to_dict())

    consumo = ler("consumo", usecols=["county", "target", "is_consumption", "datetime"])
    prod = consumo[consumo.is_consumption == 0].dropna().groupby(["county", "datetime"], as_index=False).target.sum()
    prod = prod[prod.datetime.dt.hour.between(10, 15) & prod.datetime.dt.month.between(4, 9)]
    prod["date"] = prod.datetime.dt.normalize()
    capacidade = ler("clientes").groupby(["county", "date"], as_index=False).installed_capacity.sum()
    prod = prod.merge(capacidade, on=["county", "date"])
    prod["por_kw"] = prod.target / prod.installed_capacity
    y = prod.pivot(index="datetime", columns="county", values="por_kw")

    sol = ler("tempo_medido", usecols=["datetime", "latitude", "longitude", "shortwave_radiation"])
    sol = sol[sol.datetime.isin(y.index)].round({"longitude": 1, "latitude": 1})
    x = sol.pivot(index="datetime", columns=["longitude", "latitude"], values="shortwave_radiation")
    horas = y.index.intersection(x.index)
    y, x = sem_nivel(y.loc[horas]), sem_nivel(x.loc[horas]).fillna(0)

    chave = lambda d: list(zip(d.longitude, d.latitude))  # noqa: E731
    terra = chave(pontos.dropna(subset=["county"]))
    mar = chave(pontos[pontos.county.isna() & (pontos.onde == "mar")])
    nomes = json.loads((BRUTOS / "county_id_to_name_map.json").read_text(encoding="utf-8"))
    em_2022 = horas.year == 2022
    linhas = []
    for c in y.columns.drop(UNKNOWN):
        pais = np.c_[y.drop(columns=[UNKNOWN, c]).mean(axis=1), x[terra].mean(axis=1)]
        ok = y[c].notna().to_numpy() & np.isfinite(pais).all(axis=1)
        yc = pd.Series(sobra(y[c][ok].to_numpy(), pais[ok]), index=horas[ok])
        xc = pd.DataFrame(sobra(x[ok].to_numpy(), pais[ok]), index=horas[ok], columns=x.columns)
        a, b = em_2022[ok], ~em_2022[ok]
        melhor_mar = xc.loc[a, mar].corrwith(yc[a]).idxmax()
        proprio = xc[chave(pontos[pontos.county == c])].mean(axis=1)
        linhas.append((nomes[str(c)], proprio[b].corr(yc[b]), xc.loc[b, melhor_mar].corr(yc[b]), melhor_mar))
    r = pd.DataFrame(linhas, columns=["condado", "proprio", "mar", "ponto_do_mar"]).round(2)
    print(r.to_string(index=False))
    print(f"Terra ganha em {(r.proprio > r.mar).sum()}, empata em {(r.proprio == r.mar).sum()}, mar ganha em {(r.proprio < r.mar).sum()}")


if __name__ == "__main__":
    main()
