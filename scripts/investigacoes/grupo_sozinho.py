"""Só saber o grupo do cliente já prevê melhor que a linha de base? Consumo, período de escolha (dez/2021 a mai/2022).

A previsão de cada grupo é a curva média dele (hora e tipo de dia) vezes o nível do cliente na última semana.
"""
import sys
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ / "src"), str(Path(__file__).resolve().parent)]
from enefit import consumo  # noqa: E402
from enefit.linha_de_base import INICIO_DO_TESTE, copiar, ultimo_do_mesmo_tipo as linha_base  # noqa: E402
from grupos_no_consumo import UNIDADE, jeito_de_consumir  # noqa: E402


def main():
    d = consumo.carregar()
    d = d[d.datetime < INICIO_DO_TESTE].reset_index(drop=True)
    d["mes"] = d.datetime.dt.to_period("M").astype(str)
    previsto = pd.DataFrame({
        "média do mês": consumo.nivel_recente(d, 28), "média da semana": d.nivel_7d, "copiar 2 dias": copiar(d, 2), "copiar 7 dias": copiar(d, 7),
        "linha de base (último dia parecido)": linha_base(d), "média dos 3 últimos parecidos": consumo.mesma_hora(d, 3),
    })

    def curva_media(por):
        partes = []
        for m in [m for m in sorted(d.mes.unique()) if m >= "2021-12"]:
            tipo = jeito_de_consumir(d[d.mes < m])[0].tipo
            antes, mes = (d[q].join(tipo, on=UNIDADE) for q in (d.mes < m, d.mes == m))
            chave = [por, "dia_de_descanso", "hora"]
            soma = antes.groupby(chave)[["target", consumo.ESCALA]].sum()
            partes.append(mes.join((soma.target / soma[consumo.ESCALA]).rename("curva"), on=chave).eval(f"curva * {consumo.ESCALA}"))
        return pd.concat(partes)

    previsto["curva de empresa ou residência"] = curva_media("is_business")
    # Cliente novo ainda não tem tipo: usa a curva de empresa ou residência.
    previsto["curva dos 3 tipos"] = curva_media("tipo").reindex(d.index).fillna(previsto["curva de empresa ou residência"])
    previsto = previsto.dropna()
    print(f"{len(previsto):,} horas comparadas")
    print(previsto.sub(d.target[previsto.index], axis=0).abs().mean().sort_values().round(1).to_string())


if __name__ == "__main__":
    main()
