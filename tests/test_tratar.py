"""Testes rápidos, com dados inventados: rodam sem baixar nada do Kaggle."""
import pandas as pd

from enefit import tratar


def test_hora_vazia_sai_e_zero_fica():
    consumo = pd.DataFrame({"target": [10.0, None, 0.0]})
    assert tratar.tirar_horas_vazias(consumo).target.tolist() == [10.0, 0.0]


def test_radiacao_fica_como_veio_na_versao_1_e_zera_na_versao_2():
    tempo = pd.DataFrame({"direct_solar_radiation": [-0.3, 5.0], "surface_solar_radiation_downwards": [-0.1, 9.0]})
    assert tratar.radiacao(tempo).direct_solar_radiation.tolist() == [-0.3, 5.0]
    assert tratar.radiacao(tempo, zerar_negativos=True).direct_solar_radiation.tolist() == [0.0, 5.0]


def test_ponto_sem_condado_fica_fora_e_condado_12_recebe_a_media_do_pais():
    hora = pd.Timestamp("2022-06-15 12:00")
    tempo = pd.DataFrame({
        "latitude": [58.2, 58.5000001, 59.4, 57.6], "longitude": [26.7, 26.7, 24.7, 23.2], "sol": [100.0, 300.0, 800.0, 999.0],
        "origin_datetime": hora, "forecast_datetime": hora, "hours_ahead": 1, "data_block_id": 1,
    })
    pontos = pd.DataFrame({"latitude": [58.2, 58.5, 59.4, 57.6], "longitude": [26.7, 26.7, 24.7, 23.2], "county": [11, 11, 0, None]})
    saida = tratar.tempo_por_condado(tempo, pontos)
    # O condado 12 recebe a média dos três pontos com condado: (100 + 300 + 800) / 3.
    assert saida[["county", "sol"]].values.tolist() == [[0, 800.0], [11, 200.0], [12, 400.0]]


def test_preco_anda_uma_hora_e_vira_o_dia():
    precos = pd.DataFrame({"forecast_date": pd.to_datetime(["2022-08-17 17:00", "2022-08-17 23:00"]), "euros_per_mwh": [4000.0, 509.26]})
    saida = tratar.precos_no_horario_da_estonia(precos)
    assert saida.forecast_date.astype(str).tolist() == ["2022-08-17 18:00:00", "2022-08-18 00:00:00"]
    assert saida.euros_per_mwh.tolist() == [4000.0, 509.26]
