import pandas as pd

from enefit.montar import neve_acumulada


def test_neve_acumulada_so_usa_o_que_foi_medido_ate_as_10h_da_vespera():
    horas = pd.date_range("2022-01-01", "2022-01-04 23:00", freq="h")
    medido = pd.DataFrame({"county": 0, "datetime": horas, "snowfall": 0.0}).set_index("datetime")
    medido.loc["2022-01-02 10:00", "snowfall"] = 1.0  # última hora que entra na previsão do dia 3
    medido.loc["2022-01-02 11:00", "snowfall"] = 5.0  # ainda não existe às 11h: só entra no dia 4
    neve = neve_acumulada(medido.reset_index(), horas=24).set_index("dia").neve
    assert neve["2022-01-03"] == 1.0
    assert neve["2022-01-04"] == 5.0
