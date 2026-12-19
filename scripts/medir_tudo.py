"""Mede o modelo em uso (LightGBM + GRU) no ano de teste, de junho de 2022 a maio de 2023.

O modelo treina uma vez, com tudo antes de junho de 2022, e prevê os doze meses sem ver nada deles. É o mesmo arquivo
que o painel usa (modelos/conjunto.pt): se ele já existe, é reaproveitado.
Para saber se treinar de novo a cada mês ajuda, o LightGBM sozinho também é medido das duas formas (é rápido; a GRU
levaria horas).
Guarda as previsões em dados/processados/previsoes_teste.parquet. Demora perto de 40 minutos num processador comum (15, com o modelo já treinado).
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from enefit import previsao, servico  # noqa: E402
from enefit.montar import PROCESSADOS  # noqa: E402

INICIO, FIM = "2022-06-01", "2023-06-01"


def main():
    tabelas = servico.tabelas()
    servico.treinar()  # não faz nada se o modelo já está guardado
    guardado = servico.carregar_modelo()
    assert guardado["ate"] == INICIO, f"o modelo guardado aprendeu até {guardado['ate']}, e a medição precisa de {INICIO}"
    p = previsao.prever(guardado["modelos"], tabelas, INICIO, FIM)
    meses = pd.period_range(INICIO, "2023-05", freq="M")
    mensal = pd.concat([previsao.treinar_e_prever(tabelas, str(m.start_time), str((m + 1).start_time), redes=0) for m in meses], ignore_index=True)
    chave = ["lado", "datetime", "prediction_unit_id"]
    p = p.merge(mensal[[*chave, "lightgbm"]].rename(columns={"lightgbm": "lightgbm_mensal"}), on=chave, how="left", validate="one_to_one")
    p.to_parquet(PROCESSADOS / "previsoes_teste.parquet")

    p = p.dropna(subset=["target", "linha_base"])
    modelos = ["linha_base", "lightgbm", "lightgbm_mensal", "gru", "previsto"]
    erro = p[modelos].sub(p.target, axis=0).abs()
    lado = p.lado.map({0: "produção", 1: "consumo"})
    quem = p.is_business.map({0: "residência", 1: "empresa"})
    print(f"{len(p):,} linhas, valor médio {p.target.mean():.1f}. 'previsto' = LightGBM + GRU, o modelo em uso")
    print(pd.concat([erro.mean().rename("TUDO").to_frame().T, erro.groupby(lado).mean(), erro.groupby(lado + " " + quem).mean()]).round(1).to_string())
    print("\n" + erro.groupby(p.datetime.dt.to_period("M")).mean().round(1).to_string())


if __name__ == "__main__":
    main()
