"""Por que o consumo muda tanto no ano: a unidade cresceu, é o frio ou é a falta de sol?

Os três andam juntos, então cada um é isolado:
- Crescimento: consumo dividido pelo número de clientes do dia.
- Frio: só a madrugada, quando o sol é zero o ano todo. Noites frias contra amenas, na mesma unidade e no mesmo mês.
- Sol: dias úteis divididos em frio ou ameno e em nublado ou de sol. Compara dias de temperatura parecida.

Com --relogio, corrige a 1 hora de atraso do tempo medido no inverno (ver "Tempo medido" no DIARIO.md).
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.calendario import dia_de_descanso  # noqa: E402
from enefit.ler import ler  # noqa: E402
from enefit.montar import tempo_medido  # noqa: E402
from enefit.tratar import tirar_horas_vazias  # noqa: E402

CHAVE = ["county", "is_business", "product_type", "date"]
UNIDADE_MES = ["prediction_unit_id", "mes"]


def carregar(corrigir_relogio=False):
    d = tirar_horas_vazias(ler("consumo"))
    d = d[d.is_consumption == 1].assign(date=lambda x: x.datetime.dt.normalize())
    linhas = len(d)
    d = d.merge(ler("clientes")[[*CHAVE, "eic_count"]], on=CHAVE, how="left", validate="many_to_one")
    assert len(d) == linhas, "o merge mudou o número de linhas"
    print(f"linhas sem clientes: {d.eic_count.isna().sum()} (os dois últimos dias)")
    tempo = tempo_medido()[["county", "datetime", "temperature", "shortwave_radiation"]]
    if corrigir_relogio:
        inverno = tempo.datetime.dt.month.isin([11, 12, 1, 2, 3])
        tempo = tempo.assign(datetime=tempo.datetime.where(~inverno, tempo.datetime - pd.Timedelta(hours=1)))
    d = d.merge(tempo, on=["county", "datetime"], how="left").dropna(subset=["eic_count", "temperature"])
    return d.assign(por_cliente=d.target / d.eic_count, mes=d.datetime.dt.to_period("M"), hora=d.datetime.dt.hour)


def por_dia(d):
    nomes = {"temperature": "temperatura", "shortwave_radiation": "sol"}
    return d.groupby([*UNIDADE_MES, "date"])[["por_cliente", *nomes]].mean().rename(columns=nomes).reset_index()


def noite_fria(noites):
    """Consumo no terço de noites mais frias, em % do terço mais ameno. Outubro a março."""
    n = noites[noites.mes.dt.month.isin([10, 11, 12, 1, 2, 3])]
    ordem = n.groupby(UNIDADE_MES).temperatura.rank(pct=True)
    fria, amena = (n[q].groupby(UNIDADE_MES).por_cliente.mean() for q in (ordem <= 1 / 3, ordem > 2 / 3))
    return (100 * fria / amena).groupby("prediction_unit_id").median()


def quadro(dias):
    """Frio ou ameno, nublado ou de sol. 100 é o normal da unidade no mês."""
    g = dias.groupby(UNIDADE_MES)
    dias = dias.assign(
        frio=dias.temperatura < g.temperatura.transform("median"),
        de_sol=dias.sol > g.sol.transform("median"),
        indice=100 * dias.por_cliente / g.por_cliente.transform("mean"),
        desvio=dias.temperatura - g.temperatura.transform("mean"),
    )
    print("\ntemperatura em relação à média do mês: precisa ser parecida dentro de cada linha")
    print(dias.groupby(["frio", "de_sol"]).desvio.mean().unstack().round(1).to_string())
    return dias.groupby([*UNIDADE_MES, "frio", "de_sol"]).indice.mean().groupby(["prediction_unit_id", "frio", "de_sol"]).mean().unstack([1, 2])


def main():
    d = carregar("--relogio" in sys.argv)
    empresa = d.groupby("prediction_unit_id").is_business.first()
    mediana = lambda s: s.groupby(empresa).median()  # noqa: E731

    clientes = d.sort_values("datetime").groupby("prediction_unit_id").eic_count
    cresceu = clientes.last() / clientes.first()
    print(f"terminaram com mais clientes: {(cresceu > 1).sum()} de {len(cresceu)}; mediana {mediana(cresceu).round(2).to_dict()} (0 casa, 1 empresa)")
    ano = d.groupby(["prediction_unit_id", d.datetime.dt.month]).por_cliente.mean().unstack()
    print("\nconsumo por cliente em cada mês (100 = média do ano da unidade)")
    print((100 * ano.div(ano.mean(axis=1), axis=0)).groupby(empresa).median().round(0).astype(int).T.to_string())

    uteis = d[dia_de_descanso(d.datetime) == 0]
    madrugada, meio = uteis[uteis.hora < 4], uteis[uteis.hora.between(10, 14)]
    fria = noite_fria(por_dia(madrugada))
    print(f"\nnoite fria, em % da amena: {mediana(fria).round(0).to_dict()}, subiu em {(fria > 100).groupby(empresa).sum().to_dict()}")
    q = quadro(por_dia(meio))
    print("\nconsumo das 10h às 15h"), print(q.groupby(empresa).median().round(0).to_string())
    for nome, certo in (("sol derruba, dias frios", q[(True, True)] < q[(True, False)]), ("sol derruba, dias amenos", q[(False, True)] < q[(False, False)]),
                        ("frio sobe, nublado", q[(True, False)] > q[(False, False)]), ("frio sobe, com sol", q[(True, True)] > q[(False, True)])):
        print(f"{nome}: {certo.groupby(empresa).sum().to_dict()}")

    print("\ninverno (dez e jan) dividido pelo verão (jun e jul), por cliente")
    for nome, parte in (("madrugada", madrugada), ("10h às 15h", meio)):
        m = parte.groupby(["prediction_unit_id", parte.datetime.dt.month]).por_cliente.mean().unstack()
        print(f"{nome}: {mediana(m[[12, 1]].mean(axis=1) / m[[6, 7]].mean(axis=1)).round(1).to_dict()}")


if __name__ == "__main__":
    main()
