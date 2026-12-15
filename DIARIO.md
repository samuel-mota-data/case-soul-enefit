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

## 15/12/2026 · Linha de base

**O que se conhece às 11h:** nos arquivos de teste do Kaggle, para prever o dia 31 o consumo mais novo é o do dia 29.
Por isso só dá para copiar de 2 dias antes para trás. Copiar de 1 dia antes seria vazamento.

**Como medimos:** erro médio absoluto, de jun/2022 a mai/2023. O que precisou ser escolhido ou ajustado usou só o
período anterior (set/2021 a mai/2022).

| Tentativa | Ideia | Erro |
|---|---|---|
| 1 | Copiar 2 dias antes | 88,8 |
| 2 | Copiar 7 dias antes | 69,1 |
| 3 | Escolher nos dados a melhor distância para cada dia da semana | 63,7 |
| 4 | A mesma escolha, separada também por tipo de cliente e sentido | 64,9 |
| 5 | Separar dia útil de fim de semana e copiar o último dia conhecido do mesmo tipo | **62,7** |
| 6 | Regressão linear com as cópias de 2 a 7 dias | 59,0 |

- **Descoberta:** no consumo, o que pesa é o tipo do dia, não a distância. Copiar um dia do mesmo tipo erra de 51 a 79;
  de tipo diferente, de 138 a 166 (período de escolha).
- **Mais detalhe piorou:** a tentativa 4 tem mais escolhas que a 3 e erra mais no ano seguinte. É sinal de overfitting.
- **Produção solar:** nenhuma distância se destaca. O calendário não explica o sol.
- **Decisão:** a linha de base é a tentativa 5. Segunda e terça copiam a sexta; quarta a sexta, 2 dias antes; sábado e domingo,
  o domingo anterior. Cabe em uma frase e não tem nada ajustado aos dados.
- **Onde ela erra:** 15% do valor médio no consumo e 50% na produção. A produção é onde a previsão do tempo deve ajudar.
- **Ressalva:** comparamos as seis tentativas no mesmo ano em que o modelo será medido.

Testes: `scripts/medir_linha_de_base.py` e `scripts/investigacoes/regra_por_dia_da_semana.py`.

### Feriados
- **Hipótese:** feriado se comporta como fim de semana.
- **Teste:** `scripts/investigacoes/feriados.py`, no consumo das empresas, com os 9 feriados que caíram em dia útil. Média
  de 20.029 por hora no feriado, 28.682 num dia útil próximo e 20.291 no domingo. A queda é de 31%.
- **Efeito:** nesses dias a linha de base erra 263, contra 108 num dia útil comum.
- **Decisão:** não tirar os feriados, e sim marcar. A coluna `dia_de_descanso` vale 1 no fim de semana e no feriado.
  Tirar deixaria esses dias sem previsão, e o dado deles está certo. A linha de base não muda.

## 15/12/2026 · Produção solar: correlação, causa e primeiro modelo

A produção vem primeiro porque é onde a linha de base mais erra. Escolhas feitas de set/2021 a mai/2022.

### O que anda junto e o que é candidato a causa
Para causa usamos o tempo **medido**; para prever, só o **previsto**. A produção é dividida pela potência instalada.
Comparamos horas com o mesmo sol, na mesma hora e mês. Se a correlação some, era aparência.

| Fator (tempo medido) | Tudo junto | Mesmo sol, hora e mês | Leitura |
|---|---|---|---|
| Sol | 0,81 | (é a base) | Causa física |
| Temperatura | 0,34 | 0,01 | Aparência: o sol aquece o ar e gera energia |
| Dia de descanso | 0,08 | 0,09 | Resiste: empresas mandam 31% a mais, residências 0% |

- Sol sozinho tem 0,41 com a produção total. Sol x potência instalada, 0,87.
- **Limite:** são dados observados, não um experimento. Dizemos "candidato a causa", não "causa provada".

### Aprender com o sol medido ou com o previsto?
Quase empate no ano de teste: 43,6 com o medido e 43,2 com o previsto. Ficamos com o previsto, o mesmo tipo de dado que o
modelo recebe na hora de prever. Com o sol exato de amanhã, o que é impossível, o erro seria 42,7: a previsão do tempo
custa pouco, e a melhora tem que vir de outros ingredientes.

### Neve
- **Pista:** o mesmo sol rende 0,52 em setembro e 0,12 em dezembro (produção ÷ sol previsto x potência).
- **A neve só acompanha um sol mais fraco?** Em parte. A correlação da neve caindo com o sol medido é de −0,27 na mesma
  hora e mês, e −0,14 com a mesma nuvem.
- **E com o mesmo sol medido?** Cada grupo comparado com ele mesmo, no mesmo mês: com neve nos 3 dias antes, a produção
  cai 37% nas empresas e 31% nas residências. Com a mesma temperatura, a queda continua (48% e 39%).
- **Leitura:** candidata a causa, com a neve cobrindo o painel. A base não informa se o painel estava coberto.
- **Quantas horas somar?** Testamos 12 janelas, de 6 horas a 30 dias. No primeiro inverno as melhores são 96 e 120 horas;
  no segundo, 72 horas, com 96 logo atrás. Janela longa piora. **Decisão:** 96 horas, até as 10h da véspera.

### Resultado do primeiro modelo
Regressão linear com sol previsto x potência, dia de descanso e neve. Uma para empresas e outra para residências.

| Ano de teste (jun/2022 a mai/2023) | Linha de base | Modelo |
|---|---|---|
| Geral | 55,6 | **43,2** |
| Empresas | 52,1 | 43,8 |
| Residências | 59,8 | 42,5 |
| Dez, jan e fev | 2,6 · 5,0 · 20,2 | 5,8 · 7,5 · 23,2 |

- **Onde ainda perde:** de dezembro a fevereiro. A neve diminuiu o erro, mas não o bastante para passar a linha de base.
- **Ressalva:** já olhamos o ano de teste várias vezes. As escolhas vieram do período anterior, mas o número final pode
  estar um pouco otimista.

### Memória: quanto o sol rendeu nos últimos dias
- **Ideia:** a linha de base ganha no inverno porque copia um dia recente, quando o painel já rendia pouco. O modelo não sabia.
- **Ingrediente:** rendimento do grupo, produção ÷ (sol previsto x potência), até dois dias antes do dia previsto.
- **Quantos dias?** Na escolha, o erro cai de 29,4 (sem memória) para 26,6 com 7 dias e **25,8 com 14**, e volta a 26,6
  com 30. No ano de teste, 14 dias também foi o melhor. **Decisão:** 14 dias.
- **14 dias não é velho demais?** Lembrança velha vale menos: os mesmos 7 dias de memória erram 39,3 quando recentes e
  42,4 quando quatro semanas mais velhos. Mas dar mais peso aos dias recentes empatou (26,0 contra 25,8 na escolha), então
  ficou a média simples.
- **Ela espia o futuro?** Não. `tests/test_sem_vazamento.py` estraga de propósito os dados da véspera em diante e confere
  que nada muda. Estragando o que podia ser visto, muda, o que mostra que o teste funciona.
- **Neve e memória juntas:** a neve avisa no dia seguinte; a memória leva cerca de duas semanas. Com a memória, a neve
  empata no ano (38,8 sem, 39,0 com) e melhora de dezembro a fevereiro (9,3 para 8,9). Ficaram as duas.

| Ano de teste | Linha de base | Modelo com neve | Com neve e memória |
|---|---|---|---|
| Geral | 55,6 | 43,2 | **39,0** |
| Empresas | 52,1 | 43,8 | 37,4 |
| Residências | 59,8 | 42,5 | 40,8 |
| Dez, jan e fev | 2,6 · 5,0 · 20,3 | 5,8 · 7,5 · 23,2 | 3,2 · 5,4 · 19,3 |

O modelo ainda perde por pouco em dezembro e janeiro. Ganha nos outros dez meses.

Testes: `scripts/medir_modelo_producao.py` e, em `scripts/investigacoes/`, `correlacao_producao.py`,
`regressao_medido_ou_previsto.py`, `neve.py`, `neve_na_regressao.py` e `memoria_na_regressao.py`.

## Hipóteses para testar

| Hipótese | Teste |
|---|---|
| A média dos pontos esconde diferenças dentro do condado | Só a média × média, menor e maior |
| Zerar a radiação negativa melhora a previsão | Versão 1 × versão 2 |
| Pontos do mar próximos ajudam os condados do litoral | Com e sem esses pontos |
| O sol de Harjumaa serve melhor ao condado 12 | Média do país × Harjumaa |
| No consumo, vale separar dia útil e descanso em dois modelos | Um modelo com a coluna × dois modelos |

## Fontes externas

- [Autoridade de Concorrência da Estônia: preço de 17/08/2022](https://aastaraamat.konkurentsiamet.ee/en/annual-report-2022-electricity/competition-authority-examined-reasons-high-power-exchange-prices)
- [ERR News: média do dia e horário do pico](https://news.err.ee/1608749038/regulator-no-wrongdoing-in-august-s-4-000-per-mwh-electricity-price)
- [Natural Earth: contorno dos países](https://www.naturalearthdata.com/)
- Feriados: [ERR News (2022)](https://news.err.ee/1608404147/over-half-of-estonia-s-national-holidays-fall-on-weekends-in-2022) e [Office Holidays (2023)](https://www.officeholidays.com/countries/estonia/2023)
