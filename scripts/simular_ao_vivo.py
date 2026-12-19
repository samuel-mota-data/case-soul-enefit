"""Repete o ano de teste como se fosse ao vivo: prevê, dá a faixa de confiança, espera o valor real e mede o erro.

Usa dados/processados/previsoes_teste.parquet (scripts/medir_tudo.py), com o modelo em uso
(LightGBM + GRU), treinado uma vez, antes do ano de teste.
O que se mede é o saldo do grupo todo: consumo menos produção, em MWh.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from enefit.confianca import CONFIANCA, largura_da_faixa  # noqa: E402
from enefit.montar import PROCESSADOS  # noqa: E402


def saldo() -> pd.DataFrame:
    p = pd.read_parquet(PROCESSADOS / "previsoes_teste.parquet").dropna()
    sinal = np.where(p.lado == 1, 1, -1) / 1000
    s = p[["target", "linha_base", "previsto"]].mul(sinal, axis=0).groupby(p.datetime).sum()
    return s.assign(largura=largura_da_faixa(s.target, s.previsto))


def main():
    s = saldo()
    erro = (s.previsto - s.target).abs()
    erro_linha_base = (s.linha_base - s.target).abs()
    com_faixa = s.largura.notna()
    dentro = (erro <= s.largura)[com_faixa]
    print(f"confiança prometida: {CONFIANCA:.0%}; entregue: {dentro.mean():.1%}, em {com_faixa.sum()} horas")
    print(f"faixa média: mais ou menos {s.largura.mean():.1f} MWh; erro médio: {erro.mean():.1f} MWh")
    print("\npor mês (% dentro da faixa, erro do modelo, erro da linha de base)")
    mes = s.index.to_period("M")
    print(pd.DataFrame({"dentro": dentro.groupby(dentro.index.to_period("M")).mean() * 100, "modelo": erro.groupby(mes).mean(), "linha de base": erro_linha_base.groupby(mes).mean()}).round(1).to_string())

    dia = pd.DataFrame({"modelo": erro, "linha de base": erro_linha_base, "saldo real": s.target}).groupby(s.index.normalize()).mean()
    semana = dia[["modelo", "linha de base"]].rolling(7).mean().dropna()
    print(f"\nalarme: em {(semana.modelo > semana['linha de base']).sum()} de {len(semana)} dias, o modelo perdeu da linha de base na média dos últimos 7 dias")
    print("\nos 5 piores dias do modelo")
    print(dia.sort_values("modelo", ascending=False).head(5).round(1).to_string())


if __name__ == "__main__":
    main()
