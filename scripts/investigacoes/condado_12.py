"""O condado 12 ("UNKNOWN") não tem ponto do tempo. Qual média do país explica melhor a produção dele?

Compara a produção por kW instalado do condado 12 com o sol medido, das 10h às 15h, abril a setembro:
- simples: cada um dos 49 pontos pesa igual
- por condado: cada condado pesa igual
- por painel: cada condado pesa conforme a capacidade instalada naquele dia
"""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.ler import BRUTOS, ler  # noqa: E402

UNKNOWN = 12


def main():
    nomes = {int(k): v for k, v in json.loads((BRUTOS / "county_id_to_name_map.json").read_text(encoding="utf-8")).items()}
    clientes = ler("clientes")
    c12 = clientes[clientes.county == UNKNOWN]
    print("Linhas do condado 12 por tipo:", c12.groupby(["is_business", "product_type"]).size().to_dict())
    ultimo = clientes[clientes.date == clientes.date.max()].groupby("county").installed_capacity.sum()
    print("Fatia dos painéis no último dia (%):", (100 * ultimo / ultimo.sum()).round(1).sort_values(ascending=False).rename(nomes).to_dict())

    consumo = ler("consumo", usecols=["county", "target", "is_consumption", "datetime"]).dropna()
    for nome, tipo in (("consumo", 1), ("produção", 0)):
        s = consumo[consumo.is_consumption == tipo].groupby("county").target.sum()
        print(f"Fatia do condado 12 no total de {nome}: {100 * s[UNKNOWN] / s.sum():.2f}%")

    prod = consumo[consumo.is_consumption == 0].groupby(["county", "datetime"], as_index=False).target.sum()
    prod = prod[prod.datetime.dt.hour.between(10, 15) & prod.datetime.dt.month.between(4, 9)]
    prod["date"] = prod.datetime.dt.normalize()
    capacidade = clientes.groupby(["county", "date"], as_index=False).installed_capacity.sum()
    prod = prod.merge(capacidade, on=["county", "date"])
    prod["por_kw"] = prod.target / prod.installed_capacity
    y = prod[prod.county == UNKNOWN].set_index("datetime").por_kw

    pontos = ler("pontos").dropna(subset=["county"]).astype({"county": int}).round({"longitude": 1, "latitude": 1})
    sol = ler("tempo_medido", usecols=["datetime", "latitude", "longitude", "shortwave_radiation"])
    sol = sol[sol.datetime.isin(y.index)].round({"longitude": 1, "latitude": 1}).merge(pontos, on=["longitude", "latitude"])
    condados = sol.pivot_table(index="datetime", columns="county", values="shortwave_radiation")
    peso = prod[prod.county != UNKNOWN].pivot(index="datetime", columns="county", values="installed_capacity").reindex(condados.index)
    medias = pd.DataFrame({
        "simples (49 pontos)": sol.groupby("datetime").shortwave_radiation.mean(),
        "por condado": condados.mean(axis=1),
        "por painel": (condados * peso).sum(axis=1) / peso.sum(axis=1),
    })
    y = y.reindex(medias.index)
    print("\nHoras:", len(y.dropna()))
    print("Ligação com a produção do condado 12 (0 a 1):", medias.corrwith(y).round(3).to_dict())
    print("Cada condado sozinho:", condados.corrwith(y).round(3).rename(nomes).sort_values(ascending=False).to_dict())
    print("Diferença média entre 'simples' e 'por painel':", round((medias.iloc[:, 0] - medias.iloc[:, 2]).abs().mean(), 1), "Wh/m²; sol médio", round(medias.iloc[:, 0].mean(), 1))
    espalha = condados.max(axis=1) - condados.min(axis=1)
    print("Diferença típica entre o condado com mais e com menos sol, na mesma hora:", espalha.median().round(0))
    print("Comparação: cada condado com o próprio sol:", {nomes[c]: round(float(condados[c].corr(prod[prod.county == c].set_index("datetime").por_kw.reindex(condados.index))), 2) for c in condados})


if __name__ == "__main__":
    main()
