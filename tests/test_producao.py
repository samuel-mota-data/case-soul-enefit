import numpy as np
import pandas as pd

from enefit.producao import MEMORIA, NEVE, SOL, prever, rendimento_recente


def dados(n, semente):
    r = np.random.default_rng(semente)
    d = pd.DataFrame({"is_business": r.integers(0, 2, n), SOL: r.uniform(0, 800, n), "installed_capacity": r.uniform(100, 5000, n),
                      "dia_de_descanso": r.integers(0, 2, n), NEVE: r.choice([0.0, 5.0], n),
                      MEMORIA: r.uniform(0, 0.001, n)})
    # quem tem neve recente produz metade
    return d.assign(target=d[SOL] * d.installed_capacity * 0.0005 * np.where(d[NEVE] > 0, 0.5, 1.0))


def test_modelo_aprende_que_a_neve_reduz_a_producao():
    teste = dados(500, semente=2)
    previsto = prever(dados(2000, semente=1), teste)
    assert (previsto - teste.target).abs().max() < 0.01


def test_producao_prevista_nunca_e_negativa():
    treino = dados(2000, semente=1).assign(target=lambda x: x.target - 50)
    assert prever(treino, dados(500, semente=2)).min() >= 0


def test_rendimento_recente_nao_enxerga_a_vespera():
    horas = pd.date_range("2022-03-01", "2022-03-10 23:00", freq="h")
    d = pd.DataFrame({"prediction_unit_id": 1, "is_business": 1, "datetime": horas, SOL: 100.0, "installed_capacity": 10.0})
    d["target"] = np.where(horas.day == 5, 500.0, 1000.0)  # só o dia 5 rende metade
    r = rendimento_recente(d, dias=1).groupby(horas.day).first()
    assert r[6] == 1.0  # na previsão do dia 6, o dia 5 ainda não chegou
    assert r[7] == 0.5
    assert r[8] == 1.0
