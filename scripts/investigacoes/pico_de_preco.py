"""O preço de 4.000 €/MWh (17/08/2022, 18h) deve sair da base? Alguém mudou o consumo por causa dele?

Controle natural: no mesmo condado e na mesma hora, o contrato Spot paga o preço da hora e o Fixo não. Sol, frio e calendário
são iguais para os dois. Se o preço mexe com o cliente, a razão Spot / Fixo cai quando ele sobe.
O dia fica no ano de teste: aqui só se entende o que houve, nada do modelo é escolhido por ele.
Precisa de dados/processados/previsoes_teste.parquet (scripts/medir_tudo.py) para a parte 4.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]
from enefit.ler import ler  # noqa: E402
from enefit.linha_de_base import INICIO_DO_TESTE  # noqa: E402
from enefit.tratar import precos_no_horario_da_estonia  # noqa: E402
from simular_ao_vivo import saldo  # noqa: E402

PICO = pd.Timestamp("2022-08-17 18:00")
EM_VOLTA = slice("2022-07-18", "2022-09-16")  # 30 dias para cada lado
FIXO, SPOT = 1, 3


def por_contrato(consumo: pd.DataFrame) -> pd.DataFrame:
    """Consumo somado de cada contrato, por hora, só nos condados que têm os dois."""
    condados = set(consumo[consumo.product_type == FIXO].county) & set(consumo[consumo.product_type == SPOT].county)
    dos_dois = consumo[consumo.county.isin(condados) & consumo.product_type.isin([FIXO, SPOT])]
    return dos_dois.pivot_table(index="datetime", columns="product_type", values="target", aggfunc="sum")


def contra_o_normal(serie: pd.Series) -> pd.Series:
    """Diferença para a mediana da mesma hora nos 29 dias em volta."""
    return serie / serie.groupby(serie.index.hour).transform(lambda x: x.rolling(29, center=True, min_periods=15).median()) - 1


def efeito_de_100_euros(razao: pd.Series, preco: pd.Series) -> float:
    """Quanto a razão Spot / Fixo muda, em %, quando o preço fica 100 € acima do normal daquela hora."""
    p = preco.reindex(razao.index)
    acima = p - p.groupby(p.index.hour).transform(lambda x: x.rolling(29, center=True, min_periods=15).median())
    d = pd.DataFrame({"mudou": contra_o_normal(razao), "acima": acima}).dropna()
    d = d[d.index.normalize() != PICO.normalize()]  # o próprio dia do pico fica fora, para não puxar a reta sozinho
    return np.polyfit(d.acima / 100, d.mudou * 100, 1)[0]


def main():
    t = ler("consumo").dropna(subset=["target"])
    preco = precos_no_horario_da_estonia(ler("precos_luz")).set_index("forecast_date").euros_per_mwh
    print(f"Preço às 18h: {preco[PICO]:.0f}. Média da base: {preco.mean():.1f}; sem essa hora: {preco.drop(PICO).mean():.1f}")

    for e, quem in ((0, "CASAS"), (1, "EMPRESAS")):
        consumo = t[(t.is_consumption == 1) & (t.is_business == e)]
        s = por_contrato(consumo)
        razao = s[SPOT] / s[FIXO]
        print(f"\n{quem}\n1. No dia do pico, consumo contra a mediana da mesma hora nos 60 dias em volta (%)")
        perto = s.loc[EM_VOLTA].assign(razao=razao)
        normal = perto.groupby(perto.index.hour).median()
        dia = perto[perto.index.normalize() == PICO.normalize()]
        print(((dia.set_index(dia.index.hour) / normal - 1) * 100).rename(columns={FIXO: "Fixo", SPOT: "Spot"}).loc[12:23].round(0).astype(int).T.to_string())

        as_18 = contra_o_normal(razao)[lambda x: x.index.hour == PICO.hour].sort_values()
        print(f"2. Razão Spot / Fixo às 18h, nos {len(as_18)} dias da base. As 3 maiores quedas:", {str(d.date()): f"{v:.0%}" for d, v in as_18.head(3).items()})
        condados = {k: contra_o_normal(x[SPOT] / x[FIXO]).get(PICO) for k, g in consumo.groupby("county") if {FIXO, SPOT} <= set(g.product_type) for x in [por_contrato(g)]}
        print(f"   Caiu mais de 5% em {sum(v < -.05 for v in condados.values())} de {len(condados)} condados")

        noite = razao[razao.index.hour.isin([22, 23, 0, 1, 2, 3, 4])]
        print("3. Fora do dia do pico, quanto a razão muda para cada 100 € acima do normal (%)")
        for nome, x in (("tudo", razao), ("só de noite, sem sol", noite)):
            print(f"   {nome}: escolha {efeito_de_100_euros(x[x.index < INICIO_DO_TESTE], preco):+.1f}; teste {efeito_de_100_euros(x[x.index >= INICIO_DO_TESTE], preco):+.1f}")

    print("\n4. E se a gente tirasse o dia? Valor da energia prevista errado, todos os clientes somados")
    s = saldo()
    for nome in ("linha_base", "previsto"):
        valor = (s[nome] - s.target).abs() * preco.reindex(s.index)
        por_dia = valor.groupby(valor.index.normalize()).sum().sort_values(ascending=False)
        print(f"   {nome}: ano € {valor.sum() / 1e6:.2f} mi; dia do pico € {por_dia[PICO.normalize()] / 1e3:.0f} mil "
              f"({por_dia.index.get_loc(PICO.normalize()) + 1}º de {len(por_dia)}; dia médio € {por_dia.mean() / 1e3:.0f} mil); só a hora do pico € {valor[PICO] / 1e3:.0f} mil")


if __name__ == "__main__":
    main()
