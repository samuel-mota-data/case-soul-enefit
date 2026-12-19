"""Modelo do consumo, um degrau de cada vez (ablação).

A escolha usa dez/2021 a mai/2022 (treina até um mês e prevê o seguinte). O ano de teste só confere.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit import arvores  # noqa: E402
from enefit.consumo import mesma_hora, nivel_recente  # noqa: E402
from enefit.ler import ler  # noqa: E402
from enefit.linha_de_base import INICIO_DO_TESTE, ultimo_do_mesmo_tipo as linha_base  # noqa: E402
from enefit.montar import montar  # noqa: E402
from enefit.producao import SOL  # noqa: E402
from enefit.tratar import precos_no_horario_da_estonia  # noqa: E402

CAUSAS = ["temperature", SOL, "dia_de_descanso", "hora", "is_business", "kw_por_ponto"]
COM_MEMORIA = [*CAUSAS, "ritmo"]
COM_CEU = [*COM_MEMORIA, "luz", "cloudcover_total", "direct_solar_radiation"]
COM_PRODUTOR = [*COM_CEU, "prediction_unit_id"]


# A memória diz como foi; estas colunas dizem o que muda amanhã em relação aos dias lembrados.
MUDANCA = ["mudou_frio", "mudou_sol"]


def tabela():
    d = montar(1).dropna(subset=[SOL, "installed_capacity"])
    d["linha_base"], d["mes_ano"] = linha_base(d), d.datetime.dt.to_period("M").astype(str)
    d["kw_por_ponto"] = d.installed_capacity / d.eic_count
    for dias in (3, 7, 14, 28):
        d[f"nivel_{dias}d"] = nivel_recente(d, dias)
    d["mesma_hora"] = mesma_hora(d, 3)
    for vezes in (1, 7):
        d[f"mesma_hora_{vezes}"] = mesma_hora(d, vezes)
    for nome, coluna in {"mudou_frio": "temperature", "mudou_sol": SOL}.items():
        d[nome] = d[coluna] - mesma_hora(d.assign(target=d[coluna]), 3)
    # O preço de D não saiu às 11h: usamos o de D-1, na mesma hora.
    preco = precos_no_horario_da_estonia(ler("precos_luz"))[["forecast_date", "euros_per_mwh"]]
    d = d.merge(preco.assign(datetime=preco.forecast_date + pd.Timedelta(days=1)).drop(columns="forecast_date"), on="datetime", how="left", validate="many_to_one")
    # O preço do próprio dia é vazamento. Está aqui só para medir o limite: se nem ele ajuda, o preço não faz falta.
    d = d.merge(preco.rename(columns={"forecast_date": "datetime", "euros_per_mwh": "preco_do_dia"}), on="datetime", how="left", validate="many_to_one")
    return d[(d[[c for c in d if c.startswith("nivel_")]] > 0).all(axis=1) & d.mesma_hora.notna()].reset_index(drop=True)


def main():
    d = tabela()
    escolha, teste = d[d.datetime < INICIO_DO_TESTE], d[(d.datetime >= INICIO_DO_TESTE) & d.linha_base.notna()]
    meses = [m for m in sorted(escolha.mes_ano.unique()) if m >= "2021-12"]

    def um_modelo(colunas, escala, **opcoes):
        def prever(a, b):
            # ritmo: como a mesma hora costuma ser em relação à escala do grupo
            a, b = (x.assign(ritmo=x.mesma_hora / x[escala], ritmo_1=x.mesma_hora_1 / x[escala], ritmo_7=x.mesma_hora_7 / x[escala]) for x in (a, b))
            return arvores.prever(arvores.treinar(a, colunas, escala, **opcoes), b, escala)
        return prever

    def dois_modelos(colunas, escala):
        def prever(a, b):
            return pd.concat([um_modelo(colunas, escala)(a[a.dia_de_descanso == t], b[b.dia_de_descanso == t]) for t in (0, 1)])
        return prever

    testes = {
        "linha de base": lambda a, b: b.linha_base.dropna(),
        "média de 3 dias do mesmo tipo": lambda a, b: b.mesma_hora,
        "frio, sol e descanso, por ponto": um_modelo(CAUSAS, "eic_count"),
        "idem, pelo nível de 14 dias": um_modelo(CAUSAS, "nivel_14d"),
        "+ ritmo da mesma hora": um_modelo(COM_MEMORIA, "nivel_14d"),
        "   com nível de 3 dias": um_modelo(COM_MEMORIA, "nivel_3d"),
        "   com nível de 7 dias": um_modelo(COM_MEMORIA, "nivel_7d"),
        "   com nível de 28 dias": um_modelo(COM_MEMORIA, "nivel_28d"),
        "+ luz, nuvens e sol direto (14 d)": um_modelo(COM_CEU, "nivel_14d"),
        "+ qual é o produtor (14 d)": um_modelo(COM_PRODUTOR, "nivel_14d"),
        "+ preço da véspera (14 d)": um_modelo([*COM_PRODUTOR, "euros_per_mwh"], "nivel_14d"),
        "ritmo + o que muda amanhã (7 d)": um_modelo([*COM_MEMORIA, *MUDANCA], "nivel_7d"),
        "amanhã + preço da véspera (7 d)": um_modelo([*COM_MEMORIA, *MUDANCA, "euros_per_mwh"], "nivel_7d"),
        "amanhã + preço do dia, vazamento": um_modelo([*COM_MEMORIA, *MUDANCA, "preco_do_dia"], "nivel_7d"),
        "+ ritmo de 1 e de 7 dias (7 d)": um_modelo([*COM_MEMORIA, *MUDANCA, "ritmo_1", "ritmo_7"], "nivel_7d"),
        "+ qual é o produtor (7 d)": um_modelo([*COM_MEMORIA, *MUDANCA, "ritmo_1", "ritmo_7", "prediction_unit_id"], "nivel_7d"),
        "tudo isso, 63 folhas (7 d)": um_modelo([*COM_MEMORIA, *MUDANCA, "ritmo_1", "ritmo_7", "prediction_unit_id"], "nivel_7d", num_leaves=63),
        "dois modelos: útil e descanso": dois_modelos(COM_PRODUTOR, "nivel_14d"),
    }
    so = sys.argv[1:]  # ex.: "amanhã" roda só os testes com essa palavra no nome
    for nome, prever in testes.items():
        if so and not any(palavra in nome for palavra in so):
            continue
        mes_a_mes = pd.concat([prever(escolha[escolha.mes_ano < m], escolha[escolha.mes_ano == m]) for m in meses])
        erros = [(d.target[p.index] - p).abs() for p in (mes_a_mes, prever(escolha, teste))]
        empresa = d.is_business[erros[1].index] == 1
        print(f"{nome:36s} escolha {erros[0].mean():.2f} | teste {erros[1].mean():.2f} | empresa {erros[1][empresa].mean():.1f} | residência {erros[1][~empresa].mean():.1f}", flush=True)


if __name__ == "__main__":
    main()
