"""Algum condado se parece com o condado 12 ("UNKNOWN")?

O condado 12 só tem empresas no contrato Spot. A comparação usa o mesmo tipo de cliente nos outros condados.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.ler import BRUTOS, ler  # noqa: E402

UNKNOWN, EMPRESA, SPOT = 12, 1, 3


def resumo(d):
    """Uma linha por condado: tamanho do cliente e o que ele faz com a energia."""
    g = d.groupby("county")
    r = pd.DataFrame({
        "pontos": g.eic_count.mean(),
        "kw_por_ponto": g.installed_capacity.mean() / g.eic_count.mean(),
        "consumo_por_ponto": g.consumo.mean() / g.eic_count.mean(),
        "producao_por_kw": g.producao.mean() / g.installed_capacity.mean(),
        "consumo_por_kw": g.consumo.mean() / g.installed_capacity.mean(),
    })
    dia = d[d.hora.between(8, 17) & (d.datetime.dt.day_of_week < 5)].groupby("county").consumo.mean()
    noite = d[~d.hora.between(6, 21)].groupby("county").consumo.mean()
    r["dia_sobre_noite"] = dia / noite
    return r


def distancia(r):
    """Distância do condado 12, com cada medida na mesma escala (log, dividido pelo espalhamento)."""
    medidas = np.log(r.drop(columns="pontos"))
    z = medidas / medidas.drop(UNKNOWN).std()
    return np.sqrt(((z - z.loc[UNKNOWN]) ** 2).mean(axis=1)).drop(UNKNOWN).sort_values()


def main():
    nomes = {int(k): v for k, v in json.loads((BRUTOS / "county_id_to_name_map.json").read_text(encoding="utf-8")).items()}
    c = ler("consumo", usecols=["county", "is_business", "product_type", "target", "is_consumption", "datetime"]).dropna()
    c = c[(c.is_business == EMPRESA) & (c.product_type == SPOT)]
    d = c.pivot(index=["county", "datetime"], columns="is_consumption", values="target").reset_index()
    d = d.rename(columns={0: "producao", 1: "consumo"})
    d["date"], d["hora"] = d.datetime.dt.normalize(), d.datetime.dt.hour
    k = ler("clientes")
    k = k[(k.is_business == EMPRESA) & (k.product_type == SPOT)]
    d = d.merge(k[["county", "date", "eic_count", "installed_capacity"]], on=["county", "date"])

    tudo = resumo(d)
    tudo["distancia"] = distancia(tudo)
    print(tudo.rename(nomes).sort_values("distancia", na_position="first").round(3).to_string())
    print("\nOs 4 mais parecidos, em cada período:")
    for nome, filtro in (("set/21 a jun/22", d.datetime < "2022-07-01"), ("jul/22 a mai/23", d.datetime >= "2022-07-01")):
        print(nome, distancia(resumo(d[filtro])).head(4).rename(nomes).round(2).to_dict())

    for coluna, por in (("producao", "installed_capacity"), ("consumo", "eic_count")):
        s = d.assign(v=d[coluna] / d[por]).pivot(index="datetime", columns="county", values="v")
        s = s - s.groupby([s.index.year, s.index.month, s.index.hour]).transform("mean")
        r = s.drop(columns=UNKNOWN).corrwith(s[UNKNOWN]).sort_values(ascending=False)
        print(f"\nSobe e desce junto com o condado 12 ({coluna}):", r.rename(nomes).round(2).to_dict())


if __name__ == "__main__":
    main()
