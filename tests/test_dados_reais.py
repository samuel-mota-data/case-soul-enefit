"""Conferem as decisões nos dados do Kaggle. São pulados se a base não estiver baixada."""
import pandas as pd
import pytest

from enefit import tratar
from enefit.ler import BRUTOS, ler

pytestmark = pytest.mark.skipif(not (BRUTOS / "train.csv").exists(), reason="dados do Kaggle não baixados")


@pytest.fixture(scope="module")
def consumo():
    return ler("consumo")


@pytest.fixture(scope="module")
def precos():
    return tratar.precos_no_horario_da_estonia(ler("precos_luz"))


def horas_que_faltam(datas, inicio, fim):
    return set(pd.date_range(inicio, fim, freq="h")) - set(datas)


def test_so_saem_as_quatro_horas_da_mudanca_de_relogio(consumo):
    vazias = consumo[consumo.target.isna()]
    esperado = ["2021-10-31 03:00", "2022-03-27 03:00", "2022-10-30 03:00", "2023-03-26 03:00"]
    assert sorted(vazias.datetime.unique()) == [pd.Timestamp(h) for h in esperado]
    assert len(consumo) - len(tratar.tirar_horas_vazias(consumo)) == 528


def test_pico_de_preco_bate_com_o_regulador_da_estonia(precos):
    # Autoridade de Concorrência da Estônia: 4.000 €/MWh das 18:00 às 19:00 de 17/08/2022.
    pico = precos.loc[precos.euros_per_mwh.idxmax()]
    assert (pico.euros_per_mwh, pico.forecast_date) == (4000.0, pd.Timestamp("2022-08-17 18:00"))


def test_depois_de_corrigir_preco_e_consumo_pulam_a_mesma_hora(consumo, precos):
    # No arquivo original o preço pula a 2h. Corrigido, pula a 3h, como o consumo.
    primavera = {pd.Timestamp("2022-03-27 03:00"), pd.Timestamp("2023-03-26 03:00")}
    assert horas_que_faltam(precos.forecast_date, precos.forecast_date.min(), precos.forecast_date.max()) == primavera
    assert primavera <= set(consumo[consumo.target.isna()].datetime)


def test_49_pontos_cobrem_15_condados():
    pontos = ler("pontos").dropna(subset=["county"])
    assert (len(pontos), pontos.county.nunique()) == (49, 15)


def test_tempo_de_tartu_usa_a_media_dos_seus_quatro_pontos():
    tempo = ler("tempo_previsto", nrows=112 * 48)
    pontos = ler("pontos")
    saida = tratar.tempo_por_condado(tempo, pontos)
    assert len(saida) == 16 * 48  # 15 condados com pontos + o condado 12
    tartu = pontos[pontos.county == 11]
    hora = saida.forecast_datetime.iloc[12]
    na_mao = tempo[(tempo.forecast_datetime == hora)].assign(la=lambda d: d.latitude.round(1), lo=lambda d: d.longitude.round(1))
    na_mao = na_mao.merge(tartu.assign(la=tartu.latitude.round(1), lo=tartu.longitude.round(1))[["la", "lo"]], on=["la", "lo"])
    assert len(na_mao) == 4
    obtido = saida[(saida.county == 11) & (saida.forecast_datetime == hora)].temperature.item()
    assert obtido == pytest.approx(na_mao.temperature.mean())
