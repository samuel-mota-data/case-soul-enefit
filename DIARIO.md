# Diário de bordo

Cada item mostra o que foi visto, a decisão e o que ainda vai ser testado.

## 15/12/2026 · Primeira leitura das bases

De set/2021 a mai/2023, hora a hora: 2.018.352 linhas de consumo e produção, 16 condados, 69 unidades de previsão.

### 1. Horas vazias no consumo
- **Visto:** 528 linhas sem valor, só em 4 horas: as 3h dos dias de mudança do horário de verão.
- **Decisão:** tirar. Na primavera essa hora não existe; no outono ela se repete.

### 2. Preço de 4.000 €/MWh
- **Visto:** pico em 17/08/2022. A média da base é 157.
- **Conferido fora:** é real. Faltou energia nos países bálticos e o preço bateu no teto da bolsa.
- **Decisão:** manter.

### 3. Radiação solar negativa na previsão do tempo
- **Visto:** 41.682 linhas (1,2%) com valor entre −0,33 e 0. Ao meio-dia a média é 328. No tempo medido não há negativo.
- **Primeira ideia:** trocar por zero.
- **Decisão:** deixar como veio na versão 1, porque o valor é pequeno demais para pesar. A versão 2 troca por zero e compara o erro.
- **Descartado:** usar o valor medido no lugar. Às 11h ele ainda não existe, então seria vazamento.

### 4. Pontos do tempo sem condado
- **Visto:** 63 dos 112 pontos não têm condado.
- **Dúvida levantada:** e se houver painel solar no mar, como em outros países? Tirar o ponto esconderia isso?
- **Teste:** `scripts/investigacoes/pontos_sem_condado.py`. Nos 15 condados, o sol dos pontos próprios explica a
  produção melhor que o do mar em 13 e empata em 2. Não há sinal de painel no mar (o que não prova que não exista).
- **Conferido no mapa:** 42 caem no mar, 12 na Rússia e 8 na Letônia. Um parecia estar em terra; aberto no
  Google Maps, fica no lago Peipus.
- **Decisão:** usar os 49 pontos com condado.

### 5. Relógio da base de preços
- **Visto:** a documentação diz que tudo está no horário da Estônia, mas o pico de 4.000 aparece às 17h.
- **Conferido fora:** a Autoridade de Concorrência da Estônia registra o pico das 18h às 19h. A média do dia é a mesma
  (682,05 €/MWh).
- **Segunda pista:** na mudança de horário o preço pula a 2h, e o consumo pula a 3h. Corrigido, os dois pulam a 3h.
- **Conclusão:** os preços estão no relógio da bolsa (Europa Central), 1 hora atrás.
- **Decisão:** somar 1 hora só na base de preços, na leitura. O arquivo original não muda.

### 6. Condado 12 ("UNKNOWN")
- **Visto:** tem consumo e produção, mas a base não diz onde fica e nenhum ponto do tempo é dele. São só empresas no
  contrato Spot, com 0,4% da capacidade instalada e 1,8% do consumo.
- **Pergunta:** muda alguma coisa conforme o jeito de calcular a média do país?
- **Teste:** `scripts/investigacoes/condado_12.py`. Três médias (cada ponto pesa igual, cada condado pesa igual, peso
  pela capacidade instalada) empatam: ligação com a produção de 0,340, 0,338 e 0,343.
- **Achado:** o sol explica pouco a produção dele em qualquer conta. Nos outros condados, com o próprio sol, a ligação vai de 0,64 a 0,85.
- **Hipótese:** algum outro condado se parece com ele, e daria para usar o tempo de lá?
- **Teste:** `scripts/investigacoes/parecidos_com_o_12.py`, só com empresas no contrato Spot. Tartu e Harjumaa são os mais
  próximos, mas nenhum é parecido de verdade: o condado 12 tem o maior consumo por ponto (53, contra 33 em Tartu) e a
  menor produção por kW instalado (0,017, contra 0,039).
- **Cuidado:** parecido no comportamento não quer dizer perto no mapa. O sol de Harjumaa combina um pouco mais com a
  produção dele (0,357, contra 0,340 da média do país), diferença pequena demais para dizer que ele fica lá.
- **Decisão:** média simples dos 49 pontos, por ser a mais fácil de explicar. O sol de Harjumaa fica como teste.

## Hipóteses para testar

| Hipótese | Teste |
|---|---|
| A média dos pontos esconde diferenças dentro do condado | Só a média × média, menor e maior |
| Zerar a radiação negativa melhora a previsão | Versão 1 × versão 2 |
| Pontos do mar próximos ajudam os condados do litoral | Com e sem esses pontos |
| O sol de Harjumaa serve melhor ao condado 12 | Média do país × Harjumaa |

## Fontes externas

- [Autoridade de Concorrência da Estônia: preço de 17/08/2022](https://aastaraamat.konkurentsiamet.ee/en/annual-report-2022-electricity/competition-authority-examined-reasons-high-power-exchange-prices)
- [ERR News: média do dia e horário do pico](https://news.err.ee/1608749038/regulator-no-wrongdoing-in-august-s-4-000-per-mwh-electricity-price)
- [Natural Earth: contorno dos países](https://www.naturalearthdata.com/)
