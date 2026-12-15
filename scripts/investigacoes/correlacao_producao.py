"""O que anda junto com a produção solar, e o que continua andando junto quando o sol é o mesmo?

São duas perguntas, com dois dados diferentes:
- O que causa a produção? Usa o tempo MEDIDO, o que aconteceu.
- O que ajuda a prever? Usa o tempo PREVISTO, o único que existe às 11h da véspera.

Usa só o período de escolha (set/2021 a mai/2022). A produção é dividida pela potência instalada, para
comparar grupos de tamanhos diferentes.

Comparar com o mesmo sol, na mesma hora e no mesmo mês tira a causa comum: se a correlação some, era aparência.
Se continua, é um candidato a causa. Dado observado não prova causa sozinho: também é preciso um motivo físico.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.linha_de_base import INICIO_DO_TESTE  # noqa: E402
from enefit.montar import montar, tempo_medido  # noqa: E402

# nome da coluna de sol, e os outros fatores de cada base
MEDIDO = {"shortwave_radiation": "sol", "temperature": "temperatura", "cloudcover_total": "nuvens",
          "dewpoint": "ponto de orvalho", "snowfall": "neve", "rain": "chuva"}
PREVISTO = {"surface_solar_radiation_downwards": "sol", "temperature": "temperatura", "cloudcover_total": "nuvens",
            "dewpoint": "ponto de orvalho", "snowfall": "neve", "total_precipitation": "chuva"}
GRUPO = {"installed_capacity": "potência instalada", "eic_count": "pontos de consumo", "dia_de_descanso": "dia de descanso"}


def sem(x, grupos):
    """Tira de cada valor a média do seu grupo. Sobra a diferença entre situações comparáveis."""
    return x - x.groupby(grupos, observed=True).transform("mean")


def carregar(origem):
    """Horas com sol, no período de escolha, com o tempo medido ou o previsto em nomes iguais."""
    d = montar(0)
    d = d[d.datetime < INICIO_DO_TESTE]
    nomes = MEDIDO if origem == "medido" else PREVISTO
    if origem == "medido":
        fixas = ["county", "datetime", "target", "is_business", "hora", "mes", *GRUPO]
        d = d[fixas].merge(tempo_medido(), on=["county", "datetime"], how="left", validate="many_to_one")
    d = d.rename(columns=nomes | GRUPO)
    d = d.dropna(subset=[*nomes.values(), *GRUPO.values()])
    return d[d.sol > 20].assign(por_kw=lambda x: x.target / x["potência instalada"])


def main():
    for origem in ("medido", "previsto"):
        d = carregar(origem)
        faixa = pd.qcut(d.sol, 50)
        comparaveis = [faixa, d.hora, d.mes]
        fatores = [*MEDIDO.values(), *GRUPO.values()]
        r = pd.DataFrame({
            "tudo junto": {f: d[f].corr(d.por_kw) for f in fatores},
            "mesmo sol, hora e mês": {f: sem(d[f], comparaveis).corr(sem(d.por_kw, comparaveis)) for f in fatores},
        })
        r.loc["sol", "mesmo sol, hora e mês"] = float("nan")
        print(f"TEMPO {origem.upper()} ({len(d):,} linhas com sol)")
        print(r.round(2).to_string())
        print("Produção total × (sol x potência):", round(d.target.corr(d.sol * d["potência instalada"]), 2))
        for quem, g in d.groupby(d.is_business.map({0: "residência", 1: "empresa"})):
            sobra = sem(g.por_kw, [pd.qcut(g.sol, 50), g.hora, g.mes])
            descanso = g["dia de descanso"] == 1
            dif = sobra[descanso].mean() - sobra[~descanso].mean()
            print(f"Descanso × útil, situação igual, {quem}: {100 * dif / g.por_kw.mean():+.0f}% da média")
        print()


if __name__ == "__main__":
    main()
