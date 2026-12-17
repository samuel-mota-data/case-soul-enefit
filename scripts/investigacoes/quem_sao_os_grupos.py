"""Por que 69 grupos? E quem está no mesmo rótulo (casa ou empresa) se comporta igual?

Só descreve a base inteira: nada do modelo é escolhido por este resultado. A última tabela repete a conta só no período de
escolha, para ver se a leitura dependia do ano de teste.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.calendario import dia_de_descanso  # noqa: E402
from enefit.ler import ler  # noqa: E402
from enefit.linha_de_base import INICIO_DO_TESTE  # noqa: E402

GRUPO = "prediction_unit_id"
CONTRATO = {0: "Combinado", 1: "Fixo", 2: "Serviço geral", 3: "Spot"}
QUEM = {0: "casas", 1: "empresas"}


def descanso_contra_dia_util(consumo: pd.DataFrame) -> pd.Series:
    """Consumo médio no descanso dividido pelo do dia útil, mês a mês. Dentro do mês, o frio e o sol mudam pouco."""
    descanso = dia_de_descanso(consumo.datetime).rename("descanso")
    media = consumo.groupby([GRUPO, consumo.datetime.dt.to_period("M").rename("mes"), descanso]).target.mean().unstack()
    return (media[1] / media[0]).dropna()


def main():
    t = ler("consumo").dropna(subset=["target"])
    grupos = t.groupby(GRUPO)[["county", "is_business", "product_type"]].first()
    pontos = ler("clientes").groupby(["county", "is_business", "product_type"]).eic_count.median().rename("pontos")
    grupos = grupos.join(pontos, on=["county", "is_business", "product_type"])

    print(f"1. POR QUE 69? condado x casa ou empresa x contrato daria {16 * 2 * 4} misturas; existem {len(grupos)}")
    print(grupos.groupby([grupos.is_business.map(QUEM), grupos.product_type.map(CONTRATO)]).size().unstack(fill_value=0).to_string())

    consumo = t[t.is_consumption == 1]
    soma = consumo.groupby(GRUPO).target.sum().sort_values(ascending=False) / consumo.target.sum()
    print(f"\n2. TAMANHO: os 3 maiores grupos fazem {soma.head(3).sum():.0%} do consumo, e as empresas fazem "
          f"{soma[grupos.is_business[soma.index] == 1].sum():.0%}")
    print(grupos.groupby(grupos.is_business.map(QUEM)).pontos.agg(["min", "median", "max"]).to_string())

    print("\n3. NO DESCANSO, CADA GRUPO GASTA MAIS OU MENOS QUE NO DIA ÚTIL? (1 = igual; mediana dos meses)")
    for nome, parte in (("base inteira", consumo), ("só o período de escolha", consumo[consumo.datetime < INICIO_DO_TESTE])):
        por_mes = descanso_contra_dia_util(parte)
        r = por_mes.groupby(GRUPO).median()
        for e, quem in QUEM.items():
            x = r[grupos.is_business[r.index] == e]
            meses = por_mes[por_mes.index.get_level_values(GRUPO).isin(x.index)]
            print(f"  {nome}, {quem}: {len(x)} grupos, de {x.min():.2f} a {x.max():.2f}; abaixo de 1: {(x < 1).sum()}; "
                  f"a menos de 5% do igual: {(x.sub(1).abs() < .05).sum()}; meses abaixo de 1: {(meses < 1).mean():.0%}")
    r = descanso_contra_dia_util(consumo).groupby(GRUPO).median().rename("descanso")
    tabela = grupos.join(r)
    print("\n  As empresas que menos mudam:")
    print(tabela[tabela.is_business == 1].nlargest(4, "descanso").assign(product_type=lambda x: x.product_type.map(CONTRATO)).round(2).to_string())


if __name__ == "__main__":
    main()
