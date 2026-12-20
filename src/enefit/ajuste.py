"""O saldo de todos os clientes, com dois ajustes no consumo das empresas: o aviso das festas e a correção de erros seguidos.

Aviso das festas: no fim do ano a empresa para, e em janeiro ela volta. A data está no calendário, então dá para avisar antes.
O tamanho foi aprendido nas seis rodadas, no inverno de 2021, e vale do inverno seguinte em diante.
Correção: às 11h da véspera, o último dia completo é D-2. Se as empresas erraram para o mesmo lado em D-3 e D-2, a previsão de D
desconta metade desse erro. Quando o erro troca de lado, a correção desliga sozinha.
Só as empresas: o erro delas dura dias. O da produção solar muda com o céu, e corrigir por ele piora.
Testes: scripts/investigacoes/aviso_das_festas.py e erros_seguidos.py.
"""
import numpy as np
import pandas as pd

from enefit.confianca import largura_da_faixa
from enefit.linha_de_base import ATRASO_MINIMO, INICIO_DO_TESTE

DIAS_SEGUIDOS = 2
PARTE = 0.5  # descontar o erro inteiro piora: o tempo de amanhã é outro

# (primeiro dia, último dia, quanto do previsto as empresas consumiram nesses dias em 2021/22)
FESTAS = [
    ((12, 23), (12, 26), 0.83),  # a empresa para já na véspera
    ((12, 27), (1, 1), 0.94),  # entre o Natal e o Ano-Novo, parte continua parada
    ((1, 2), (1, 9), 1.21),  # a empresa volta, e a memória de 7 dias ainda está cheia de festa
]


def fator_das_festas(datas: pd.DatetimeIndex, desde: pd.Timestamp = INICIO_DO_TESTE) -> pd.Series:
    """Por quanto multiplicar a previsão das empresas em cada hora. 1 fora das festas, e antes de o número existir."""
    dia = datas.month * 100 + datas.day
    fator = pd.Series(1.0, index=datas)
    for (mes, primeiro), (mes_fim, ultimo), quanto in FESTAS:
        inicio, fim = mes * 100 + primeiro, mes_fim * 100 + ultimo
        dentro = (dia >= inicio) & (dia <= fim) if inicio <= fim else (dia >= inicio) | (dia <= fim)
        fator[dentro & (datas >= desde)] = quanto
    return fator


def correcao(real: pd.Series, previsto: pd.Series, dias: int = DIAS_SEGUIDOS, parte: float = PARTE) -> pd.Series:
    """Quanto tirar da previsão em cada hora. As séries têm data e hora no índice. Zero quando não há erro seguido."""
    erro = previsto - real
    por_dia = erro.groupby(erro.index.normalize()).mean().asfreq("D")
    mesmo_lado = np.sign(por_dia).rolling(dias).sum().abs() == dias
    tirar = (por_dia.rolling(dias).mean() * parte).where(mesmo_lado, 0).shift(ATRASO_MINIMO, freq="D")
    return pd.Series(tirar.reindex(previsto.index.normalize()).fillna(0).to_numpy(), index=previsto.index)


def saldo(p: pd.DataFrame) -> pd.DataFrame:
    """Soma todas as unidades, hora a hora, em MWh: consumo menos produção. Abaixo de zero, sobra energia.

    `sem_correcao` é a soma das previsões do modelo; `previsto` é a que vale, já ajustada; `largura` é a da faixa.
    Nas festas vale só o aviso: corrigir por cima contaria o mesmo erro duas vezes.
    """
    sinal = np.where(p.lado == 1, 1, -1) / 1000
    valores = p[["target", "linha_base", "previsto"]].mul(sinal, axis=0)
    s = valores.groupby(p.datetime).sum(min_count=1).rename(columns={"previsto": "sem_correcao"})
    das_empresas = (p.lado == 1) & (p.is_business == 1)
    empresas = valores[das_empresas].groupby(p.datetime[das_empresas]).sum(min_count=1)
    fator = fator_das_festas(empresas.index)
    ajuste = (empresas.previsto * (fator - 1)).where(fator != 1, -correcao(empresas.target, empresas.previsto))
    s["festas"] = (fator != 1).reindex(s.index, fill_value=False)
    s["corrigiu"] = ajuste.reindex(s.index).fillna(0)
    s["previsto"] = s.sem_correcao + s.corrigiu
    return s.assign(largura=largura_da_faixa(s.target, s.previsto))
