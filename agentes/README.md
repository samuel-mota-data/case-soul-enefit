# Como a IA foi usada

**Ferramenta:** Claude Code (modelo Claude Opus 5.5), um agente de IA com acesso aos arquivos deste projeto.

**Divisão:** a IA explora, calcula e escreve o código. Eu questiono, confiro e decido.

| Arquivo | O que tem |
|---|---|
| [configuracao.md](configuracao.md) | Onde o agente roda, o que ele acessa e como o resultado dele é conferido |
| [prompts.md](prompts.md) | Os pedidos que guiaram o trabalho e se repetiram em todas as etapas |
| Este arquivo | O registro, dia a dia: o que a IA propôs, o que eu fiz e o resultado |

## 15/12/2026 · Leitura das bases

| Assunto | A IA propôs | O que eu fiz | Resultado |
|---|---|---|---|
| Horas vazias | Tirar | Aceitei | Tirar |
| Preço de 4.000 | Manter | Aceitei | Manter |
| Radiação negativa | Trocar por zero | Notei que é valor previsto, não medido, e preferi não mexer | Manter e testar o zero depois |
| Tempo por condado | Média dos pontos | Questionei: pontos distantes podem ter tempo diferente | Hipótese nova: média, menor e maior |
| Pontos sem condado | Tirar | Perguntei se não haveria painel no mar e pedi certeza | Teste novo; conferiu no mapa o ponto em dúvida |
| Relógio dos preços | Somar 1 hora | Só aceitei depois de entender o motivo e ver a fonte oficial | Somar 1 hora |
| Condado 12 | Média do país | Perguntei se o jeito de calcular a média muda algo e se outro condado se parece com ele | Três médias empatam; nenhum condado é parecido o bastante; média simples |

**Erro da IA no caminho:** a primeira versão do teste dos pontos do mar deu um sinal falso em Läänemaa (0,63 para
um ponto a mais de 100 km). Esse condado produz bem menos por kW que os outros, e a conta não descontava isso.
Corrigido, o ponto próprio passou à frente (0,37 × 0,35).

## 15/12/2026 · Linha de base

| Assunto | A IA propôs | O que eu fiz | Resultado |
|---|---|---|---|
| Que dia copiar | Copiar sempre 7 dias antes | Propus separar o fim de semana, buscar a melhor distância para cada dia e copiar a sexta na segunda, com cuidado para não cair em overfitting | Linha de base nova: último dia conhecido do mesmo tipo. Erro de 69,1 para 62,7 |
| Feriados | Não tinha tratado na linha de base; listou como hipótese | Lembrei dos feriados e sugeri tirar | Feriado é igual a domingo; em vez de tirar, marcar como dia de descanso |

**Palpite errado da IA:** que copiar 2 dias antes seria melhor para a produção solar. Deu quase empate.

## 15/12/2026 · Produção solar

| Assunto | A IA propôs | O que eu fiz | Resultado |
|---|---|---|---|
| Escolher ingredientes | Colocar um por vez e medir | Pedi para separar correlação de causalidade antes | Temperatura era aparência; dia de descanso resistiu |
| Dado para estudar causa | Usou o sol previsto | Corrigi: para causa, só o sol medido | Teste refeito com o medido; a conclusão se manteve |
| Dado para treinar | Sol previsto | Sugeri o medido também na regressão | Testados os dois: quase empate, ficou o previsto |
| Diferença entre estações | Não tinha olhado o rendimento por mês | Perguntei se ela estava sendo considerada | O mesmo sol rende de 4 a 5 vezes menos em dezembro |
| Neve | Suspeitou de neve no painel | Apontei que a neve também vem com sol mais fraco e pedi o teste com o sol medido | Os dois efeitos existem e foram separados |
| Janela da neve | 3 dias | Pedi para testar vários tempos, em horas | 96 horas |
| Memória de 14 dias | Média simples do rendimento recente | Desconfiei que 14 dias fossem demais e que houvesse vazamento | Prova contra vazamento virou teste do projeto; dar mais peso aos dias recentes empatou |

**Erros da IA no caminho:**
- Disse que o tempo medido só servia para entender erros. O que já passou também pode entrar na previsão, como a neve.
- O primeiro teste da neve misturou grupos diferentes e mostrou queda só nas residências. Comparando cada grupo com ele
  mesmo, a queda aparece nos dois.
- Disse que a neve tinha resolvido o inverno. Ela ajudou, mas o modelo ainda perde da linha de base de dezembro a fevereiro.

## 15/12/2026 · Produção solar com LightGBM

| Assunto | A IA propôs | O que eu fiz | Resultado |
|---|---|---|---|
| Períodos do ano | Mostrou o inverno como dezembro a fevereiro | Recusei o calendário; pedi horas de luz e clusterização, com grupos separados | O período frio vai de novembro a abril; modelos separados ganharam por pouco |
| Valor da análise | LightGBM com os ingredientes escolhidos | Questionei se os dados crus não dariam o mesmo resultado | Testado: crus erram 55,3; com os ingredientes, 31,4 |
| Tipos de produtor | Só empresa e residência | Pedi para agrupar pela produção e ver se a neve muda com o tamanho | Três tipos; 11 das 37 empresas se comportam como residência |

## 15/12/2026 · Consumo e comparação externa

| Assunto | A IA propôs | O que eu fiz | Resultado |
|---|---|---|---|
| Dia útil e descanso | Um modelo só, com a coluna de descanso | Pedi para comparar com dois modelos separados | Empate; ficou um modelo só |
| Preço da luz | Deixar de fora, por ser quase só aparência | Aprovei | Conferido depois: muda o erro em 0,2 |
| Melhorar o resultado | Pesquisar o que os primeiros colocados fizeram | Recusei: quis testar as minhas ideias | Pesquisa parada. Um resumo do 1º lugar chegou a aparecer e não foi usado |
| Preço do gás | Não tinha lido a base | Perguntei se ela importa para o consumo | Testado: piora o erro; ficou de fora |
| Uso ao vivo | Só media o erro no ano de teste | Pedi que funcione com dados novos, meça o erro e dê o grau de confiança | Lista fixa de feriados corrigida; faixa de confiança; simulação dia a dia |
| Grupos no consumo | Só tinha testado os grupos na produção solar | Pedi para testar no consumo das empresas | Ganho de só 1%; o teste mostrou um grupo com 20% do erro das empresas |
| Referência externa | Comparar só com a linha de base | Pedi para comparar com as soluções do Kaggle | Nos mesmos meses, 12% a mais de erro que o 39º lugar |

## 16/12/2026 · Estrutura do case

| Assunto | A IA propôs | O que eu fiz | Resultado |
|---|---|---|---|
| Desbalanço | Citou o pagamento pelo desbalanço sem dizer se ele estava na base | Perguntei se está no preço da energia e se muda a previsão | Não está e não muda; ficou registrado como limite |
| Tempo medido | Desconfiou do relógio e quis provar antes de corrigir | Pedi para seguir para as bases que ainda não tinham leitura própria | 1 hora de atraso só no inverno. Corrigido, o erro do modelo fica igual (30,44 e 30,45) |
| Clientes | Palpitou que o cadastro atrasado custava caro | Pedi para seguir para as bases que ainda não tinham leitura própria | Palpite da IA caiu em parte: só afeta o consumo, e 96% do erro vem de dias quase sem mudança |
| Grupos | Tratava empresa e casa pelo rótulo na explicação | Lembrei que há empresa que não para na folga e casa que age como empresa | Empresa: confirmado em 2 de 38 grupos. Casa: não aparece em nenhum dos 31, porque o grupo soma muitas casas |
| Outlier de preço | Mantinha o pico só por ser real | Perguntei por que não tirar um valor tão grande | Nas casas com contrato Spot o consumo caiu 44%; nas de Fixo, 11%. O preço mexe com elas |
| Nomes | Chamava de "grupo" as 69 linhas da base | Pedi que grupo fosse o jeito de consumir | As 69 viraram "unidades de previsão" |
| Outlier de preço | Explicou pelo risco, e não convenceu | Insisti: por que não excluir algo que não se repete? | O estranho está no preço, não no consumo do dia. O dia fica e o preço não guia a previsão |
| Que dia copiar | Usava o último dia do mesmo tipo para todos | Propus que cada jeito de consumir, e o Sol, copiem dias diferentes | Confirmado nas casas e no Sol; fraco nas empresas que não param. No total, 1,2%, ainda sem certeza |
| Linha de base oficial | Mostrou que a linha de base antiga era fraca e deixou a troca em aberto | Decidi: por perfil | Linha de base de 62,7 para 56,1. O ganho do modelo cai de 33% para 25%, numa comparação mais justa |
| Produção à meia-noite | Anotou como dúvida | Propus que fosse a luz fraca da noite | Testado: de junho para dezembro cai pouco, então a luz não explica sozinha. Quatro unidades de empresas fazem 70% |
| Um dia de exemplo | Mostrou o dia de uma unidade só, sem avisar, e concluiu a partir dele | Percebi e perguntei se era média, mediana ou uma unidade escolhida | O exemplo passou a ter aviso, e a conclusão foi testada nas 69 unidades |
| Casa e empresa | Ia olhar a semana e o ano de todas juntas | Pedi para separar antes, já supondo que agem diferente no descanso | Confirmado nas 69: casa sobe, empresa cai |

## 17/12/2026 · Rede neural e o 1º lugar

| Assunto | A IA propôs | O que eu fiz | Resultado |
|---|---|---|---|
| Rede neural | Parar nas árvores | Senti falta de um modelo com backpropagation para baixar mais o erro | Rede GRU junto com as árvores: de 42,0 para 40,1 no ano de teste |
| 1º lugar do Kaggle | Não tinha estudado, porque em 15/12 eu tinha pedido para testar antes as minhas ideias | Com o caminho próprio fechado, pedi para entender a técnica e os parâmetros do vencedor, sem trocar o que já estava feito | Cada ideia testada uma por vez nos nossos dados, com a fonte citada |
| Pico de 4.000 € | Explicava só que o preço era real | Dei o motivo que faltava: em milhares de horas, um valor quase não muda a média, e pode ser um sinal | Medido: a média vai de 157,06 para 156,81. Fica |
| Validação | Seis rodadas, de dezembro a maio | Questionei: pela sazonalidade, setembro deveria ser comparado com setembro | Medido: sem a mesma época no treino, o erro sobe 3%. As rodadas ficam, com o limite declarado |
| Escolha do modelo | Começou direto no LightGBM e comparou só no fim | Pedi uma corrida com todos os modelos na largada, e só depois cortar colunas | Sete famílias: o LightGBM confirma. Sete colunas fazem o mesmo que 13 e 9 |
| Modelo em uso | Mantinha o LightGBM sozinho, por ser simples e rápido | Decidi: a previsão sai uma vez por dia, e treinar 25 minutos por mês não é custo. Fica a mistura que menos erra | LightGBM + GRU no código, no painel e no Docker |
| Tamanho da rede | Usava 64 neurônios, sem teste | Perguntei quantos neurônios e por quê | Testados 32, 64 e 128: com o LightGBM, 64 empata com 128 em um terço do tempo |
| Rodar fora da máquina | Propôs treino, previsão e painel num `docker compose up` | Pedi para conferir antes o que o enunciado espera da entrega | Painel em http://localhost:8000, com o ano de teste dia a dia |
| Previsão do tempo | Tinha medido só o sol na regressão da produção (o erro caía 3%) | Levantei a hipótese de que a previsão do tempo é a maior fonte de incerteza, e pedi para ver quanto o modelo acertaria com ela perfeita | Medido nos dois lados: 3% do erro no ano, 43% no pior dia. A IA também achou um erro na própria conta do sol do pior dia (40% virou 27% no dia e 41% das 10h às 13h) |

**Erro da IA:** em 15/12 ela concluiu que o preço era "quase só aparência" olhando só as empresas. O teste já mostrava as casas Spot
reagindo, e ela não escreveu isso. Só apareceu com a minha pergunta sobre o outlier.

**Outro erro da IA, pego por ela antes de entregar:** a primeira versão dizia que separar os jeitos de consumir baixava o erro. Ao sortear
as semanas, o ganho de 1,2% pode ser sorte. O texto foi corrigido.

## 19/12/2026 · Fora da máquina

| Assunto | A IA propôs | O que eu fiz | Resultado |
|---|---|---|---|
| Onde rodar | Docker na máquina de quem avalia, ou um servidor | Escolhi o servidor, para não depender do meu computador ligado | Painel em https://enefit.simia.digital |
| Treinar no servidor | Levar o modelo pronto, porque o servidor tem outros sites | Aceitei | O painel abre em 71 s, com 1 núcleo |
| Faixa de confiança | Deixou em 77,6%, com as duas saídas escritas como "ainda não testadas" | Não aceitei: se a meta é 80%, é só alargar a faixa até chegar nela | Escolhido nas seis rodadas, 81,5% no ano de teste |
| Dias seguidos de erro | Mostrava o alarme de dezembro sem explicar | Pedi para estudar o que houve nesses dias antes de apresentar | Em dezembro, a linha de base é que estava melhor que o normal. O erro sério era a volta das festas, em janeiro |
| Corrigir o erro repetido | Só acendia o alarme | Pedi uma correção: dois dias depois, o erro já é conhecido, e dá para usar outro número até o modelo voltar a acertar | Só nas empresas, pela metade: erro de 4,9 para 3,0 na volta das festas, e de 2,83 para 2,76 no ano |
| Festas de fim de ano | Corrigir só depois do erro | Perguntei por que não avisar antes: a empresa para nas festas, e a data é conhecida | O desconto de 2021 serviu para 2022: de 23/12 a 9/1, erro de 4,1 para 1,9. Entrou |
| Trocar pela linha de base | Não tinha testado | Minha hipótese: depois de dois dias de erro, usar a linha de base até o modelo voltar a acertar, sem espiar os dias seguintes | Piora: 4,9 para 5,4 na volta das festas, e 2,83 para 3,08 no ano. Não entrou |

**Erro da IA:** trocou o nome de uma coluna e quebrou a previsão do dia. Os testes não pegaram; ela achou ao rodar o comando.
