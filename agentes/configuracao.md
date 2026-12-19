# Configuração do agente

| Item | Como foi |
|---|---|
| Ferramenta | Claude Code, da Anthropic, com o modelo Claude Opus 5.5 |
| Onde roda | No meu computador, dentro da pasta deste projeto |
| O que acessa | Os arquivos do projeto e o Python local (pandas, LightGBM, PyTorch) |
| Dados | A base fica em `dados/`, fora do Git: as regras de uso dos dados não permitem redistribuir |
| Quem decide | Eu. Cada proposta da IA aparece no [registro](README.md) com o que eu fiz com ela |

## Como o resultado da IA é conferido

- **Sem vazamento:** `tests/test_sem_vazamento.py` estraga tudo o que ainda não existia às 11h da véspera e confere que a
  previsão não muda.
- **Escolha separada da conferência:** toda escolha é feita em seis rodadas (dez/2021 a mai/2022). O ano de teste
  (jun/2022 a mai/2023) só confere.
- **Sempre contra a linha de base:** todo modelo é comparado com a linha de base, no mesmo período.
- **Números reproduzíveis:** `scripts/medir_tudo.py` refaz os números do README, e os testes do [diário](../DIARIO.md)
  citam o script que os reproduz.
- **Testes do código:** `pytest`, na pasta `tests/`.
