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
- **Decisão (valeu até 16/12, quando a linha de base mudou):** a linha de base é a tentativa 5. Segunda e terça copiam a sexta; quarta a sexta, 2 dias antes; sábado e domingo,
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
custa pouco, e a melhora tem que vir de outros ingredientes. *(Em 16/12, com o relógio do tempo medido
corrigido, o 42,7 virou 41,9. Ver o item 8.)*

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

## 15/12/2026 · Produção solar: períodos do ano, LightGBM e tipos de produtor

### As estações do calendário servem?
- **Ideia:** deixar os dados formarem os períodos. As estações não dividem o ano em quatro partes iguais, e um ano pode
  ter mais frio que outro.
- **Horas de luz:** vão de 6h a 18h40 em Tallinn. Sozinhas, enganam: com 8 a 9h de luz, o sol rende 0,49 no outono e 0,14
  no fim do inverno. É preciso juntar frio e neve.
- **k-médias com luz, frio e neve:** com dois grupos, o período escuro e frio vai de novembro ao começo de abril, 118 dias
  em 2021/22 e 121 em 2022/23.
- **No modelo:** luz e frio direto na regressão empataram. Um modelo por grupo ganhou do modelo único no ano de teste, mas
  o ganho que a escolha sustenta é pequeno: 39,0 para 38,4, com dois grupos. Com cinco grupos (luz e frio) o teste deu
  37,2, e não usamos: na escolha essa opção foi das piores, porque o primeiro ano não está completo.
- **Decisão:** os grupos explicam o ano; quem faz os cortes no modelo é o LightGBM.

### LightGBM: de onde vem o ganho (ablação)
Muitas árvores em fila, cada uma corrigindo o erro da anterior. Ele prevê a produção por kW, e multiplicamos pela potência.

| Passo | Escolha | Ano de teste |
|---|---|---|
| Linha de base | 40,1 | 55,6 |
| Regressão | 25,8 | 39,0 |
| LightGBM, mesmos ingredientes | 23,3 | 33,0 |
| + horas de luz e temperatura | 22,8 | 31,8 |
| + hora do dia | 22,8 | 31,6 |
| + sol direto e nuvens | 21,9 | 31,4 |
| + qual é o produtor | 21,5 | **30,9** |

Antes de identificar o produtor, testamos também o tamanho das árvores: 15 folhas erram mais (24,1 na escolha) e 63 erram
menos (21,2 na escolha, 30,9 no teste) que as 31 atuais. O ajuste fino fica para o fim, junto com o modelo do consumo.

### Bastava jogar os dados crus no modelo?
Não. Mesmo LightGBM, mesmo ano de teste:

| Entrada | Escolha | Ano de teste |
|---|---|---|
| Todas as colunas, prevendo a produção total | 32,4 | 55,3 |
| Todas as colunas, por kW | 23,6 | 34,3 |
| + memória de 14 dias | 22,4 | 31,6 |
| Só os 12 ingredientes escolhidos | 21,9 | 31,4 |

Prevendo a produção total, ele quase não ganha da linha de base. A potência instalada mais que dobrou no período, e uma árvore não
passa do maior valor que já viu. Dividir pela potência resolve, e isso saiu do estudo de correlação.

### Existem tipos de produtor além de empresa e residência?
A base não traz cliente por cliente. São 68 grupos no período de escolha (condado x empresa ou residência x contrato).

- **Neve por tamanho:** muda pouco. Residências caem 27% a 28%; empresas, de 30% a 36%.
- **k-médias pelo comportamento** (rendimento, efeito da neve e do descanso), sem dizer quem é empresa:

| Tipo | Quem caiu nele | A mais no descanso |
|---|---|---|
| Para no descanso | 7 empresas | 96% |
| Diminui no descanso | 19 empresas e 1 residência | 37% |
| Igual todo dia | 30 residências e 11 empresas | 0% |

- **No modelo:** os tipos empataram (31,4 com e sem), porque a memória de 14 dias já mostra o comportamento de cada um.
  Identificar o produtor ajudou um pouco, e ficou.
- **Para o negócio:** 11 das 37 empresas se comportam como residência. O rótulo da base não basta para separar clientes.

### Resultado final da produção
| Ano de teste | Linha de base | Regressão | LightGBM | LightGBM, treinado de novo a cada mês |
|---|---|---|---|---|
| Geral | 55,6 | 39,0 | **30,9** | 30,4 |
| Empresas | 52,1 | 37,4 | 31,4 | 30,6 |
| Residências | 59,8 | 40,8 | 30,3 | 30,2 |
| Dez, jan e fev | 2,6 · 5,0 · 20,3 | 3,2 · 5,4 · 19,3 | 1,8 · 3,5 · 12,8 | 1,7 · 3,6 · 13,7 |

- **44% menos erro que a linha de base**, e ganha dela nos doze meses.
- **Usar muito não é ajudar muito:** na importância do LightGBM, o produtor aparece com 36% e a memória com 2%. Na ablação
  é o contrário: o produtor baixou o erro de 31,4 para 30,9, e a memória, de 34,3 para 31,6 nos dados crus.
- **Ainda erra para menos:** prevê, em média, 7 a menos que o real. O treino até maio/2022 quase não tem verão.
- **Ressalva:** o ano de teste foi consultado muitas vezes. As escolhas saíram do período anterior, mas o número final pode
  estar um pouco otimista.

Testes: `scripts/medir_modelo_producao.py` e, em `scripts/investigacoes/`, `periodos_do_ano.py`, `lightgbm_producao.py`,
`dados_crus_ou_ingredientes.py`, `grupos_de_produtores.py` e `grupos_no_modelo.py`.

## 15/12/2026 · Consumo

### O que anda junto e o que é candidato a causa
Consumo aqui é o que o cliente puxa da rede, já descontado o que o painel dele gerou. Teste:
`scripts/investigacoes/correlacao_consumo.py`, com o tempo medido. "Situação igual" compara o mesmo produtor, mês e hora.

| Fator | Quem | Tudo junto | Situação igual |
|---|---|---|---|
| Temperatura | residência | −0,30 | **−0,57** |
| Temperatura | empresa | −0,09 | −0,18 |
| Sol | residência | −0,66 | −0,41 |
| Sol | empresa | −0,19 | −0,39 |
| Dia de descanso | empresa | −0,40 | −0,49 |
| Preço da luz | empresa | 0,31 | 0,08 |

- **Frio:** à noite, em dia útil, a residência puxa 3 vezes mais abaixo de -10 °C (165) do que entre 12 e 16 °C (54). A
  empresa vai de 129 a 83.
- **Preço:** quase só aparência. A luz fica cara na hora em que todos consomem. Conferência: quem tem contrato Spot paga o
  preço da hora e quem tem Fixo não, mas nas empresas os dois reagem igual (+2,9% e +3,7% para cada 100 €/MWh a mais).
- **Decisão:** começar com frio, sol e descanso, sem o preço.
- **Corrigido em 16/12:** isso vale para as empresas. Nas casas com contrato Spot o preço mexe, sim. Ver "Quem sente o preço".

### Memória e modelo
- **Quantos dias lembrar?** A média dos 3 últimos dias do mesmo tipo é a melhor (62,4 na escolha). Com 1 dia erra 66,7 e com
  15 erra 74,1. É bem menos que os 14 dias da produção.

| Passo | Escolha | Ano de teste |
|---|---|---|
| Linha de base | 68,6 | 69,6 |
| Média dos 3 últimos dias do mesmo tipo | 62,5 | 63,0 |
| LightGBM com frio, sol e descanso, sem memória da hora | 78,1 | 82,2 |
| + memória da mesma hora | 61,4 | 58,3 |
| **+ o que muda amanhã em relação aos dias lembrados** | **54,1** | **53,2** |
| + memórias de 1 e 7 dias | 54,7 | 52,6 |
| + qual é o produtor | 54,3 | 52,6 |

- **A virada:** o modelo sabia que amanhã faria -5 °C, mas não que nos dias lembrados fazia +3 °C. As colunas `mudou_frio` e
  `mudou_sol` contam essa diferença. Nas residências o erro caiu de 22,5 para 17,4.
- **Preço, conferido:** com ele o erro vai de 57,1 para 56,9. Ficou de fora.
- **Dois modelos, um para dia útil e outro para descanso:** melhoram na escolha (65,8 para 64,7) e pioram no teste (57,1 para
  57,9). Ficou um modelo só, com a coluna `dia_de_descanso`.
- **Decisão:** a versão com 9 ingredientes. As maiores empataram, e esta foi a melhor na escolha.

Teste: `scripts/investigacoes/lightgbm_consumo.py`.

### Produção e consumo juntos
| Ano de teste | Linha de base | Modelo | Modelo, treinado de novo a cada mês |
|---|---|---|---|
| **Tudo** | 62,7 | **42,1** | 41,5 |
| Consumo, empresas | 105,3 | 83,6 | 82,3 |
| Consumo, residências | 27,7 | 17,4 | 17,3 |
| Produção, empresas | 52,1 | 31,4 | 30,6 |
| Produção, residências | 59,8 | 30,3 | 30,2 |

- **33% menos erro que a linha de base**, e ganha dela nos doze meses, na produção e no consumo.
- **Onde mais erra:** no consumo das empresas. É o próximo lugar para melhorar.

### Comparação com o Kaggle
A nota final usa fevereiro a abril de 2024, que não está na base. A comparação possível é com o 39º lugar, que publicou o
erro dele em três períodos que estão. Medimos o nosso nos mesmos meses, com todas as linhas, treinando só com o passado.

| Período | Linha de base | 39º lugar | Nosso | Diferença |
|---|---|---|---|---|
| Set a nov/2022 | 50,5 | 29,7 | 32,7 | +10% |
| Out/2022 a jan/2023 | 41,1 | 26,3 | 29,8 | +13% |
| Mar a mai/2023 | 90,4 | 51,0 | 57,8 | +13% |

- **Leitura:** com a mesma diferença na nota final, ficaríamos perto do 350º lugar entre 2.293 equipes, numa faixa do 270º ao
  800º. É uma estimativa, não uma nota: os meses são outros.
- **O que ele tem e nós não:** a média de vários modelos. Nós usamos um para a produção e um para o consumo, fáceis de
  explicar.

Testes: `scripts/medir_tudo.py` e `scripts/investigacoes/comparar_com_kaggle.py`.

## 15/12/2026 · Comprar ou vender: consumo e produção somados

- **Por que olhar:** o consumo é o ponto de partida do case. Somamos os dois lados para ver o que a distribuidora enfrenta de
  verdade: o saldo, que é consumo menos produção.
- **Descoberta:** em maio, ao meio-dia, o grupo devolvia 8 MWh em 2022 e devolve 46 em 2023. Em maio de 2023 isso aconteceu
  em 30 dos 31 dias, e em 13 deles o dia inteiro fechou devolvendo.
- **Quem mudou:** das 11h às 15h de maio, as residências foram de 14 para 31 MWh devolvidos por hora. As empresas ainda
  puxavam 6 e passaram a devolver 12,5.
- **O que explica:** a potência instalada foi de 71 para 148 MW entre set/2021 e mai/2023, e os pontos, de 3.159 para 7.457.
  Maio de 2023 também teve 13% mais sol medido que o de 2022.
- **O que isso diz para o objetivo:** a distribuidora precisa saber, em cada hora de amanhã, se vai faltar energia e ela compra,
  ou se vai sobrar e ela vende.

| Às 11h da véspera, jun/2022 a mai/2023 | Linha de base | Modelo |
|---|---|---|
| Erro do saldo, MWh por hora | 6,0 | **2,9** |
| Horas devolvendo que ele avisou | 76% | **89%** |
| Avisos que estavam certos | 75% | **92%** |
| Energia errada no ano, ao preço da hora | € 8,4 mi | **€ 4,1 mi** |

- **Por que o erro cai mais que os 33% de antes:** somando todos, parte dos erros de um cliente cancela os de outro.
- **Preço:** em abril e maio de 2023, a energia que sobrou valia em média € 36 por MWh, e a que faltou, € 77. Um ano antes
  eram € 107 e € 127.
- **Limites:** a base só tem clientes com painel solar e não traz o preço do desbalanço. Os euros medem o valor da energia
  prevista errado, não a multa nem a economia.

Teste: `scripts/investigacoes/comprar_ou_vender.py`.

## 15/12/2026 · Preço do gás

- **O que a base tem:** o preço mínimo e o máximo do dia, um só para o país, em 637 dias. Não traz quanto gás cada cliente usa.
- **Algo estranho?** Nada vazio, repetido ou faltando. O preço médio vai de 31 a 272 €/MWh. O pico é de ago/2022.
- **Com o preço da luz:** andam juntos (0,80 na média da semana). De uma semana para a outra, a ligação cai para 0,41.
- **Com o consumo:** quase nada. Quando o gás muda de uma semana para a outra, a ligação é de 0,20 nas residências e 0,11 nas
  empresas. A do frio é de −0,84 e −0,41.
- **No modelo do consumo:** piora, do jeito que for colocado.

| Erro do consumo | Escolha | Teste | Teste, treinado de novo a cada mês |
|---|---|---|---|
| Sem o gás | **54,1** | **53,2** | **52,5** |
| Preço do gás | 55,7 | 56,8 | 53,8 |
| Quanto o gás mudou desde os dias lembrados | 56,1 | 54,1 | 52,8 |

- **Por que piora:** o treino viu preços de 46 a 129 €/MWh. Em julho e agosto de 2022 o mês inteiro ficou acima disso, e esses dois
  meses somam cerca de metade da piora (44,6 para 56,0 e 48,3 para 59,9). Não explica tudo: no período de escolha ele também piora.
- **Decisão:** fora do modelo.

Teste: `scripts/investigacoes/gas.py`.

## 15/12/2026 · Pronto para funcionar ao vivo?

- **Número fixo encontrado:** a lista de feriados parava em maio de 2023. Em produção, nenhum feriado novo seria marcado. Agora
  eles são calculados para qualquer ano, e um teste confere com a lista que tínhamos.
- **Grau de confiança:** cada hora ganha uma faixa, tirada dos erros do próprio modelo na mesma hora, nos últimos 30 dias
  conhecidos. A promessa é que o valor real caia nela em 80% das horas. Na simulação, caiu em **78%**. No pior mês completo,
  dezembro, em 66%.
- **Erro ao vivo:** o valor real chega dois dias depois, e o erro é comparado com o da linha de base. Em 13 de 359 dias, o modelo perdeu
  dela na média de 7 dias. Serve de alarme.
- **Falta:** isso é uma simulação com dados guardados. Ainda não há um serviço rodando sozinho.

### Os cinco piores dias
| Dia | Erro | O que houve |
|---|---|---|
| 06/04/2023 | 13,6 | 19% menos sol que o previsto; o modelo previu 2,5 vezes a produção real |
| 15/03/2023 | 11,3 | 19% mais sol, com 7 cm de neve em 96 horas; previu 46% da produção real |
| 07/05/2023 | 10,5 | 11% mais sol; previu 70% |
| 10/04/2023 | 10,3 | 14% mais sol; previu 77% |
| 23/12/2022 | 8,9 | Véspera de Natal: empresas consumiram 27 MWh por hora, e o modelo previu 35 |

- **Primeira leitura, errada:** três desses dias ficam perto de feriado, e parecia ser isso. Abrindo por grupo, em quatro deles o
  erro começa na produção solar.
- **Segunda leitura, incompleta:** culpar só a previsão do tempo. O sol fugiu do previsto mais que o normal (na metade dos dias da
  primavera, a diferença fica entre −5% e +6%), mas o erro da produção foi bem maior. Explica parte. Em 15/03, a neve
  provavelmente fez o modelo esperar painel coberto.
- **Véspera de feriado em dia útil:** erra 7,1, contra 2,8 num dia útil comum. São só 5 dias: é pista, não prova.
- **Decisão:** esses dias ficam na base. Em produção eles também vão acontecer.

Testes: `scripts/simular_ao_vivo.py` e `scripts/investigacoes/piores_dias.py`.

## 15/12/2026 · Grupos pelo jeito de consumir

Pergunta: o consumo das empresas é 54% do erro que sobrou. Separar os clientes pelo comportamento ajuda?

- **Como:** k-médias com 48 números por grupo (cada hora, em dia útil e em descanso, em relação ao nível dele), sem dizer quem é
  empresa. Para prever um mês, só entram os meses anteriores. O ano de teste não foi aberto.

| Tipo | Quem caiu nele | No descanso |
|---|---|---|
| Para no descanso | 17 grupos de empresas | cai 41% |
| Diminui no descanso | 17 grupos de empresas | cai 20% |
| Igual todo dia | 31 grupos de residências e 3 de empresas | sobe 5% |

- **Não confundir:** na produção solar, 11 grupos de empresas pareciam residência. No consumo são 3.

| No modelo, período de escolha | Erro do consumo | Ganho: fica entre, em 95% das vezes |
|---|---|---|
| Atual | 54,14 | |
| Empresa com jeito de residência vira residência | 54,05 | −0,07 e 0,23 |
| + tipo | 53,85 | 0,04 e 0,55 |
| + o jeito em números | **53,60** | 0,09 e 0,97 |
| Um modelo por tipo | 55,67 | −3,16 e −0,12 |

- **Leitura:** o melhor ganho é de 1%, e foram sete tentativas, então parte pode ser sorte. A memória dos últimos dias já contava
  quase tudo. Modelos separados pioram: cada um fica com menos dados. Nada disso entrou no modelo ainda.
- **Descoberta:** um grupo só, o 10 (Ida-Virumaa), faz 5% do consumo das empresas e **20% do erro**. Ele consumia cerca de
  450 kWh por hora até o Natal de 2021 e passou de 2.300 em duas semanas. Depois alterna semanas altas e baixas. A base não diz o
  motivo. Se errasse na proporção dos outros, o erro das empresas cairia 16%.

- **Hipótese: só saber o grupo já prevê melhor que a linha de base?** Não. A curva média dos 3 tipos erra 84,0; a linha de base, 68,8. Mas os 3
  tipos são melhores que o rótulo da base, empresa ou residência (87,9). A linha de base ganha porque copia o passado do próprio cliente,
  e o grupo só conhece a média de muitos. Por isso o grupo é ingrediente, não previsão.

Testes: `scripts/investigacoes/grupos_no_consumo.py`, `scripts/investigacoes/onde_esta_o_erro.py` e
`scripts/investigacoes/grupo_sozinho.py`.

## 16/12/2026 · O preço do desbalanço entra na previsão?

- **Pergunta:** o enunciado diz que a distribuidora paga pelo desbalanço. Isso está no preço da energia? Muda alguma coisa?
- **Está na base?** Não. `electricity_prices.csv` traz o preço da bolsa, definido na véspera. O do desbalanço é outro, calculado
  depois, e a operadora da rede da Estônia (Elering) o publica em um portal próprio.
- **Entra na previsão?** Não. O modelo prevê energia, em kWh, e esse preço não muda o sol nem o consumo. O da hora prevista também
  ainda não existe às 11h da véspera: usar seria vazamento.
- **Onde faz diferença:** em dizer quanto o erro custa. E, se faltar energia custar mais caro que sobrar, valeria errar um
  pouco para o lado mais barato. Hoje o modelo trata os dois erros como iguais.
- **Decisão:** fica fora do modelo e vira limite declarado. Os € 8,4 mi e € 4,1 mi são o valor da energia prevista errado, não
  o custo nem a economia.

## 16/12/2026 · Leitura das duas bases que faltavam

Clientes e tempo medido já eram usados, mas não tinham leitura própria aqui. Cada palpite agora diz o que o derrubaria.

### 7. Clientes
- **O que tem:** 41.919 linhas, uma por dia e grupo: pontos de consumo e potência instalada. Nenhum valor vazio.
- **Crescimento:** de 3.159 para 7.457 pontos e de 71 para 148 MW. Por isso o modelo prevê por kW, e não o total.
- **Estranho 1:** em 22 vezes um grupo some e volta. O menor grupo tem sempre 5 pontos. Parece regra de privacidade, mas a
  base não diz isso.
- **Estranho 2:** em 80 horas a produção passa da potência instalada, o que não pode acontecer. São 5 grupos.
- **Palpite:** o cadastro que o modelo vê é o de 2 dias antes, então ele erra mais quando entram clientes novos.
- **Estaria errado se:** nos dias 1 e 2 do mês, quando mais cadastros mudam, os grupos que não mudaram piorassem igual.
- **Teste:** `scripts/investigacoes/clientes.py`, no ano de teste. Erro em % da energia:

| | Dias 1 e 2 | Dias 3 a 9 |
|---|---|---|
| Consumo, grupo que mudou mais de 5% | 16,8 | 12,7 |
| Consumo, grupo que não mudou | 12,0 | 10,8 |
| Produção, grupo que mudou mais de 5% | 26,9 | 27,1 |
| Produção, grupo que não mudou | 29,2 | 30,1 |

- **Resultado:** vale para o consumo, não para a produção. E pesa pouco: 96% do erro está em dias em que a potência mudou até 5%.
- **A exceção:** de 16 a 19/05/2023, as empresas do condado 13 no contrato 3 foram de 1,5 para 9,6 MW. Esse grupo sozinho fez 26%
  do erro da produção de 17 a 29/05, e 2,5% do ano. O modelo seguiu errando depois de ver o cadastro novo: os clientes que
  entraram mandam mais para a rede (7,5 kWh por kW ao dia, contra 4,0 antes), e a memória de 14 dias ainda era dos antigos.
  Não foi o sol: nas outras empresas do mesmo contrato, o valor mal mudou (3,3 antes e 3,5 depois).
- **Decisão:** manter. Mudar o modelo por um caso só, e do ano de teste, seria ajustar à resposta. Fica como hipótese.
- **Limite:** sem cadastro não há previsão. No ano de teste foram 1.632 linhas, 0,01% da energia.

### 8. Tempo medido
- **O que tem:** 112 pontos, hora a hora, sem vazio nem hora faltando. Duas linhas repetidas.
- **Onde entra:** só na neve das últimas 96 horas, no modelo da produção, e nos testes de causa. O tempo do dia previsto nunca entra.
- **Estranho 1:** sol forte de madrugada, no inverno.
  - **Palpite:** alguns pontos têm o tempo de outro lugar.
  - **Estaria errado se:** o sol de madrugada aparecesse espalhado por todos os pontos.
  - **Resultado:** são só 2 dos 112, os mesmos das linhas repetidas. Nenhum tem condado, então já estavam fora (item 4).
- **Estranho 2:** no inverno, o sol medido chega 1 hora depois da produção.
  - **Palpite:** o relógio desta base não segue o horário de verão.
  - **Estaria errado se:** o melhor encaixe fosse o mesmo no verão e no inverno, ou se a previsão do tempo tivesse o mesmo desvio.
  - **Resultado:** nos 10 meses de novembro a março, o encaixe pede 1 hora a menos. Nos outros 11, zero. Na previsão do
    tempo, zero nos 21.
- **O que muda corrigindo:**
  - A neve em 96 horas muda 0,06 cm, numa média de 3,67.
  - A queda da produção com neve vai de 37% para 38% nas empresas e de 31% para 32% nas residências.
  - Com o sol exato de amanhã, o erro da regressão seria 41,9, e não 42,7. A previsão do tempo custa 1,3 ponto, e não 0,5:
    mais do que tínhamos escrito, ainda pouco.
  - O modelo da produção, treinado de novo mês a mês, fica igual: erro de 30,44 como está e 30,45 corrigido.
- **Decisão:** não mexer no modelo. O desvio fica registrado, e quem for usar o tempo medido hora a hora precisa corrigir antes.
- **Teste:** `scripts/investigacoes/relogio_do_tempo_medido.py`, com `--neve` e `--modelo` (23 minutos) para os dois últimos.

## 16/12/2026 · Por que 69 grupos, e quem sente o preço

Perguntas que fiz ao rever a leitura das bases: por que são 69 grupos? Eles se comportam igual? Por que não tirar um preço tão
fora do comum? E, antes disso, o preço é o que se quer prever?

- **O que se prevê:** consumo e produção de cada grupo. Os preços da luz e do gás são pistas, não alvo.

### 9. Os 69 grupos
- **De onde vêm:** condado (16) x casa ou empresa x contrato (4) daria 128 misturas. Existem 69: 31 de casas e 38 de empresas.
- **Para que serve cada separação:** o condado leva ao sol, casa ou empresa leva ao calendário, e o contrato leva ao preço.
- **Tamanho:** 3 grupos, todos de empresas, fazem 46% do consumo.
- **Meu palpite:** há empresa que consome como casa, sem cair na folga, e casa que consome como empresa.
- **Teste:** consumo médio no descanso dividido pelo do dia útil, mês a mês; vale a mediana dos meses.

| Quem | Grupos | No descanso | Grupos que quase não mudam (menos de 5%) |
|---|---|---|---|
| Casas | 31 | de +1% a +18% | 4 |
| Empresas | 38 | de −56% a −1% | 2 (Ida-Virumaa e Valgamaa, contrato Fixo) |

- **Empresa que não para:** confirmado, em 2 grupos. Pode ser fábrica, mas a base não diz. O k-médias de 15/12 tinha dado 3; com a
  base inteira ele dá 0. O corte em tipos muda com o período, e a medida direta não.
- **Casa com jeito de empresa:** não aparece. Nenhum dos 31 grupos gasta menos no descanso, e só 10% dos meses ficam abaixo. Isso
  não prova que não exista: um grupo soma até 895 pontos de consumo, e uma casa diferente some na soma.
- **Só no período de escolha:** mesma leitura (casas de −5% a +12%, com 1 grupo abaixo de zero; empresas de −55% a −1%).
- **Decisão:** não confiar só no rótulo. O passado de cada grupo entra no modelo, como já estava.

### 10. Quem sente o preço: o pico de 4.000 €/MWh
- **Pergunta:** por que manter um valor 25 vezes maior que a média?
- **Palpite:** se o preço mexe com alguém, é com quem tem contrato Spot, que paga o preço da hora.
- **Estaria errado se:** no mesmo condado e na mesma hora, Spot e Fixo mudassem igual.
- **Resultado, às 18h de 17/08/2022:** as casas com preço Fixo puxaram 11% menos que o normal daquela hora; as com Spot, 44% menos.
  A razão entre as duas caiu 38%, a maior queda em 638 dias (a segunda foi 15%), e caiu nos 14 condados que têm os dois contratos.
- **Não foi só aquele dia.** Sem ele, quando a luz fica 100 € acima do normal da hora, a razão Spot / Fixo muda:

| | Escolha | Teste |
|---|---|---|
| Casas | −3,0% | −3,1% |
| Casas, só à noite (sem sol) | **−4,6%** | **−4,4%** |
| Empresas | −0,3% | −4,8% |
| Empresas, só à noite | −1,0% | −0,3% |

- **Leitura:** as casas com Spot reagem ao preço, nos dois períodos. Nas empresas o sinal não se repete.
- **O que isso corrige:** em 15/12 o diário dizia que o preço era "quase só aparência". A conferência citada só olhava as empresas.
  O próprio teste já mostrava as casas Spot em −1,9% e as de Fixo em +0,3%, e isso ficou de fora do texto.
- **E se tirasse o dia?** Sumiria o 2º dia mais caro do modelo (€ 76 mil de energia prevista errado, contra € 11 mil num dia médio).
  O erro pareceria menor, e o risco continuaria lá.
- **Dá para usar na previsão?** O preço de amanhã, não: às 11h a base só traz o de hoje. Usar o da hora prevista seria vazamento.
- **Já testado antes:** o preço de hoje, na mesma hora, para todos os clientes juntos (`lightgbm_consumo.py`). Mudou o erro em 0,2.
  Falta medir só nas casas com Spot, onde o efeito está.
- **Decisão:** o pico fica. O preço de hoje vira hipótese para as casas com Spot.
- **Cuidado:** o pico está no ano de teste. A hipótese só pode ser aceita ou recusada pelo período de escolha, onde o efeito também
  aparece.

Testes: `scripts/investigacoes/quem_sao_os_grupos.py` e `scripts/investigacoes/pico_de_preco.py`.

### 11. O dia do preço de 4.000 € fica ou sai?
- **Minha pergunta:** por que não excluir, se não vai se repetir e, se repetir, seria um desastre natural?
- **Onde está o estranho:** na coluna do preço, não no consumo. Em 17/08/2022 os clientes gastaram 685 MWh; um dia útil típico dos 60
  em volta gasta 640. É o 33º de 45 dias úteis, ou seja, um dia comum.
- **O que aconteceu:** não foi desastre nem apagão. Segundo a Autoridade de Concorrência, faltou oferta no leilão: usinas paradas,
  pouco vento e limite de transmissão na mesma hora. Ela propôs mudanças para evitar outro caso, então a chance de repetir existe.
- **E se esse dia não puder ser copiado?** O erro do ano de conferência vai de 67,11 para 67,07 copiando 1 dia, e fica em 62,96
  copiando 3. Só muda a previsão de 1 a 3 dias.
- **Decisão:** o dia fica, porque o consumo dele é normal. O preço daquela hora não guia a previsão.
- **Regra para os próximos:** tirar só quando a medida está errada, ou quando o alvo daquele dia não representa o que se quer prever.
  Se sair do treino, continua na conta do erro.

## 16/12/2026 · Do zero: que dia copiar

Refiz o raciocínio como se não existisse estudo nenhum, parte a parte. "Grupo" passa a ser o jeito de consumir;
as 69 linhas da base são **unidades de previsão** (condado, casa ou empresa, e contrato).

- **Pergunta:** o palpite mais simples é copiar um dia que já passou. Qual dia, e quantos?
- **Minha ideia:** quem para na folga copia dias do mesmo tipo (segunda copia quinta e sexta). Quem não para copia os dias mais
  perto. O Sol também copia os mais perto, porque não sabe que dia é.
- **Cuidado:** a decisão é às 11h da véspera. Para a segunda, o domingo ainda não acabou. O mais perto que existe é sexta e sábado.
- **Estaria errada se:** os dias mais perto não ganhassem nas casas, nas empresas que não param e no Sol.

| Erro médio na escolha | Mais perto (melhor) | Mesmo tipo (melhor) |
|---|---|---|
| Consumo das casas | **18,4** (3 dias) | 19,7 (3 dias) |
| Consumo das empresas | 140,4 (7 dias) | **91,8** (4 dias) |
| Sol medido, por condado (W/m²) | **25,2** (7 dias) | 26,3 (4 dias) |
| Produção das casas | **30,4** (10 dias) | 31,6 (4 dias) |
| Produção das empresas | 29,31 (7 dias) | 29,34 (4 dias) |

- **Segundas úteis, empresas:** quinta e sexta erram 14% do consumo; sexta e sábado, 21%. No ano seguinte, 13% e 21%.
- **Unidade por unidade, com 3 dias:** o mais perto ganhou em 31 de 31 casas e em 4 de 37 empresas. No ano seguinte, repetiram 21 casas
  e 2 empresas (21 e 41). A regra por unidade não é estável.
- **Produção das empresas:** empate. O Sol não sabe que dia é, mas a empresa sabe: com o mesmo Sol, ela manda 49% mais energia para a
  rede na folga (9 de 9 meses na escolha). A explicação provável é que usa menos lá dentro. Esse motivo desempatou para o mesmo tipo.

| Linha de base, consumo e produção juntos | Escolha | Conferência |
|---|---|---|
| Último dia conhecido, para todos | 73,1 | 88,6 |
| Último do mesmo tipo, para todos (linha de base atual) | 49,8 | 60,8 |
| 3 do mesmo tipo, para todos | 44,4 | 56,7 |
| Por perfil | 43,7 | 56,0 |

- **O que se sustenta:** copiar 3 dias em vez de 1 melhora 6,6% (de 3,9% a 9,1% ao sortear as semanas).
- **O que não se sustenta ainda:** separar os jeitos melhora 1,2%, mas a faixa vai de −0,5% a 2,9%. Pode ser sorte.
- **Consequência:** a linha de base do projeto era mais fraca do que poderia ser. Uma linha de base mais forte deixa menor o ganho do modelo.
  Os números daqui usam só as horas em que todas as regras conseguem prever, então não são comparáveis um a um com os do README.
- **Decisão:** a linha de base oficial passa a ser "por perfil".

Teste: `scripts/investigacoes/que_dia_copiar.py`.

### O que muda com a linha de base nova
O modelo é o mesmo. Só a comparação ficou mais difícil. As seções de 15/12 continuam com a linha de base antiga.

| Ano de teste | Linha de base antiga | Linha de base nova | Modelo |
|---|---|---|---|
| **Tudo** | 62,7 | **56,1** | **42,0** |
| Consumo, empresas | 105,3 | 94,0 | 83,5 |
| Consumo, residências | 27,7 | 26,3 | 17,4 |
| Produção, empresas | 52,1 | 46,6 | 31,4 |
| Produção, residências | 59,8 | 52,3 | 30,3 |
| Erro do saldo, MWh por hora | 6,0 | 5,2 | 2,9 |
| Energia errada no ano, ao preço da hora | € 8,4 mi | € 7,2 mi | € 4,1 mi |

- **O ganho do modelo caiu de 33% para 25%.** Ele continua ganhando nos doze meses, na produção e no consumo.
- **Alarme ao vivo:** o modelo perde da linha de base em 18 de 359 dias, na média de 7 dias. Com a antiga, eram 13.
- **Nos meses do Kaggle:** a linha de base erra 45,3, 39,0 e 81,0. O nosso erro e a distância para o 39º lugar não mudam.
- **As investigações antigas** continuam usando a primeira linha de base (`ultimo_do_mesmo_tipo`), para os números delas se repetirem.

Testes: `scripts/medir_tudo.py`, `scripts/investigacoes/comprar_ou_vender.py`, `scripts/simular_ao_vivo.py` e
`scripts/investigacoes/comparar_com_kaggle.py`.

### Por que tem produção à meia-noite?
- **Minha hipótese:** é a luz fraca da noite.
- **Faz sentido?** Em junho, sim: na Estônia o céu da meia-noite não escurece por completo.
- **Estaria errada se:** dezembro, com a noite bem escura, não ficasse perto de zero.

| Produção média por linha (kWh) | Junho | Dezembro |
|---|---|---|
| Meio-dia | 507,0 | 10,0 |
| Meia-noite | 0,96 | 0,56 |

- **Resultado:** ao meio-dia o inverno derruba a produção 50 vezes. À meia-noite ela não cai nem pela metade. A luz não explica,
  pelo menos não sozinha.
- **Quem produz:** quatro unidades de empresas (42, 56, 48 e 5) fazem 70% da produção da meia-noite.
- **Continua em aberto:** pode ser bateria ou outro gerador no mesmo ponto. A base não diz.
- **Pesa pouco:** em média 0,8 à meia-noite contra 284 ao meio-dia. Nada muda no modelo.

Teste: `scripts/investigacoes/producao_a_noite.py`.

## 17/12/2026 · Do zero: casa e empresa são iguais?

- **Decisão:** partir da ideia de que casa e empresa agem diferente, separar as duas e só depois resumir.
- **Estaria errada se:** no dia de descanso, as duas mudassem para o mesmo lado.

### Média ou mediana?
Consumo ao meio-dia de 01/09/2021, em kWh. Existiam 61 unidades naquela hora.

| Quem | Média | Mediana |
|---|---|---|
| Todas | 308 | 25 |
| Casas (30) | 13 | 7 |
| Empresas (31) | 593 | 278 |

- **Média:** 47 das 61 unidades ficam abaixo dela, porque duas gigantes fazem quase metade da soma.
- **Mediana de todas:** não é número de casa nem de empresa. Por isso separar vem antes de resumir.
- **Tamanhos diferentes:** cada unidade é comparada com a média dela no mesmo mês (índice, 100 = normal).

### O consumo já vem descontado do painel?
Isso estava escrito na seção de 15/12, sem teste. O teste compara dias úteis de muita e de pouca produção, na mesma unidade e no
mesmo mês, de abril a setembro.

| Consumo no dia de muito sol, em % do dia de pouco | Casas | Empresas |
|---|---|---|
| Meio-dia | 37 | 55 |
| 2h da manhã (controle, sem sol) | 101 | 99 |

- **Resultado:** sim. O consumo do meio-dia cai nas 69 unidades, e o da madrugada não muda.
- **Limite:** a base mostra o que foi puxado da rede, não quanto a casa gastou por dentro.

### O que muda no descanso?
- **Casas:** as 31 unidades puxam mais, de 101% a 118% do dia útil.
- **Empresas:** as 38 puxam menos, de 44% a 99%. Às 8h, o índice vai de 146 para 71.
- **Repete?** Até maio de 2022, 67 de 68 ficam do lado esperado. Depois, 69 de 69.
- **Empresa que não para:** não há um corte claro entre elas. Só as unidades 63 e 65 passam de 90% nos dois períodos. Melhor guardar
  a nota de cada uma do que criar um terceiro grupo.

Teste: `scripts/investigacoes/casa_e_empresa.py`.

## 17/12/2026 · Do zero: por que o consumo muda no ano?

A unidade 0 foi de 105 para 1.011 kWh por hora entre setembro de 2021 e dezembro de 2022. Três explicações possíveis: cresceu, é o frio
ou é a falta de sol. Como as três andam juntas, cada uma foi isolada.

### Ela cresceu?
- **Na unidade 0:** 9,6 vezes mais consumo é 3,8 vezes mais clientes e 2,5 vezes mais consumo por cliente.
- **Nas 69:** 59 terminaram com mais clientes. Por isso a análise do ano usa o consumo por cliente.
- **Por cliente, de junho para dezembro:** a casa típica puxa 4,5 vezes mais, e a empresa, 2 vezes.

### É o frio?
- **Como isolar:** só a madrugada, da 0h às 4h, quando o sol é zero o ano todo. Noites frias contra amenas, na mesma unidade e mês.
- **Estaria errado se:** a noite fria e a amena tivessem o mesmo consumo.
- **Resultado:** de outubro a março, a noite fria puxa 131% da amena nas casas (subiu nas 31) e 110% nas empresas (em 35 de 38).

### É a falta de sol?
- **Como isolar:** dias úteis, das 10h às 15h, divididos em frio ou ameno e em nublado ou de sol. 100 é o normal da unidade no mês.

| | Casas, nublado | Casas, de sol | Empresas, nublado | Empresas, de sol |
|---|---|---|---|---|
| Dia ameno | 99 | 66 | 104 | 85 |
| Dia frio | 135 | 94 | 116 | 94 |

- **Conferido:** dentro de cada linha a temperatura é parecida (diferença de até 0,3 °C). Então a queda é do sol.
- **Resultado:** frio e sol agem cada um por si. Nas casas isso vale nas 31; nas empresas, em 36 a 38 das 38, conforme a comparação.

### Quanto pesa cada um?

| Inverno dividido pelo verão, por cliente | Casas | Empresas |
|---|---|---|
| Madrugada, sem sol | 2,8 | 1,5 |
| 10h às 15h, com sol | 9,5 | 2,2 |

- **Limite:** na madrugada o número é do frio e do que vem com ele no inverno, não só da temperatura.
- **Cuidado achado no caminho:** juntar o tempo com os condados sem arredondar a latitude perde 73% das linhas, sem dar erro (58,5 numa
  tabela e 58,49999999999999 na outra). O código do projeto já arredondava.
- **Relógio do tempo medido:** corrigir a 1 hora do inverno não muda nenhum destes resultados.

Teste: `scripts/investigacoes/frio_ou_falta_de_sol.py`, com `--relogio` para a última conferência.

## 17/12/2026 · Do zero: dá para confiar na previsão do tempo, e a produção segue o sol?

### Qual previsão existe na hora
- **Só a da véspera:** a entrega é às 11h da véspera, e a previsão do próprio dia sai às 2h do dia seguinte. Ela acerta mais
  (meio-dia de 02/06/2022 em Harjumaa: 140 contra 136 medido; a da véspera dizia 324), mas usá-la seria vazamento.

### A previsão da véspera é boa?

| Média do dia, todos os condados | Erro médio |
|---|---|
| Temperatura | 0,45 °C |
| Sol | 11% do sol médio |
| Sol, repetindo o último dia medido | 29% |

- **Estaria errada se:** errasse tanto quanto repetir o último dia medido. Erra menos da metade.
- **No ano:** 10% de junho a agosto, 17% de dezembro a fevereiro, quando quase não há sol.

### A produção segue o sol?
- **Como medir:** kWh do dia divididos pela potência dos painéis. Na unidade 0, a produção de maio foi de 8.830 para 22.115 kWh por dia em um ano, mas a
  potência dobrou; por kW, foi de 3,61 para 4,45.
- **Correlação por unidade (mediana):** sol medido, 0,95 nas casas e 0,92 nas empresas. Sol previsto, 0,94 e 0,91.
- **Conferido de outro jeito:** em cada mês de abril a setembro, dias com previsão de muito sol produzem mais que os de médio, e estes mais que os de
  pouco. Vale nas 69 unidades.

### Por que a empresa rende menos com pouco sol?
- **Rendimento:** com sol médio acima de 100 W/m², a casa manda cerca de 1,8 kWh por kW para cada 100 de sol. A empresa vai de 0,48 (pouco sol) a 1,42.
- **Palpite:** para a rede só vai o que sobra do uso da própria empresa.
- **Teste:** com o mesmo sol, mês e unidade, no descanso deve sobrar mais. Nas empresas, 132 para cada 100 do dia útil (38 de 38). Nas casas, 101 (20 de 31).

### A neve, sem o frio atrapalhar
Dias de novembro a março, com pelo menos 1 cm de neve nos 3 dias antes, contra dias da mesma unidade, mês, faixa de sol e faixa de 2 °C. 100 é sem neve.

| | Casas | Empresas |
|---|---|---|
| Abaixo de 0 °C | 61 | 49 |
| Acima de 0 °C | 114 | 105 |

- **Novidade em relação à análise de 15/12:** a queda só aparece abaixo de zero, o que combina com a neve derretendo.
- **Limite:** há poucos dias parecidos. Sorteando os dias de novo, 90% dos resultados abaixo de zero ficam entre 42 e 82 nas casas e entre 34 e 89 nas
  empresas. A direção é clara; o tamanho, não. E a base não diz se o painel estava coberto: segue candidata a causa.
- **Ideia:** no modelo da produção, juntar neve e temperatura abaixo de zero (entrou nas hipóteses).

Teste: `scripts/investigacoes/previsao_e_producao.py`, com `--sorteio` para a última conferência.

## 17/12/2026 · Do zero: a primeira previsão

A linha de base escolhida em 16/12 ("por perfil") foi refeita do zero, a partir do palpite mais simples: copiar o último dia conhecido, que é o de
dois dias antes. Os números bateram com os de 16/12. O que ficou mais claro:

- **Onde o erro mora:** só nas empresas, e só quando um dia útil copia descanso, ou o contrário. De set/2021 a mai/2022, em % do consumo:

| Dia previsto | Seg | Ter | Qua | Qui | Sex | Sáb | Dom |
|---|---|---|---|---|---|---|---|
| Casas | 19 | 19 | 15 | 17 | 15 | 17 | 16 |
| Empresas | 32 | 35 | 11 | 12 | 13 | 44 | 46 |

- **Copiar um dia do mesmo tipo:** nas empresas, o erro do consumo cai de 25,5% para 13,5%. Nas casas, sobe de 16,9% para 17,5%.
- **Por que olhar em %:** em kWh, cinco unidades de empresas (5, 48, 56, 10 e 52) fazem 56% do erro do consumo e escondem o resto.
- **Empates:** 3 e 4 dias no consumo das empresas, e 7 e 10 na produção das casas. Fica o menor número de dias.
- **O empate na produção das empresas** (7 mais perto ou 4 do mesmo tipo, 56,9% cada) foi decidido pelo motivo do descanso. No ano de conferência, o
  mesmo tipo ganhou: 46,6% contra 48,5%.
- **Dois números para o descanso:** aqui aparecem 49% (16/12) e 32% (hoje). O primeiro soma todas as empresas, e as grandes pesam mais. O segundo é a
  unidade típica, com a mesma faixa de sol. Os dois vão na mesma direção.
- **O que falta à linha de base:** ela só olha para trás. Na unidade 0, em 18/06/2022, ela disse 11.740 kWh e deram 2.511. O sol previsto na véspera era 102,
  contra 225 a 331 nos outros dias daquela semana. É a informação que o modelo vai usar.

Teste: `scripts/investigacoes/que_dia_copiar.py`, itens 1, 5 e 7.

## 17/12/2026 · Do zero: os modelos, o preço e a conta final

O caminho foi refeito até o fim, agora contra a linha de base nova. Produção (30,9), consumo (53,2) e os dois juntos (42,0) deram o mesmo de antes. Aqui só
entra o que é novo.

### O tamanho do modelo foi escolhido ou só aceito?
As 200 árvores de 31 folhas tinham ficado para testar depois. Erro da produção, em kWh por hora:

| Folhas em cada árvore | 4 | 8 | 15 | **31** | 63 | 255 | 1.023 |
|---|---|---|---|---|---|---|---|
| Nos dados que ele já viu | 25,7 | 19,9 | 17,4 | **15,7** | 14,5 | 11,7 | 9,0 |
| Nos seis meses de escolha | 33,1 | 26,6 | 23,6 | **21,6** | 20,9 | 21,0 | 20,9 |

- **Decorar:** com 1.023 folhas, o erro no que ele já viu cai quase pela metade, e nos meses novos quase não muda. O erro do treino engana.
- **Número de árvores:** 50 erram 25,7; 100, 21,9; 200, 21,6; 800, 20,9.
- **Decisão:** ficar com 200 e 31. Aumentar daria uns 3% a menos de erro na escolha. É pouco, e deixa o modelo mais pesado e mais difícil de explicar.

### De que coluna ele depende?
Embaralhando uma coluna por vez em abril e maio de 2022, o erro da produção sobe:

| Sol previsto | Qual unidade | Memória de 14 dias | Descanso | Hora | Neve, temperatura, nuvens |
|---|---|---|---|---|---|
| 137 | 12 | 3 | 2 | 1 | perto de 0 |

Isso mostra do que o modelo depende, não o que causa a produção. E vale para abril e maio: para julgar a neve, teria que ser no inverno.

### E se o modelo soubesse o preço de amanhã?
O preço de amanhã não existe às 11h, então usar é vazamento. Foi testado só para achar o limite:

| Erro do consumo | Escolha | Ano de teste |
|---|---|---|
| Sem preço | 54,1 | 53,2 |
| Com o preço de hoje, na mesma hora | 54,3 | 53,4 |
| Com o preço verdadeiro de amanhã | 54,2 | 53,4 |

Nem o preço verdadeiro ajuda. As casas com contrato Spot reagem ao preço, mas isso explica poucas horas e não melhora a previsão do conjunto.

Testes: `scripts/investigacoes/tamanho_e_importancia.py` e `lightgbm_consumo.py amanhã`.

## 17/12/2026 · Uma rede neural erra menos que as árvores?

**Pergunta:** o modelo em uso é de árvores. Uma rede treinada com backpropagation, com os mesmos ingredientes, erra menos?

Duas redes foram testadas, com as mesmas colunas, o mesmo alvo e o mesmo peso das árvores:
- **Rede simples:** olha uma hora por vez.
- **Rede GRU:** lê as 24 horas do dia em sequência, nos dois sentidos, e responde todas juntas. O formato veio da solução do 1º lugar.

Erro médio por hora, em kWh, nos seis meses de escolha:

| Modelo | Produção | Consumo |
|---|---|---|
| Árvores | 21,6 | 54,2 |
| Rede simples | 19,8 | 54,2 |
| Rede GRU | 20,2 | 52,9 |
| **Média: árvores e GRU** | **19,9** | **52,0** |

**Decisão, antes de olhar o ano de teste:** a média das árvores com a GRU. Uma rede só para os dois lados, e a melhor no consumo, que é onde está a maior parte do erro.

| Ano de teste | Produção | Consumo | Juntos |
|---|---|---|---|
| Linha de base | 49,2 | 63,0 | 56,1 |
| Árvores | 30,9 | 53,2 | 42,0 |
| GRU (média de três) | 29,2 | 50,8 | 40,0 |
| **Árvores e GRU** | **29,0** | **51,2** | **40,1** |

- **Ganho:** 4,6% menos erro que as árvores, nos doze meses, nos dois lados.
- **A média empatou com a rede sozinha** no ano de teste. A escolha não mudou depois de ver isso.
- **Sorte do sorteio:** três redes com pesos iniciais diferentes deram quase o mesmo erro (29,6, 29,4 e 29,4 na produção).
- **Por que juntar ajuda:** em 19% das horas da produção e 12% das do consumo, um erra para cima e o outro para baixo.
- **Custo:** uns 25 minutos de treino para as seis redes, contra menos de 1 das árvores. E uma rede não dá para abrir e mostrar.

**Como fica:** as árvores continuam sendo o modelo em uso. A rede fica medida, como próximo passo.

Teste: `scripts/investigacoes/rede_neural.py`, com `requirements-rede.txt`. Código em `src/enefit/rede.py`.

## 17/12/2026 · A técnica certa, ou os ingredientes certos?

**Pergunta:** o ganho sobre a linha de base vem do LightGBM, ou do que foi contado a ele? Uma regressão linear recebeu os mesmos ingredientes, com uma
coluna de 0 e 1 para cada hora e cada unidade, e uma regressão para casas e outra para empresas.

| Erro em kWh por hora | Produção, escolha | Consumo, escolha | Produção, ano de teste | Consumo, ano de teste |
|---|---|---|---|---|
| Linha de base | 33,0 | 61,8 | 49,2 | 63,0 |
| Regressão linear | 28,7 | **54,0** | 41,2 | 54,1 |
| LightGBM | **21,6** | 54,2 | **30,9** | **53,2** |

- **Na produção, a técnica importa:** o LightGBM erra 25% menos que a regressão.
- **No consumo, é empate.** Quem baixou o erro foram os ingredientes: o ritmo dos últimos dias e o que muda amanhã.
- **Decisão:** LightGBM nos dois lados, para manter uma técnica só. No consumo, a regressão seria uma escolha tão boa quanto.
- **Por que 54,2 aqui e 54,1 antes:** é o mesmo modelo. Aqui entram só as horas em que a linha de base também responde.

Teste: `scripts/investigacoes/comparar_tecnicas.py`.

## 17/12/2026 · O que o 1º lugar fez, e quanto vale nos nossos dados

O nosso caminho já estava fechado. Só então a solução do 1º lugar (usuário hyd) foi lida, no texto e na palestra dele.

**O que ele fez de diferente:**
- Criou umas 5.000 colunas, quase todas de passado, e ficou com 600. Nós usamos 13 e 9.
- Previu dois alvos: o valor por kW, e a mudança em relação a 2 dias antes. Nós, um.
- Tirou a média de 4 XGBoost e 2 redes GRU. Nós usamos 2 LightGBM.
- Não publicou os parâmetros: disse que quase não mexeu neles. Deixou o gás de fora, como nós.

Cada ideia foi acrescentada à anterior. Erro em kWh por hora:

| Passo | Produção, escolha | Consumo, escolha | Juntos, escolha | Juntos, ano de teste |
|---|---|---|---|---|
| Linha de base | 33,0 | 61,8 | 47,4 | 56,1 |
| As nossas árvores | 21,6 | 54,2 | 37,9 | 42,0 |
| + umas 90 colunas | 19,5 | 54,8 | 37,1 | 40,9 |
| + árvores maiores (600 de 63 folhas) | 19,0 | 54,3 | 36,6 | 40,0 |
| + segundo alvo, e a média dos dois | 18,8 | 51,4 | 35,1 | 38,9 |
| **+ a rede GRU na média** | **18,6** | **49,5** | **34,0** | **38,1** |

- **O que mais ajudou:** a média dos dois alvos. O segundo alvo sozinho não ganha do primeiro (37,1 contra 36,6 na escolha), mas os dois erram diferente.
- **Mais coluna nem sempre ajuda:** no consumo, só as colunas novas pioraram um pouco o erro na escolha.
- **No ano de teste,** tudo junto erra 9% menos que as nossas árvores, e 32% menos que a linha de base.

**A mesma prova do vencedor:** a nota do placar é de outros meses, então não dá para comparar. Ele contou que testava treinando nos primeiros 500 dias e
prevendo o resto. Essa prova nós conseguimos repetir, com todas as linhas:

| Quem | Erro | Acima do 1º lugar |
|---|---|---|
| Linha de base | 66,0 | 62% |
| As nossas árvores | 48,5 | 19% |
| **Com as ideias dele** | **42,6** | **5%** |
| XGBoost dele, sozinho | 41,6 | 2% |
| 1º lugar: XGBoost e GRU | 40,7 | |

- **O que ainda falta:** provavelmente as colunas. Ele testou milhares, e nós 66 de passado. Isso é palpite, não foi testado.

**Decisão:** o que roda continua simples, com dois LightGBM. O próximo passo já está medido: com dois alvos e mais colunas, só com árvores, o erro vai
a 38,9. Com a rede, a 38,1.

Testes: `scripts/investigacoes/ideias_do_primeiro_lugar.py` e `src/enefit/passado.py`. O teste contra vazamento também cobre as colunas novas.

## 17/12/2026 · De qual período é cada número?

Ao revisar o diário, achei uma contradição. A regra dizia "toda escolha sai das seis provas, o ano só confere". Mas três decisões apareciam com o
erro do ano de teste. As escolhas estavam certas. O número mostrado é que era o errado.

| Decisão | Opção | Seis provas (escolher) | Ano de teste (conferir) |
|---|---|---|---|
| Que linha de base usar | Copiar 2 dias antes | 77,1 | 88,8 |
| | Copiar 7 dias antes | 56,8 | 69,1 |
| | Último dia do mesmo tipo | 54,4 | 62,7 |
| | **Por perfil** | **47,4** | **56,1** |
| O que prever na produção | Linha de base | 33,0 | 49,2 |
| | Produção total | 32,4 | 55,3 |
| | **Produção por kW** | **23,6** | **34,3** |
| Preço no consumo | **Sem preço** | **54,1** | **53,2** |
| | + preço da luz da véspera | 54,3 | 53,4 |
| | + preço do gás | 55,7 | 56,8 |

- **Resultado:** a ordem é a mesma nos dois períodos, com uma exceção. Prever a produção total quase empata com a linha de base nas provas, e perde dela no ano.
- **Regra daqui para a frente:** decisão se mostra com as seis provas. O ano de teste aparece só no resultado, ou com o nome dele do lado.

Testes: `scripts/medir_linha_de_base.py`, `scripts/investigacoes/dados_crus_ou_ingredientes.py`, `lightgbm_consumo.py` e `gas.py`.

## 17/12/2026 · Perguntas de revisão do método

### O pico de 4.000 € pesa na média?
Não. É 1 hora em 15.286. A média do preço é 157,06 com ele e 156,81 sem ele, e a mediana é 128,28 nos dois casos.
- **Decisão:** manter. É real (fonte oficial), quase não pesa, e pode ser um sinal de como o consumo reage ao preço.

### A validação deveria comparar setembro com setembro?
A base tem 21 meses, então só de setembro a maio existe o mesmo mês em dois anos. Previsão de set/2022 a mai/2023, um mês por vez:

| O modelo treina com | Produção | Consumo | Juntos |
|---|---|---|---|
| Só o mesmo mês do ano anterior | 29,9 | 58,5 | 44,2 |
| Tudo o que veio antes | 28,2 | 54,6 | **41,4** |
| Tudo, menos a mesma época do ano anterior | 29,8 | 55,7 | 42,7 |
| Tudo, menos três meses de outra época | 28,6 | 54,5 | 41,5 |
| Linha de base | 46,0 | 67,7 | 56,8 |

- **Achado:** a época importa. Sem ela no treino o erro sobe 3%. Tirar outros três meses não muda quase nada.
- **Mas** treinar só com a mesma época é pior do que usar tudo.
- Copiar o mesmo dia do ano anterior erra 127,0, e 80,5 corrigido pelo tamanho: as unidades mudaram demais.
- **Decisão:** seguir treinando com tudo o que veio antes. As seis rodadas (dez a mai) não veem verão nem outono, e isso fica
  dito como limite. O ano de teste cobre os 12 meses, e em 9 deles o modelo já viu o mesmo mês do ano anterior.

### E se a largada fosse uma corrida com todos os modelos?
Sete famílias, todas as colunas (25 na produção, 27 no consumo), mesmas seis rodadas:

| Família | Produção | Consumo | Tempo (as duas) |
|---|---|---|---|
| Linha de base | 33,0 | 61,8 | |
| Regressão linear | 28,6 | 71,2 | 25 s |
| Vizinhos mais próximos | 30,5 | 76,5 | 33 s |
| Uma árvore | 24,4 | 61,9 | 6 s |
| Floresta aleatória | 25,7 | 59,1 | 3,5 min |
| **LightGBM** | **21,7** | **56,1** | 2 min |
| Rede neural simples | 19,9 | 65,9 | 8 min |
| Rede recorrente (GRU) | 20,0 | 54,5 | 17 min |

- Com 1 em cada 5 dias de treino, o LightGBM fica em primeiro nos dois lados (23,0 e 57,8). A amostra bastaria para escolher.
- **Decisão:** seguir com ele. É o melhor entre os rápidos, e o único deles que ganha da linha de base nos dois lados com folga.

### E que colunas ficam?
Embaralhando uma por vez e tirando as que menos importam:

| Colunas | Produção | Consumo |
|---|---|---|
| Todas | 21,7 | 56,1 |
| As 13 que mais importam | 21,4 | 53,1 |
| As 7 que mais importam | 21,5 | **52,6** |
| As 3 que mais importam | 24,0 | 57,8 |
| As que estão em uso (13 e 9) | 21,6 | 54,2 |

- **Achado:** coluna demais atrapalha, principalmente no consumo. Produção: potência, sol previsto, unidade e memória. Consumo: o ritmo
  dos últimos dias, a unidade, e o que muda no sol e no frio.
- No ano de teste, as sete de cada lado erram 42,4, e as que estão em uso, 42,0. É empate.
- **Decisão:** não trocar. Os dois caminhos chegam ao mesmo lugar. O ganho de 3% no consumo não se repetiu no ano: mais um sinal de que
  seis rodadas sem verão contam só parte da história.

Testes: `scripts/investigacoes/validar_por_estacao.py`, `triagem_de_modelos.py` e `colunas_que_ficam.py`.

## 18/12/2026 · O modelo em uso passa a ser LightGBM + GRU

**Decisão:** a previsão sai uma vez por dia. Treinar 25 minutos uma vez por mês não é custo, e a mistura é a que
menos erra. O modelo em uso passa a ser a mistura.

- **Como os dois se juntam:** em cada hora, a previsão é a média simples do LightGBM com a média de 3 redes GRU (sementes 0, 1
  e 2): `(LightGBM + GRU) / 2`. A mistura foi escolhida no período de escolha, antes de olhar o ano de teste.
- **Tempo:** o LightGBM treina em cerca de 1 minuto. O conjunto inteiro (LightGBM e seis redes: 3 sementes × 2 lados) levou
  43 minutos num computador de 4 núcleos e 16 GB, sem placa de vídeo. Prever o ano inteiro leva 52 segundos; um dia, menos que isso.
- **Código:** `src/enefit/previsao.py` (classe `Conjunto`), `src/enefit/rede.py` e `src/enefit/arvores.py`.

### Quantos neurônios?

Os 64 eram o padrão do código, sem teste. Cada tamanho previu os seis meses de escolha (dez/2021 a mai/2022), treinando só
com o que veio antes, com uma semente e 10 voltas. O LightGBM sozinho erra 21,6 na produção e 54,2 no consumo.

| Neurônios | Produção, sozinha | Produção, com LightGBM | Consumo, sozinha | Consumo, com LightGBM | Minutos para os 6 treinos (produção + consumo) |
|---|---|---|---|---|---|
| 32 | 20,7 | 20,2 | 53,4 | 52,4 | 8,6 + 8,3 |
| 64 | 20,2 | **19,9** | 52,9 | **52,0** | 8,9 + 13,2 |
| 128 | 20,4 | **19,9** | 52,4 | **52,0** | 28,0 + 30,3 |

- **Achado:** junto do LightGBM, que é como a rede é usada, 64 e 128 empatam. A diferença é de 0,05, menor que a variação
  entre sementes (uns 0,2). O 128 leva três vezes mais tempo. O 32 erra mais.
- **Decisão:** ficam os 64. Era o tamanho já medido no ano de teste, então os números do ano não mudam.

Teste: `scripts/investigacoes/tamanho_da_rede.py`.

### O que muda nos números do ano de teste

Antes, os números de decisão vinham do LightGBM treinado de novo a cada mês. Agora vêm do modelo em uso, treinado uma vez,
antes do ano.

| | Antes (LightGBM, todo mês) | Agora (LightGBM + GRU) |
|---|---|---|
| Erro médio por unidade e hora (kWh) | 41,4 | **40,1** |
| Erro do saldo (MWh por hora) | 2,9 | 2,8 |
| Horas devolvendo energia avisadas | 89% | 88,1% |
| Faixa de confiança (meta 80%) | 78% | 77,6% |
| Dias com alarme | 18 de 359 | **12 de 359** |
| Energia prevista errado no ano | € 4,1 milhões | € 4,0 milhões |

- **Achado:** por unidade, a mistura erra 3% menos. Somando todos os clientes, os erros se compensam e o saldo melhora pouco (2,9 para 2,8).
  O alarme acende menos.
- **Treinar todo mês ajuda pouco:** o LightGBM vai de 42,0 (uma vez) a 41,4 (todo mês). A rotina mensal fica, porque é barata
  e acompanha os clientes novos.
- **O painel** (`python -m enefit.servico painel`) mostra esse mesmo ano, dia a dia. Exemplo, 10/05/2023: erro de 4,5 MWh
  por hora contra 8,7 da linha de base, 9 horas vendendo energia previstas e 9 reais, 83% das horas dentro da faixa.

### E se a previsão do tempo acertasse 100%?

**Minha hipótese:** a previsão do tempo é onde está a incerteza. Ela não está sob controle e não acerta sempre. Se
acertasse, quanto o modelo melhoraria?

**Como medir:** três LightGBM iguais em tudo, treinados antes de junho de 2022 e medidos no ano seguinte. Muda só o tempo
do dia previsto: a previsão da véspera (o de sempre); o tempo que fez; e os dois juntos. Com mais informação e nada a
menos, "os dois" é o teto mais justo. Na vida real é impossível: às 11h da véspera, o tempo de amanhã ainda não aconteceu.

| | Linha de base | Modelo | Tempo que fez | Os dois |
|---|---|---|---|---|
| Erro por unidade e hora (kWh) | 56,1 | 41,9 | 40,7 | 40,1 |
| Produção, em % da energia | 44,2% | 27,5% | 26,6% | 25,5% |
| Consumo, em % da energia | 13,2% | 11,1% | 10,8% | 10,8% |
| Saldo de todos os clientes (MWh por hora) | 5,22 | 2,92 | 2,84 | **2,74** |

- **Achado 1, o ano:** trocando a previsão pelo tempo que fez, o erro do saldo cai 3%; com os dois juntos, 6%. A previsão do tempo responde por uma parte pequena
  do erro; o resto vem de outras causas, como o consumo das empresas e os clientes que entram.
- **Achado 2, dia a dia:** os dias, em 4 grupos de 91, pelo tamanho do erro da previsão do sol (em W/m², para não favorecer
  o inverno, quando há pouco sol):

| A previsão do sol | Acertou (~2%) | Errou pouco (~6%) | Errou médio (~9%) | Errou muito (~18%) |
|---|---|---|---|---|
| Erro do saldo, modelo (MWh por hora) | 2,23 | 2,89 | 2,92 | **3,64** |
| Erro do saldo, sabendo o tempo | 2,14 | 2,79 | 2,81 | 3,23 |

  O erro sobe junto com o erro do sol (correlação dia a dia de 0,25 no saldo e 0,36 na produção). Mas, mesmo sabendo o
  tempo, os dias do último grupo erram mais: são, na maioria, de primavera e verão, com mais energia. Saber o tempo tira
  11% do erro desses dias.
- **Achado 3, o pior dia (06/04/2023):** com o tempo que fez, o erro cairia de 13,7 para 7,8 MWh por hora (43% menos), abaixo
  da linha de base (8,5). Das 10h às 13h, a previsão prometeu 41% mais sol do que veio. Neste dia, a previsão do tempo
  explica quase metade do erro.
- **Na mesma conta dos 43%, o ano cai 3%** (2,92 para 2,84). Com os dois juntos, o pior dia cai 28% (13,7 para 9,9) e o ano, 6%.
- **Leitura:** a previsão do tempo explica os piores dias, não a média do ano.
- **Correção:** `piores_dias.py` dizia "40% mais sol na média do dia". Aquela conta comparava a
  previsão por condado com o tempo medido em todos os 112 pontos, inclusive no mar e nos países vizinhos. Na mesma base, a
  diferença do dia é de 27%; das 10h às 13h, de 41%.
- **Limite:** o "tempo que fez" é o medido nos pontos do mapa, não em cima dos painéis. Medido só com o LightGBM.

Teste: `scripts/investigacoes/previsao_do_tempo_perfeita.py`.

## 19/12/2026 · O painel sai da minha máquina

- **O que fiz:** montei a imagem Docker num servidor de 2 núcleos e 8 GB, que tem outros sites. O painel ficou limitado a 1
  núcleo e 3 GB, e atende em https://enefit.simia.digital.
- **Decisão:** não treinar no servidor. Levei o modelo já treinado (4 MB) e as duas tabelas prontas (100 MB), para não
  disputar o processador com os outros sites.

| Medido no servidor, no Docker | |
|---|---|
| Tamanho da imagem | 2,1 GB |
| Previsão do ano inteiro, ao abrir o painel | 71 s |
| Memória do painel em uso | 1,3 GB |
| Previsão de um dia em arquivo (`prever 2023-05-10`) | 77 s |

- **Erro que apareceu no caminho:** troquei o nome de uma coluna no código, e a previsão do dia parou. As tabelas guardadas no
  disco ainda tinham o nome antigo. Os 55 testes passavam, porque nenhum lê essas tabelas guardadas.
- **O que aprendi:** teste que passa não substitui rodar o comando que o usuário roda.
- **Limite:** o treino dentro do Docker ainda não foi medido.

## 19/12/2026 · Dez dias seguidos de alarme, a volta das festas e a faixa de 80%

Duas coisas me incomodavam: a faixa prometia 80% e entregava 77,6%, e o gráfico do alarme mostrava erros em dias seguidos.
Fui ver o que aconteceu nesses dias. Tudo foi escolhido nas seis rodadas; o ano de teste só mediu.

### Os dez dias de alarme, de 9 a 18 de dezembro de 2022

- **O que houve:** o modelo errou 1,3 MWh por hora, menos da metade da média dele no ano (2,8). A linha de base errou 1,2, contra
  5,2 no ano. Os dias estavam parecidos, frios e quase sem sol. Nessa hora, copiar funciona muito bem.
- **Trocar o modelo pela linha de base quando o alarme acende?** Testei, e piora nos dois períodos. Nos dias de alarme, o erro vai
  de 2,50 para 3,03 nas seis rodadas, e de 1,58 para 2,16 no ano de teste.
- **Leitura:** o alarme compara os dois. Ele não mostra um erro grande se a linha de base errar mais ainda. Foi o que
  aconteceu em janeiro.

### O erro sério: a volta das festas

- **O que houve:** de 2 a 12 de janeiro de 2023, o modelo previu menos do que veio, onze dias seguidos. Quase tudo nas empresas. O
  alarme não acendeu, porque a linha de base errou mais.
- **Causa:** a memória do consumo olha os últimos 7 dias. No começo de janeiro, esses dias são de festa, com empresa parada. No
  inverno anterior foi igual: de 2 a 12 de janeiro de 2022, os erros foram todos para baixo.
- **Como confirmei:** refiz o LightGBM com uma memória que pula os dias de 24 de dezembro a 1º de janeiro.

| Erro das empresas, 2 a 15 de janeiro (MWh por hora) | Memória de hoje | Sem os dias de festa |
|---|---|---|
| 2022, nas seis rodadas | 3,93 | 2,94 |
| 2023, no ano de teste | 3,72 | 2,64 |

- **Decisão:** não entra no que roda, porque pede treinar as redes de novo. O aviso das festas, mais abaixo, resolve sem isso.

### Corrigir dois dias depois

O valor real chega com dois dias de atraso. Se o erro se repete para o mesmo lado, dá para corrigir os próximos dias.

- **Onde corrigir:** o erro das empresas dura dias (correlação de 0,42 com o de dois dias antes). O da produção solar, não (0,09).
- **Quanto corrigir:** metade. Descontar o erro inteiro piora, porque o tempo de amanhã é outro.

| Erro do saldo (MWh por hora) | Seis rodadas | Ano de teste |
|---|---|---|
| Sem corrigir | 2,51 | 2,83 |
| Empresas, 2 dias seguidos, metade | **2,40** | **2,76** |
| Empresas, 2 dias seguidos, o erro inteiro | 2,54 | 2,87 |

- **A primeira tentativa não passou:** corrigir o saldo inteiro, com 4 dias seguidos, parecia tão boa quanto nas seis rodadas (2,40),
  e piorou o ano de teste (2,86). Misturava o erro do sol, que não se repete. Só depois separei por cliente. Por isso, olhei o
  ano de teste duas vezes nesta decisão.
- **O que muda na prática:** na volta das festas, de 5 a 11 de janeiro, o erro cai de 4,9 para 3,0. A previsão sobe, e a Enefit compra mais.
  Nos dias 13 e 14 a correção passa do ponto, e no 15 ela desliga.
- **Tamanho do ganho:** 2,5% no ano. Sorteando as semanas, o ganho fica entre 0,001 e 0,15: pequeno, quase sempre positivo.

### A faixa chega aos 80%

| Horas dentro da faixa | Seis rodadas | Ano de teste |
|---|---|---|
| Como era: 30 dias, pedindo 80% | 77,3% | 77,6% |
| Olhar 45 dias | 77,2% | não medi |
| Olhar 60 dias | 77,1% | não medi |
| 30 dias, pedindo 84% (com a correção) | **80,3%** | **81,1%** |
| O mesmo, com o aviso das festas | não se aplica | **81,5%** |

- **Achado:** olhar mais dias não ajuda. Pedir um pouco mais, sim: o futuro erra um pouco mais que os últimos 30 dias.
- **Custo:** a faixa fica um pouco mais larga, de 4,5 para 4,7 MWh, em média.
- **Limite:** nos piores meses, março e dezembro, entrega 73% e 76%. Antes eram 67%.

### Avisar antes das festas

Pensei em duas saídas. A primeira: a empresa para no fim do ano, e a data é conhecida. Então, por que esperar o erro aparecer?

- **O que é conhecido antes:** a data, pelo calendário. O tamanho da queda, não. Ele só pode vir de um inverno que já passou.
- **Como testei:** medi o tamanho no inverno de 2021 (seis rodadas) e usei no de 2022 (ano de teste), que não entrou na conta.

| Consumo das empresas, em relação ao previsto | Inverno de 2021 | Inverno de 2022 |
|---|---|---|
| 23 a 26/12: a empresa para | -17% | -17% |
| 27/12 a 1/1: parte continua parada | -6% | -4% |
| 2 a 9/1: a empresa volta, e a memória ainda tem dia de festa | +21% | +15% |

| Erro do saldo, 23/12/2022 a 9/1/2023 (MWh por hora) | Média |
|---|---|
| Só o modelo | 4,06 |
| Linha de base | 5,07 |
| Só a correção de dois dias | 3,19 |
| **Aviso das festas** | **1,95** |

- **Decisão:** entra. Nas festas vale o aviso; nos outros dias, a correção. Nunca os dois juntos, para não contar o mesmo erro duas vezes.
- **No ano de teste:** o erro do saldo vai de 2,83 para 2,70. Sorteando as semanas, o ganho fica entre 0,02 e 0,28.
- **Onde piora:** em 26 de dezembro (1,1 para 3,3) e 6 de janeiro (2,4 para 5,2), as empresas já estavam mais perto do normal.
- **Cuidado:** vi os erros dos dois invernos antes de ter a ideia, e só existem dois. O desconto precisa ser refeito a cada ano.

### Trocar pela linha de base depois de dois dias de erro?

A segunda saída era a minha hipótese: se o modelo errou dois dias, usar a linha de base até ele voltar a acertar.

- **Sem vazamento:** às 11h do dia 4, eu conheço os dias 2 e 3. A troca só pode começar na previsão do dia 5, e ninguém sabe se o erro vai continuar.

| Erro do saldo (MWh por hora) | Seis rodadas | Ano de teste | 5 a 11 de janeiro de 2023 |
|---|---|---|---|
| Só o modelo | 2,51 | 2,83 | 4,9 |
| As empresas erram 2 dias para o mesmo lado: linha de base | 2,70 | 3,08 | 5,4 |
| O modelo perde da linha de base 2 dias: linha de base | 2,62 | 2,97 | 4,9 |
| As empresas erram 2 dias para o mesmo lado: desconta metade | **2,40** | **2,76** | **3,0** |

- **Por que não funciona:** a linha de base copia os mesmos dias de festa. Em janeiro, ela errou mais que o modelo.
- **Decisão:** a hipótese caiu. Fica a correção pela metade.

### O que a mudança do tempo faz no consumo das casas

`mudou_frio` e `mudou_sol` são uma subtração: a previsão do tempo para a hora, menos a média dela nos três dias lembrados. Em 6 de dezembro
de 2021, às 13h: -17 °C menos -5 °C dá -12 °C; e 86 W/m² menos 58 W/m² dá +28 W/m².

| De set/2021 a mai/2022, nas casas | Consumo, em relação aos dias lembrados |
|---|---|
| Noite mais de 5 °C mais fria | +28% |
| Noite mais de 5 °C mais quente | -20% |
| Dia com mais de 150 W/m² de sol a menos | +96% |
| Dia com mais de 150 W/m² de sol a mais | -53% |

- **Leitura:** com mais sol, a casa usa a própria energia e puxa menos da rede. Quando o frio quase não mudou, o efeito do sol continua (-49%).

Código: `src/enefit/ajuste.py` e `src/enefit/confianca.py`. Testes, em `scripts/investigacoes/`: `erros_seguidos.py`,
`volta_das_festas.py`, `aviso_das_festas.py` e `quanto_pesa_a_mudanca.py`.

## 20/12/2026 · Quanto vale cada variável

A conta de embaralhar diz do que o modelo depende. Faltava responder de um jeito mais direto: se eu tirar uma variável e treinar de novo, quanto
o erro sobe? Seis rodadas (dez/2021 a mai/2022), LightGBM, só com as variáveis em uso. O ano de teste não entra.

| Produção (erro com todas: 21,6) | Sobe | Onde mais aparece |
|---|---|---|
| Sol previsto (os dois números de sol) | **12,1** | pior que a linha de base sem ele: 33,7 contra 33,0 |
| Hora do dia | 0,9 | |
| Dia de descanso | 0,6 | empresas, no descanso: 2,8 |
| Neve e memória de 14 dias, juntas | 0,4 | inverno: 4,1 para 4,6, 11% a mais |
| Só a neve | 0,04 | inverno: 4,13 para 4,20 |

| Consumo (erro com todas: 54,2) | Sobe | Onde mais aparece |
|---|---|---|
| Memória de 3 dias parecidos | **17,2** | |
| As duas mudanças, juntas | 7,2 | |
| Mudança no frio | 3,8 | frio mudou mais de 5 °C: 7,0 |
| Mudança no sol | 3,5 | sol mudou mais de 150 W/m²: 19,3 |
| Dia de descanso | 0,1 | a memória já copia dias do mesmo tipo |
| Frio previsto, sozinho | -0,4 | o que pesa é a mudança, e não o frio em si |

- **Neve:** o efeito no painel é grande, mas o modelo final quase não precisa dela sozinha. A memória de 14 dias já carrega a neve, e no inverno se
  produz pouco. Na regressão simples foi parecido: com a memória, a neve empatou no ano e melhorou só o inverno.
- **Quase zero nos dois lados, ao embaralhar:** vento, chuva, nuvens altas, mês e tipo de contrato.

### 52 nas seis rodadas e 40,1 no ano: é o mesmo modelo?

É. A conta é que muda: 52 é só o consumo, e 40,1 junta os dois lados.

| Erro (kWh por hora) | Seis rodadas | Ano de teste |
|---|---|---|
| Consumo | 52,0 | 51,2 |
| Produção | 19,9 | 29,0 |
| Os dois juntos | 35,9 | 40,1 |
| Linha de base, os dois juntos | 47,4 | 56,1 |

- **A produção erra mais no ano de teste** porque produz mais: de 67 para 112 kWh por unidade e hora, com mais painel e com o verão na conta.

Teste: `scripts/investigacoes/quanto_vale_cada_coluna.py`.

## Hipóteses para testar

| Hipótese | Teste |
|---|---|
| A média dos pontos esconde diferenças dentro do condado | Só a média × média, menor e maior |
| Zerar a radiação negativa melhora a previsão | Versão 1 × versão 2 |
| Pontos do mar próximos ajudam os condados do litoral | Com e sem esses pontos |
| O sol de Harjumaa serve melhor ao condado 12 | Média do país × Harjumaa |
| Quando a potência do grupo salta, esquecer a memória antiga melhora a produção | Memória de 14 dias × só os dias depois do salto, no período de escolha |
| O preço de hoje ajuda a prever amanhã nas casas com contrato Spot | Com e sem o preço de hoje na mesma hora, medindo só esses grupos, no período de escolha |
| A neve só atrapalha a produção abaixo de zero | Coluna de neve × coluna de neve só com temperatura prevista abaixo de 0 °C, no período de escolha |
| Na véspera de feriado, as empresas consomem menos | Com e sem uma coluna de véspera, no período de escolha |
| Com milhares de colunas de passado, a diferença para o 1º lugar some | 66 colunas × centenas, escolhidas pela importância, no período de escolha |

## Fontes externas

- [Autoridade de Concorrência da Estônia: preço de 17/08/2022](https://aastaraamat.konkurentsiamet.ee/en/annual-report-2022-electricity/competition-authority-examined-reasons-high-power-exchange-prices)
- [ERR News: média do dia e horário do pico](https://news.err.ee/1608749038/regulator-no-wrongdoing-in-august-s-4-000-per-mwh-electricity-price)
- [Natural Earth: contorno dos países](https://www.naturalearthdata.com/)
- Feriados: [ERR News (2022)](https://news.err.ee/1608404147/over-half-of-estonia-s-national-holidays-fall-on-weekends-in-2022) e [Office Holidays (2023)](https://www.officeholidays.com/countries/estonia/2023)
- Elering, página "Balance responsibility" (elering.ee/en/balance-responsibility): lida pelo resumo da busca em 16/12; a página não abriu nesse dia.
- 1º lugar (hyd): [texto da solução](https://www.kaggle.com/competitions/predict-energy-behavior-of-prosumers/writeups/hyd-1st-place-solution) e [palestra](https://www.youtube.com/watch?v=_2J7i9erJ7g)
- [Solução do 39º lugar](https://github.com/JiangJiaWei1103/Enefit-39th-Place-Solution) e [placar final da competição](https://www.kaggle.com/competitions/predict-energy-behavior-of-prosumers/leaderboard)
