"""Por que existe produção à meia-noite? Seria a luz fraca da noite?

Se fosse luz, a meia-noite de dezembro, que é bem escura, teria quase zero, como acontece com o meio-dia.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.ler import ler  # noqa: E402
from enefit.tratar import tirar_horas_vazias  # noqa: E402


def main():
    d = tirar_horas_vazias(ler("consumo"))
    producao = d[d.is_consumption == 0]
    hora, mes = producao.datetime.dt.hour, producao.datetime.dt.month
    print("produção média por linha (kWh)")
    print(producao.groupby([mes, hora]).target.mean().unstack()[[0, 12]].rename(columns={0: "meia-noite", 12: "meio-dia"}).round(2).to_string())

    noite = producao[hora == 0]
    por_unidade = noite.groupby(["prediction_unit_id", "county", "is_business", "product_type"]).target.sum().sort_values(ascending=False)
    print(f"\nmeia-noite: média {noite.target.mean():.2f}; zeros em {100 * (noite.target == 0).mean():.0f}% das linhas; meio-dia: média {producao[hora == 12].target.mean():.0f}")
    print("\nquem produz à meia-noite (% do total)")
    print((100 * por_unidade / por_unidade.sum()).head(6).round(1).to_string())


if __name__ == "__main__":
    main()
