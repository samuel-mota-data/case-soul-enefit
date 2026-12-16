"""A base do gás importa? Ela traz o preço do dia na bolsa, não quanto gás cada cliente usa.

Para prever o dia D, o preço mais novo que já se conhece às 11h é o de D-1 (mesmo data_block_id).
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit import arvores, consumo  # noqa: E402
from enefit.ler import ler  # noqa: E402
from enefit.linha_de_base import INICIO_DO_TESTE  # noqa: E402


def main():
    gas = ler("precos_gas")
    gas["preco_gas"] = gas[["lowest_price_per_mwh", "highest_price_per_mwh"]].mean(axis=1)
    print("1. O que a base tem")
    print(f"{len(gas)} dias, de {gas.forecast_date.min().date()} a {gas.forecast_date.max().date()}, um preço mínimo e um máximo por dia, igual para o país todo")
    print(f"vazios: {gas.isna().sum().sum()}; dias repetidos: {gas.forecast_date.duplicated().sum()}; mínimo maior que o máximo: {(gas.lowest_price_per_mwh > gas.highest_price_per_mwh).sum()}; "
          f"dias faltando: {len(pd.date_range(gas.forecast_date.min(), gas.forecast_date.max())) - len(gas)}")
    print(f"preço médio: menor {gas.preco_gas.min():.0f} em {gas.loc[gas.preco_gas.idxmin(), 'forecast_date'].date()}, maior {gas.preco_gas.max():.0f} em {gas.loc[gas.preco_gas.idxmax(), 'forecast_date'].date()}")

    luz = ler("precos_luz").set_index("forecast_date").euros_per_mwh.resample("D").mean()
    dia = pd.DataFrame({"gas": gas.set_index("forecast_date").preco_gas, "luz": luz}).dropna()
    print("\n2. Gás e preço da luz, dia a dia")
    print(f"tudo junto: {dia.gas.corr(dia.luz):.2f}; média da semana: {dia.resample('W').mean().corr().iloc[0, 1]:.2f}; mudança de uma semana para a outra: {dia.resample('W').mean().diff().corr().iloc[0, 1]:.2f}")

    d = consumo.carregar().merge(gas[["data_block_id", "preco_gas"]], on="data_block_id", how="left", validate="many_to_one")
    print("\n3. Gás e consumo: um valor por semana, consumo em relação à média do próprio grupo")
    d["relativo"] = d.target / d.groupby("prediction_unit_id").target.transform("mean")
    d["semana"] = d.datetime.dt.to_period("W").dt.start_time
    for quem, g in d.groupby("is_business"):
        s = g.groupby("semana")[["relativo", "preco_gas", "temperature"]].mean()
        # tira o efeito do frio e da época do ano: compara só a mudança de uma semana para a outra
        m = s.diff().dropna()
        print(f"{'empresa' if quem else 'residência'}: tudo junto {s.relativo.corr(s.preco_gas):.2f}; mudança da semana {m.relativo.corr(m.preco_gas):.2f} (a do frio: {m.relativo.corr(m.temperature):.2f})")

    # Tratado como o frio: o que mudou em relação aos dias lembrados, e não o preço em si.
    d["mudou_gas"] = d.preco_gas - consumo.mesma_hora(d.assign(target=d.preco_gas), consumo.DIAS_LEMBRADOS)
    mes = d.datetime.dt.to_period("M").astype(str)
    escolha = [m for m in sorted(mes.unique()) if "2021-12" <= m < "2022-06"]
    ano_de_teste = [m for m in sorted(mes.unique()) if m >= "2022-06"]

    def erro(colunas, inicio, alvo):
        a, b = d[d.datetime < inicio], d[alvo]
        return (arvores.prever(arvores.treinar(a, colunas, consumo.ESCALA), b, consumo.ESCALA) - b.target).abs()

    print("\n4. No modelo do consumo (erro)")
    opcoes = {"sem o gás": [], "preço do gás": ["preco_gas"], "quanto o gás mudou": ["mudou_gas"]}
    por_mes = {}
    for nome, extra in opcoes.items():
        colunas = [*consumo.COLUNAS, *extra]
        e = pd.concat([erro(colunas, f"{m}-01", mes == m) for m in escolha])
        unico = erro(colunas, INICIO_DO_TESTE, d.datetime >= INICIO_DO_TESTE)
        mensal = pd.concat([erro(colunas, f"{m}-01", mes == m) for m in ano_de_teste])
        por_mes[nome] = unico.groupby(mes).mean()
        print(f"{nome}: escolha {e.mean():.1f}; teste {unico.mean():.1f}; teste, treinado de novo a cada mês {mensal.mean():.1f}")

    print("\n5. Por que o preço do gás piora? Mês a mês, e quanto do mês teve preço que o treino nunca viu")
    visto = d.preco_gas[d.datetime < INICIO_DO_TESTE]
    print(f"preço no treino: de {visto.min():.0f} a {visto.max():.0f}")
    fora = ((d.preco_gas > visto.max()) | (d.preco_gas < visto.min()))[d.datetime >= INICIO_DO_TESTE].groupby(mes).mean() * 100
    print(pd.DataFrame(por_mes).assign(**{"preço médio": d.preco_gas.groupby(mes).mean(), "% nunca visto": fora}).loc["2022-06":].round(1).to_string())


if __name__ == "__main__":
    main()
