"""Somando consumo e produção: em que horas este grupo de clientes puxa da rede e em que horas devolve?

A base só tem clientes com painel solar, então nada aqui vale para todos os clientes da distribuidora.
Precisa de dados/processados/previsoes_teste.parquet (scripts/medir_tudo.py).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.ler import ler  # noqa: E402
from enefit.montar import PROCESSADOS  # noqa: E402
from enefit.tratar import precos_no_horario_da_estonia  # noqa: E402

PERIODOS = {"abr e mai/2022": ("2022-04", "2022-05"), "abr e mai/2023": ("2023-04", "2023-05")}


def saldo_por_hora(consumo: pd.DataFrame, chaves: list[str] = ["datetime"]) -> pd.Series:
    """Consumo menos produção, em MWh. Negativo: o grupo devolve mais do que puxa."""
    sinal = np.where(consumo.is_consumption == 1, 1, -1)
    return (consumo.target * sinal / 1000).groupby([consumo[c] for c in chaves]).sum()


def main():
    consumo = ler("consumo", usecols=["target", "is_consumption", "is_business", "datetime"]).dropna()
    saldo = saldo_por_hora(consumo)
    preco = precos_no_horario_da_estonia(ler("precos_luz")).set_index("forecast_date").euros_per_mwh
    mes = saldo.index.to_period("M")

    print("1. O grupo virou vendedor?")
    meio_dia = saldo[saldo.index.hour.isin([11, 12, 13, 14])]
    dia = saldo.groupby(saldo.index.normalize())
    tabela = pd.DataFrame({
        "saldo das 11h às 15h (MWh por hora)": meio_dia.groupby(meio_dia.index.to_period("M")).mean(),
        "% das horas devolvendo": (saldo < 0).groupby(mes).mean() * 100,
        "dias com alguma hora devolvendo": (dia.min() < 0).groupby(dia.min().index.to_period("M")).sum(),
        "dias inteiros devolvendo": (dia.sum() < 0).groupby(dia.sum().index.to_period("M")).sum(),
    })
    print(tabela.round(1).to_string())

    print("\n2. Um dia médio de maio, hora a hora (MWh)")
    maio = saldo[mes.month == 5]
    print(maio.groupby([maio.index.hour, maio.index.year]).mean().unstack().round(1).T.to_string())

    print("\n3. Quem devolve? Saldo das 11h às 15h em maio (MWh por hora)")
    quem = saldo_por_hora(consumo, ["datetime", "is_business"]).unstack().rename(columns={0: "residência", 1: "empresa"})
    quem = quem[(quem.index.month == 5) & quem.index.hour.isin([11, 12, 13, 14])]
    print(quem.groupby(quem.index.year).mean().round(1).to_string())

    print("\n4. O que mudou de um maio para o outro?")
    clientes, tempo = ler("clientes"), ler("tempo_medido", usecols=["datetime", "shortwave_radiation"])
    potencia = clientes.groupby("date").installed_capacity.sum() / 1000
    pontos = clientes.groupby("date").eic_count.sum()
    print(f"potência: {potencia.iloc[0]:.0f} MW em {potencia.index[0].date()}, {potencia.iloc[-1]:.0f} MW em {potencia.index[-1].date()}")
    print(f"pontos de consumo: {pontos.iloc[0]} e {pontos.iloc[-1]}")
    for m in ("2022-05", "2023-05"):
        sol = tempo[tempo.datetime.dt.to_period("M") == m].shortwave_radiation.mean()
        print(f"{m}: potência {potencia.loc[m].mean():.0f} MW, sol medido {sol:.0f}")

    print("\n5. Quanto vale a energia que sobra e a que falta (€/MWh, média ponderada pela energia)")
    s = pd.DataFrame({"saldo": saldo, "preco": preco.reindex(saldo.index)}).dropna()
    for nome, (a, b) in PERIODOS.items():
        x = s.loc[a:b]
        sobra, falta = x[x.saldo < 0], x[x.saldo >= 0]
        print(f"{nome}: sobra {-sobra.saldo.sum():.0f} MWh a {np.average(sobra.preco, weights=-sobra.saldo):.0f}; "
              f"falta {falta.saldo.sum():.0f} MWh a {np.average(falta.preco, weights=falta.saldo):.0f}")

    print("\n6. Às 11h da véspera, dá para saber o saldo de amanhã? (jun/2022 a mai/2023, todos os clientes somados)")
    p = pd.read_parquet(PROCESSADOS / "previsoes_teste.parquet").dropna()
    sinal = np.where(p.lado == 1, 1, -1) / 1000
    q = p[["target", "linha_base", "previsto"]].mul(sinal, axis=0).groupby(p.datetime).sum()
    q["preco"] = preco.reindex(q.index)
    q = q.dropna()
    devolve = q.target < 0
    linhas = {}
    for nome, coluna in (("linha de base", "linha_base"), ("modelo", "previsto")):
        erro = (q[coluna] - q.target).abs()
        aviso = q[coluna] < 0
        linhas[nome] = {
            "erro do saldo (MWh por hora)": erro.mean(),
            "% das horas devolvendo que ele avisou": aviso[devolve].mean() * 100,
            "% dos avisos que estavam certos": devolve[aviso].mean() * 100,
            "energia errada no ano (milhões de €, ao preço da hora)": (erro * q.preco.abs()).sum() / 1e6,
            "a mesma conta, sem agosto/2022": (erro * q.preco.abs())[q.index.to_period("M") != "2022-08"].sum() / 1e6,
        }
    print(pd.DataFrame(linhas).round(1).to_string())
    ganha = ((q.previsto - q.target).abs().groupby(q.index.to_period("M")).mean() < (q.linha_base - q.target).abs().groupby(q.index.to_period("M")).mean())
    print(f"meses em que o modelo ganha: {ganha.sum()} de {len(ganha)}; horas comparadas: {len(q)}")


if __name__ == "__main__":
    main()
