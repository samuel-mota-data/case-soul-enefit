import numpy as np
import pandas as pd

from enefit.producao import NEVE, SOL, prever


def dados(n, semente):
    r = np.random.default_rng(semente)
    d = pd.DataFrame({"is_business": r.integers(0, 2, n), SOL: r.uniform(0, 800, n), "installed_capacity": r.uniform(100, 5000, n),
                      "dia_de_descanso": r.integers(0, 2, n), NEVE: r.choice([0.0, 5.0], n)})
    # quem tem neve recente produz metade
    return d.assign(target=d[SOL] * d.installed_capacity * 0.0005 * np.where(d[NEVE] > 0, 0.5, 1.0))


def test_modelo_aprende_que_a_neve_reduz_a_producao():
    teste = dados(500, semente=2)
    previsto = prever(dados(2000, semente=1), teste)
    assert (previsto - teste.target).abs().max() < 0.01


def test_producao_prevista_nunca_e_negativa():
    treino = dados(2000, semente=1).assign(target=lambda x: x.target - 50)
    assert prever(treino, dados(500, semente=2)).min() >= 0
