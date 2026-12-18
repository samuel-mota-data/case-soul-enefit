"""Rede neural treinada com backpropagation, para comparar com as árvores.

Come a mesma comida que o LightGBM (as `COLUNAS` de cada lado) e prevê a mesma coisa: o valor dividido pela escala do
grupo, com a escala como peso. Assim a diferença no erro vem do modelo, não dos dados.

Dois formatos:
- "simples": olha uma hora por vez, como as árvores;
- "gru": lê as 24 horas do dia de uma vez, nos dois sentidos, e responde as 24. É o formato do 1º lugar do Kaggle.
"""
import numpy as np
import pandas as pd
import torch
from torch import nn

# Não são quantidade, são nomes: cada um vira uma lista de números que a rede aprende. O valor é o tamanho da lista.
NOMES = {"prediction_unit_id": 8, "hora": 8, "county": 6, "product_type": 3, "dia_semana": 4}
DESCONHECIDO = 0  # nome que não estava no treino
# 64 neurônios: testados 32, 64 e 128 (scripts/investigacoes/tamanho_da_rede.py). Junto do LightGBM, 64 e 128 empatam,
# e o 128 leva três vezes mais tempo; o 32 erra mais.
PADRAO = {"formato": "gru", "neuronios": 64, "voltas": 10, "passo": 2e-3, "dias_por_vez": 128, "dropout": 0.1}


class Rede(nn.Module):
    def __init__(self, numeros: int, tamanhos: list[int], formato: str, neuronios: int, dropout: float):
        super().__init__()
        self.nomes = nn.ModuleList(nn.Embedding(n, NOMES[c]) for c, n in tamanhos)
        entrada = numeros + sum(NOMES[c] for c, _ in tamanhos)
        self.formato = formato
        if formato == "gru":
            self.corpo = nn.GRU(entrada, neuronios, num_layers=2, bidirectional=True, batch_first=True, dropout=dropout)
            self.saida = nn.Linear(2 * neuronios, 1)
        else:
            self.corpo = nn.Sequential(
                nn.Linear(entrada, neuronios), nn.ReLU(), nn.Dropout(dropout), nn.Linear(neuronios, neuronios), nn.ReLU())
            self.saida = nn.Linear(neuronios, 1)

    def forward(self, numeros, nomes):
        x = torch.cat([numeros, *[e(nomes[..., i]) for i, e in enumerate(self.nomes)]], dim=-1)
        x = self.corpo(x)
        return self.saida(x[0] if self.formato == "gru" else x).squeeze(-1)


class Modelo:
    """Guarda a rede e o que ela precisa para ler dados novos: a média e o desvio de cada coluna no treino."""

    def __init__(self, treino: pd.DataFrame, colunas: list[str], escala: str, semente: int = 0, **opcoes):
        o = PADRAO | opcoes
        self.escala = escala
        self.nomes = [c for c in NOMES if c in colunas]
        self.numeros = [c for c in colunas if c not in NOMES]
        self.media, self.desvio = treino[self.numeros].mean(), treino[self.numeros].std().replace(0, 1)
        self.codigos = {c: {v: i + 1 for i, v in enumerate(sorted(treino[c].unique()))} for c in self.nomes}
        torch.manual_seed(semente)
        sorteio = np.random.default_rng(semente)
        tamanhos = [(c, len(self.codigos[c]) + 1) for c in self.nomes]
        self.rede = Rede(len(self.numeros), tamanhos, o["formato"], o["neuronios"], o["dropout"])

        x, n, existe, _ = self._em_dias(treino)
        y = self._encaixar(treino, (treino.target / treino[escala]).to_numpy())
        peso = self._encaixar(treino, treino[escala].to_numpy()) * existe
        peso = peso / peso[existe > 0].mean()
        lotes = -(-len(x) // o["dias_por_vez"])
        otimizador = torch.optim.AdamW(self.rede.parameters(), lr=o["passo"], weight_decay=1e-4)
        ritmo = torch.optim.lr_scheduler.OneCycleLR(otimizador, max_lr=o["passo"], total_steps=lotes * o["voltas"])
        self.historico = []
        for _ in range(o["voltas"]):
            self.rede.train()
            soma = 0.0
            for lote in np.array_split(sorteio.permutation(len(x)), lotes):
                nomes = n[lote].clone()
                if "prediction_unit_id" in self.nomes:  # às vezes esconde quem é, para saber o que fazer com unidade nova
                    nomes[torch.from_numpy(sorteio.random(len(lote)) < 0.02), :, self.nomes.index("prediction_unit_id")] = DESCONHECIDO
                erro = ((self.rede(x[lote], nomes) - y[lote]).abs() * peso[lote]).sum() / existe[lote].sum()
                otimizador.zero_grad()
                erro.backward()  # backpropagation: quanto cada peso contribuiu para o erro
                nn.utils.clip_grad_norm_(self.rede.parameters(), 1.0)
                otimizador.step()  # anda um passo contra o erro
                ritmo.step()
                soma += erro.item()
            self.historico.append(soma / lotes)
        self.rede.eval()

    def _encaixar(self, d: pd.DataFrame, valores: np.ndarray) -> torch.Tensor:
        linha, hora, dias = self._lugar(d)
        t = np.zeros((dias, 24), dtype=np.float32)
        t[linha, hora] = valores
        return torch.from_numpy(t)

    @staticmethod
    def _lugar(d: pd.DataFrame):
        linha = d.groupby(["prediction_unit_id", d.datetime.dt.normalize()]).ngroup().to_numpy()
        return linha, d.hora.to_numpy(), linha.max() + 1

    def _em_dias(self, d: pd.DataFrame):
        """Uma linha por unidade e dia, com as 24 horas lado a lado. Hora que não existe fica marcada em `existe`."""
        linha, hora, dias = self._lugar(d)
        x = np.zeros((dias, 24, len(self.numeros)), dtype=np.float32)
        x[linha, hora] = ((d[self.numeros] - self.media) / self.desvio).fillna(0).clip(-8, 8).to_numpy(np.float32)
        n = np.zeros((dias, 24, len(self.nomes)), dtype=np.int64)
        for i, c in enumerate(self.nomes):
            n[linha, hora, i] = d[c].map(self.codigos[c]).fillna(DESCONHECIDO).astype(int)
        return torch.from_numpy(x), torch.from_numpy(n), self._encaixar(d, np.ones(len(d))), (linha, hora)

    @torch.no_grad()
    def prever(self, d: pd.DataFrame) -> pd.Series:
        x, n, _, (linha, hora) = self._em_dias(d)
        p = torch.cat([self.rede(a, b) for a, b in zip(x.split(512), n.split(512))]).numpy()
        return (pd.Series(p[linha, hora], index=d.index) * d[self.escala]).clip(lower=0)


def media_de_redes(treino: pd.DataFrame, colunas: list[str], escala: str, redes: int = 3, **opcoes):
    """Cada rede começa de pesos sorteados e termina um pouco diferente. A média delas erra menos que cada uma."""
    modelos = [Modelo(treino, colunas, escala, semente=s, **opcoes) for s in range(redes)]
    return lambda d: sum(m.prever(d) for m in modelos) / redes
