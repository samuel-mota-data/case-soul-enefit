"""Casa e empresa agem diferente? E o consumo da tabela já vem descontado do painel?

Cada unidade é comparada com ela mesma no mesmo mês, porque os tamanhos vão de 6 a 8 mil kWh e mudam com o tempo.
Primeiro separa casa de empresa, só depois resume com a mediana.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.calendario import dia_de_descanso  # noqa: E402
from enefit.ler import ler  # noqa: E402
from enefit.tratar import tirar_horas_vazias  # noqa: E402

UNIDADE_MES = ["prediction_unit_id", "mes"]


def nota_do_descanso(consumo):
    """Consumo no descanso em % do dia útil, no mesmo mês. A mediana dos meses é a nota da unidade."""
    g = consumo.groupby([*UNIDADE_MES, "descanso"]).target.mean().unstack()
    return (100 * g[1] / g[0]).groupby("prediction_unit_id").median().dropna()


def com_muito_ou_pouco_sol(d, hora):
    """Consumo nos dias úteis de mais produção ao meio-dia, em % dos de menos. Abril a setembro, mesma unidade e mês."""
    uteis = d[(d.descanso == 0) & d.datetime.dt.month.between(4, 9)]
    dias = [*UNIDADE_MES, "dia"]
    sol = uteis[(uteis.hora == 12) & (uteis.is_consumption == 0)].set_index(dias).target
    puxou = uteis[(uteis.hora == hora) & (uteis.is_consumption == 1)].set_index(dias).target
    posicao = sol.groupby(UNIDADE_MES).rank(pct=True).reindex(puxou.index)
    muito, pouco = (puxou[q].groupby(UNIDADE_MES).mean() for q in (posicao > 2 / 3, posicao <= 1 / 3))
    return (100 * muito / pouco).groupby("prediction_unit_id").median()


def main():
    d = tirar_horas_vazias(ler("consumo"))
    d["hora"], d["dia"], d["mes"] = d.datetime.dt.hour, d.datetime.dt.normalize(), d.datetime.dt.to_period("M")
    d["descanso"] = dia_de_descanso(d.datetime)
    consumo = d[d.is_consumption == 1].copy()
    empresa = consumo.groupby("prediction_unit_id").is_business.first()

    uma_hora = consumo[consumo.datetime == "2021-09-01 12:00"]
    print("meio-dia de 01/09/2021: média e mediana, juntas e separadas")
    print(uma_hora.target.agg(["size", "mean", "median"]).round(1).to_dict())
    print(uma_hora.groupby("is_business").target.agg(["size", "mean", "median"]).round(1).to_string())

    consumo["indice"] = 100 * consumo.target / consumo.groupby(UNIDADE_MES).target.transform("mean")
    tipico = consumo.groupby(["is_business", "descanso", "prediction_unit_id", "hora"]).indice.mean()
    print("\ndia típico (100 = normal da unidade): 0 casa, 1 empresa; 0 dia útil, 1 descanso")
    print(tipico.groupby(["is_business", "descanso", "hora"]).median().unstack([0, 1]).round(0).astype(int).to_string())

    print("\nconsumo em dia de muito sol, em % do dia de pouco")
    for hora in (12, 2):
        r = com_muito_ou_pouco_sol(d, hora)
        print(f"{hora:>2}h: mediana {r.groupby(empresa).median().round(0).to_dict()}, abaixo de 100 em {r.lt(100).groupby(empresa).sum().to_dict()}")

    print("\nnota do descanso (% do dia útil): menor, mediana e maior")
    print(nota_do_descanso(consumo).groupby(empresa).agg(["size", "min", "median", "max"]).round(1).to_string())
    for nome, parte in (("até mai/2022", consumo.datetime < "2022-06-01"), ("depois", consumo.datetime >= "2022-06-01")):
        n = nota_do_descanso(consumo[parte])
        certa = (n > 100) == (empresa.reindex(n.index) == 0)
        quase = sorted(n[(empresa.reindex(n.index) == 1) & (n > 90)].index)
        print(f"{nome}: {certa.sum()} de {len(n)} do lado esperado; empresas acima de 90: {quase}")


if __name__ == "__main__":
    main()
