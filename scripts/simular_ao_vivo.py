"""Repete o ano de teste como se fosse ao vivo: prevê, corrige se errou dias seguidos, dá a faixa, espera o real e mede o erro.

Usa dados/processados/previsoes_teste.parquet (scripts/medir_tudo.py), com o modelo em uso
(LightGBM + GRU), treinado uma vez, antes do ano de teste.
O que se mede é o saldo do grupo todo: consumo menos produção, em MWh.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from enefit.ajuste import saldo  # noqa: E402
from enefit.confianca import CONFIANCA  # noqa: E402
from enefit.montar import PROCESSADOS  # noqa: E402


def main():
    s = saldo(pd.read_parquet(PROCESSADOS / "previsoes_teste.parquet").dropna())
    erro = (s.previsto - s.target).abs()
    erro_linha_base = (s.linha_base - s.target).abs()
    com_faixa = s.largura.notna()
    dentro = (erro <= s.largura)[com_faixa]
    print(f"confiança prometida: {CONFIANCA:.0%}; entregue: {dentro.mean():.1%}, em {com_faixa.sum()} horas")
    print(f"faixa média: mais ou menos {s.largura.mean():.1f} MWh; erro médio: {erro.mean():.1f} MWh")
    antes, ligada = (s.sem_correcao - s.target).abs(), s.corrigiu != 0
    print(f"correção ligada em {ligada.groupby(s.index.normalize()).first().sum()} dias; erro do saldo {antes.mean():.2f} sem ela, {erro.mean():.2f} com ela")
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
