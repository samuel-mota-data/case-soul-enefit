"""Quanto vale cada variável em uso? Tira uma de cada vez, treina o LightGBM de novo e mede quanto o erro sobe.

Mede em tudo e só nas horas em que a variável tem algo a dizer (neve no chão, dia de descanso, mudança grande de frio).
Seis rodadas, de dez/2021 a mai/2022, treinando só com o que veio antes. O ano de teste não entra.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit import arvores, previsao  # noqa: E402

MESES = pd.period_range("2021-12", "2022-05", freq="M")
SOL = "surface_solar_radiation_downwards"
TIRAR = {
    0: {"potência": ["installed_capacity"], "sol previsto": [SOL], "sol direto": ["direct_solar_radiation"], "sol previsto e direto": [SOL, "direct_solar_radiation"],
        "nuvens": ["cloudcover_total", "cloudcover_low"], "temperatura": ["temperature"], "luz": ["luz"], "hora": ["hora"], "luz e hora": ["luz", "hora"],
        "descanso": ["dia_de_descanso"], "neve": ["neve_96h"], "memória": ["rendimento_14d"], "casa ou empresa": ["is_business"], "unidade": ["prediction_unit_id"]},
    1: {"frio previsto": ["temperature"], "sol previsto": [SOL], "mudança no frio": ["mudou_frio"], "mudança no sol": ["mudou_sol"],
        "as duas mudanças": ["mudou_frio", "mudou_sol"], "hora": ["hora"], "descanso": ["dia_de_descanso"], "memória": ["ritmo"],
        "casa ou empresa": ["is_business"], "kW por ponto": ["kw_por_ponto"]},
}


def main():
    tabelas = previsao.carregar()
    for lado, (modulo, escala) in previsao.MODELOS.items():
        d = tabelas[lado]
        mes, vale = d.datetime.dt.to_period("M"), d.linha_base.notna() & (d[escala] > 0)
        rodadas = [(d[(mes < m) & (d[escala] > 0)], d[(mes == m) & vale]) for m in MESES]
        prever = lambda colunas: pd.concat([arvores.prever(arvores.treinar(a, colunas, escala), b, escala) for a, b in rodadas])  # noqa: E731
        b = pd.concat([b for _, b in rodadas])
        onde = {"tudo": pd.Series(True, index=b.index), "descanso": b.dia_de_descanso == 1, "empresa no descanso": (b.dia_de_descanso == 1) & (b.is_business == 1)}
        if lado == 0:
            onde |= {"neve no chão, 10h às 15h": (b.neve_96h > 0.01) & b.datetime.dt.hour.between(10, 15)}
        else:
            onde |= {"frio mudou mais de 5 °C": b.mudou_frio.abs() > 5, "sol mudou mais de 150": b.mudou_sol.abs() > 150}
        erro = lambda p: {k: (p - b.target).abs()[v].mean() for k, v in onde.items()}  # noqa: E731
        linhas = {"todas em uso": erro(prever(modulo.COLUNAS)), "linha de base": erro(b.linha_base)}
        for nome, fora in TIRAR[lado].items():
            assert set(fora) <= set(modulo.COLUNAS), fora
            linhas["sem " + nome] = erro(prever([c for c in modulo.COLUNAS if c not in fora]))
        t = pd.DataFrame(linhas).T
        print(f"\n{['PRODUÇÃO', 'CONSUMO'][lado]}: erro médio, kWh por unidade e hora\n" + t.round(2).to_string(), flush=True)
        print("quanto sobe sem ela\n" + (t - t.iloc[0]).iloc[2:].sort_values("tudo", ascending=False).round(2).to_string(), flush=True)


if __name__ == "__main__":
    main()
