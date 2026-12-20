import numpy as np
import pandas as pd

from enefit.confianca import largura_da_faixa

HORAS = pd.date_range("2022-01-01", periods=24 * 60, freq="h")
SORTE = np.random.default_rng(0)
PREVISTO = pd.Series(100.0, index=HORAS)
REAL = PREVISTO + SORTE.normal(0, 10, len(HORAS))


def test_a_faixa_nao_espia_a_vespera_nem_o_proprio_dia():
    dia = pd.Timestamp("2022-02-20")
    estragado = REAL.where(REAL.index < dia - pd.Timedelta(days=1), 9999.0)
    antes, depois = largura_da_faixa(REAL, PREVISTO), largura_da_faixa(estragado, PREVISTO)
    no_dia = antes.index.normalize() == dia
    assert antes[no_dia].notna().all()
    pd.testing.assert_series_equal(antes[no_dia], depois[no_dia])


def test_a_faixa_cumpre_a_promessa_quando_o_erro_e_estavel():
    largura = largura_da_faixa(REAL, PREVISTO)
    dentro = ((REAL - PREVISTO).abs() <= largura)[largura.notna()]
    assert 0.78 < dentro.mean() < 0.88  # pede 84% dos erros passados para entregar perto de 80%


def test_sem_historico_nao_ha_faixa():
    assert largura_da_faixa(REAL, PREVISTO).iloc[:24].isna().all()
