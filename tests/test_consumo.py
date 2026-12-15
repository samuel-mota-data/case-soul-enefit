import pandas as pd

from enefit.consumo import mesma_hora, nivel_recente


def consumo_com_o_numero_do_dia():
    horas = pd.date_range("2022-02-07", "2022-03-06 23:00", freq="h")
    return pd.DataFrame({"prediction_unit_id": 1, "datetime": horas, "target": horas.day_of_year * 1.0})


def em(serie, d, hora):
    return serie[d.datetime == hora].item()


def test_mesma_hora_copia_o_ultimo_dia_do_mesmo_tipo_e_sabe_dos_feriados():
    d = consumo_com_o_numero_do_dia()
    m = mesma_hora(d, vezes=1)
    dia = lambda texto: pd.Timestamp(texto).day_of_year  # noqa: E731
    assert em(m, d, "2022-02-22 14:00") == dia("2022-02-18")  # terça copia a sexta
    assert em(m, d, "2022-02-24 14:00") == dia("2022-02-20")  # feriado na quinta copia o domingo
    assert em(m, d, "2022-02-28 14:00") == dia("2022-02-25")  # segunda copia a sexta, e não o feriado


def test_mesma_hora_com_varias_vezes_tira_a_media():
    d = consumo_com_o_numero_do_dia()
    esperado = (pd.Timestamp("2022-02-18").day_of_year + pd.Timestamp("2022-02-17").day_of_year) / 2
    assert em(mesma_hora(d, vezes=2), d, "2022-02-22 14:00") == esperado


def test_nivel_recente_para_dois_dias_antes():
    d = consumo_com_o_numero_do_dia()
    assert em(nivel_recente(d, dias=1), d, "2022-02-22 14:00") == pd.Timestamp("2022-02-20").day_of_year
