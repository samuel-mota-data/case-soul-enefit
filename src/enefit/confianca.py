"""Grau de confiança: em vez de um número só, uma faixa em volta da previsão.

A faixa sai dos erros que o próprio modelo cometeu na mesma hora, nos últimos dias conhecidos. Assim ela se ajusta
sozinha: se o modelo começa a errar mais, a faixa abre.
"""
import pandas as pd

from enefit.linha_de_base import ATRASO_MINIMO

DIAS = 30
CONFIANCA = 0.8  # promessa: o valor real cai dentro da faixa em 8 de cada 10 horas
# Pedindo 80% dos erros passados, a faixa entregava 77% nas seis rodadas: o futuro erra um pouco mais que o passado.
# Pedindo 84%, entrega 80%. Escolhido em scripts/investigacoes/erros_seguidos.py, antes de medir no ano de teste.
PEDIDO = 0.84


def largura_da_faixa(real: pd.Series, previsto: pd.Series, dias: int = DIAS, pedido: float = PEDIDO) -> pd.Series:
    """Quanto somar e tirar da previsão em cada hora. As séries têm data e hora no índice.

    Para o dia D, usa os erros até D-2, o último dia completo às 11h da véspera. Fica vazia até juntar dias suficientes.
    """
    erro = (real - previsto).abs()
    por_dia = erro.groupby([erro.index.normalize().rename("dia"), erro.index.hour.rename("hora")]).mean().unstack("hora").asfreq("D")
    largura = por_dia.rolling(dias, min_periods=min(dias, DIAS) * 4 // 5).quantile(pedido).shift(ATRASO_MINIMO, freq="D")
    chave = pd.MultiIndex.from_arrays([previsto.index.normalize(), previsto.index.hour])
    return pd.Series(largura.stack().reindex(chave).to_numpy(), index=previsto.index)
