import numpy as np
import pandas as pd

from enefit import arvores

COLUNAS = ["sol", "installed_capacity", "prediction_unit_id"]


def dados(potencia_maxima, produtores, semente):
    r = np.random.default_rng(semente)
    d = pd.DataFrame({"sol": r.uniform(0, 800, 4000), "installed_capacity": r.uniform(100, potencia_maxima, 4000), "prediction_unit_id": r.choice(produtores, 4000)})
    return d.assign(target=d.sol * d.installed_capacity * 0.0005)


def test_acerta_grupos_maiores_que_os_do_treino():
    # Os clientes instalam mais painéis com o tempo. Uma árvore sozinha não passa do maior valor que já viu.
    modelo = arvores.treinar(dados(1000, [1, 2], 1), COLUNAS)
    teste = dados(5000, [1, 2], 2)
    erro = (arvores.prever(modelo, teste) - teste.target).abs().mean()
    assert erro < 0.05 * teste.target.mean()


def test_aceita_produtor_que_nao_estava_no_treino():
    modelo = arvores.treinar(dados(1000, [1, 2], 1), COLUNAS)
    previsto = arvores.prever(modelo, dados(1000, [99], 2))
    assert previsto.notna().all() and (previsto >= 0).all()
