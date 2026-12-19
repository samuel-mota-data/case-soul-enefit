"""E se a previsão do tempo acertasse 100%? Quanto do erro do modelo vem dela?

Dois LightGBM, iguais em tudo, treinados com o que veio antes de junho de 2022 e medidos no ano seguinte:
- "previsão do tempo": o de sempre, com a previsão feita na véspera;
- "tempo que fez": as colunas do tempo do dia previsto trocadas pelo tempo medido. Na vida real é impossível,
  porque às 11h da véspera esse tempo ainda não aconteceu. Serve só para medir o teto;
- "os dois": a previsão e, junto, o tempo que fez. Com mais informação e nada a menos, é o teto mais justo.
O passado (memória, neve, nível dos últimos dias) fica igual nos dois. O relógio do tempo medido é corrigido no inverno
(ver relogio_do_tempo_medido.py). Só o LightGBM: a rede levaria 43 minutos por versão.

Também liga, dia a dia, o erro do modelo ao erro da previsão do sol. Guarda dados/processados/tempo_perfeito_por_dia.parquet.
Demora uns 10 minutos.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit import arvores, consumo, previsao, servico  # noqa: E402
from enefit.linha_de_base import INICIO_DO_TESTE, mesma_hora  # noqa: E402
from enefit.montar import PROCESSADOS, tempo_medido  # noqa: E402
from enefit.producao import SOL  # noqa: E402

FIM = "2023-06-01"
# coluna da previsão -> coluna do tempo medido, e o fator para ficar na mesma unidade (nuvens: % -> fração)
TROCA = {SOL: ("shortwave_radiation", 1), "direct_solar_radiation": ("direct_solar_radiation", 1),
         "cloudcover_total": ("cloudcover_total", .01), "cloudcover_low": ("cloudcover_low", .01), "temperature": ("temperature", 1)}


def medido_corrigido() -> pd.DataFrame:
    """No inverno, o tempo medido chega 1 hora atrasado: volta 1 hora. Na hora que se repete em outubro, fica a primeira."""
    t = tempo_medido()
    relogio = t.datetime.dt.tz_localize("Europe/Tallinn", ambiguous=False, nonexistent="shift_forward")
    inverno = relogio.map(lambda x: x.dst().total_seconds() == 0)
    t = t.assign(datetime=t.datetime - pd.to_timedelta(inverno.astype(int), unit="h"))
    return t.drop_duplicates(["county", "datetime"])[["county", "datetime", *{m for m, _ in TROCA.values()}]]


def com_tempo_que_fez(d: pd.DataFrame, medido: pd.DataFrame) -> pd.DataFrame:
    m = d[["county", "datetime"]].merge(medido, on=["county", "datetime"], how="left", validate="many_to_one")
    e = d.copy()
    for previsto, (coluna, fator) in TROCA.items():
        e[previsto] = m[coluna].to_numpy() * fator
    if "mudou_frio" in e:  # no consumo: o que muda em relação aos dias lembrados, agora com o tempo que fez
        for nome, coluna in {"mudou_frio": "temperature", "mudou_sol": SOL}.items():
            e[nome] = e[coluna] - mesma_hora(e.assign(target=e[coluna]), consumo.DIAS_LEMBRADOS)
    return e


def main():
    tabelas, medido = servico.tabelas(), medido_corrigido()
    partes = []
    for lado, (modulo, escala) in previsao.MODELOS.items():
        d = tabelas[lado]
        e = com_tempo_que_fez(d, medido)
        ok = e[modulo.COLUNAS].notna().all(axis=1) & d[modulo.COLUNAS].notna().all(axis=1)
        d, e = d[ok], e[ok]
        extra = [c for c in modulo.COLUNAS if c in TROCA or c.startswith("mudou_")]
        dois = d.join(e[extra].add_suffix("_que_fez"))
        colunas_dos_dois = [*modulo.COLUNAS, *[c + "_que_fez" for c in extra]]
        treino = d.datetime < INICIO_DO_TESTE
        teste = (d.datetime >= INICIO_DO_TESTE) & (d.datetime < FIM)
        p = d.loc[teste, ["lado", "datetime", "prediction_unit_id", "is_business", "target", "linha_base", SOL]].copy()
        p["sol_que_fez"] = e.loc[teste, SOL]
        p["previsao"] = arvores.prever(arvores.treinar(d[treino], modulo.COLUNAS, escala), d[teste], escala)
        p["tempo_que_fez"] = arvores.prever(arvores.treinar(e[treino], modulo.COLUNAS, escala), e[teste], escala)
        p["os_dois"] = arvores.prever(arvores.treinar(dois[treino], colunas_dos_dois, escala), dois[teste], escala)
        partes.append(p)
        print(f"{['produção', 'consumo'][lado]} pronta", flush=True)
    p = pd.concat(partes).dropna(subset=["target", "linha_base"])
    p = p[p.groupby(["datetime", "prediction_unit_id"]).lado.transform("size") == 2]  # mesmas horas nos dois lados

    modelos = ["linha_base", "previsao", "tempo_que_fez", "os_dois"]
    erro = p[modelos].sub(p.target, axis=0).abs()
    lado = p.lado.map({0: "produção", 1: "consumo"})
    quem = p.is_business.map({0: "casas", 1: "empresas"})
    print(f"\n{len(p):,} linhas. Erro médio por unidade e hora (kWh)")
    print(pd.concat([erro.mean().rename("juntos").to_frame().T, erro.groupby(lado).mean(), erro.groupby(lado + " " + quem).mean()]).round(1).to_string())
    print("\nErro em % da energia (soma dos erros ÷ soma da energia)")
    print((erro.groupby(lado).sum().div(p.target.groupby(lado).sum(), axis=0) * 100).round(1).to_string())

    # o saldo de todos os clientes: consumo menos produção, MWh
    sinal = np.where(p.lado == 1, 1, -1) / 1000
    s = p[["target", *modelos]].mul(sinal, axis=0).groupby(p.datetime).sum()
    es = s[modelos].sub(s.target, axis=0).abs()
    print("\nSaldo de todos os clientes, erro médio por hora (MWh)\n" + es.mean().round(2).to_string())
    for m in ("tempo_que_fez", "os_dois"):
        print(f"{m}: o erro do saldo cai {1 - es[m].mean() / es.previsao.mean():.1%}")
    # só a produção, somada: o lado em que o sol pesa
    pr = p[p.lado == 0]
    ep = pr[["target", *modelos]].groupby(pr.datetime).sum().div(1000)
    ep = ep[modelos].sub(ep.target, axis=0).abs()
    print("\nSó a produção de todos os clientes, erro médio por hora (MWh)\n" + ep.mean().round(2).to_string())
    print("\nPor mês (saldo, MWh)\n" + es.groupby(es.index.to_period("M")).mean().round(2).to_string())

    # dia a dia: o erro da previsão do sol (média do país, horas de luz) contra o erro do modelo
    prod = p[p.lado == 0]
    sol = prod.groupby("datetime")[[SOL, "sol_que_fez"]].mean()
    sol = sol[sol.sol_que_fez > 0].groupby(sol[sol.sol_que_fez > 0].index.normalize()).mean()
    dia = pd.DataFrame({
        "erro_sol": (sol[SOL] - sol.sol_que_fez).abs() / sol.sol_que_fez,
        "erro_sol_wm2": (sol[SOL] - sol.sol_que_fez).abs(),  # em quantidade de sol: não favorece o inverno
        "sol_previsto": sol[SOL], "sol_que_fez": sol.sol_que_fez,
        **{f"erro_{m}": es[m].groupby(es.index.normalize()).mean() for m in modelos},
        **{f"producao_{m}": ep[m].groupby(ep.index.normalize()).mean() for m in modelos},
    }).dropna()
    nomes = ["acertou", "errou pouco", "errou médio", "errou muito"]
    dia["faixa_do_sol"] = pd.qcut(dia.erro_sol_wm2, 4, labels=nomes).astype(str)
    print("\nDias divididos em 4 grupos iguais pelo erro da previsão do sol, em W/m² (saldo e produção, MWh por hora)")
    print(dia.groupby("faixa_do_sol").agg(
        dias=("erro_sol", "size"), erro_do_sol=("erro_sol_wm2", "median"), erro_do_sol_pct=("erro_sol", "median"),
        saldo_modelo=("erro_previsao", "mean"), saldo_os_dois=("erro_os_dois", "mean"),
        producao_modelo=("producao_previsao", "mean"), producao_os_dois=("producao_os_dois", "mean")).reindex(nomes).round(2).to_string())
    print(f"\nCorrelação, dia a dia, entre o erro do sol (W/m²) e o erro do modelo: saldo {dia.erro_sol_wm2.corr(dia.erro_previsao):.2f};"
          f" só a produção {dia.erro_sol_wm2.corr(dia.producao_previsao):.2f}")
    print("\n06/04/2023, o pior dia\n" + dia.loc["2023-04-06"].drop("faixa_do_sol").astype(float).round(2).to_string())
    dia.to_parquet(PROCESSADOS / "tempo_perfeito_por_dia.parquet")


if __name__ == "__main__":
    main()
