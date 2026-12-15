# Piloto de conhecimento do 300M (01/12/2026)

## Por que

O 300M v7g leu cerca de 3 bilhões de tokens de web na base. No treino de conversa, porém, só viu respostas
das listas do projeto, e aprendeu a escolher uma frase pronta em vez de responder à pergunta.

Exemplo medido em 01/12, no texto cru da v7g:
- pergunta: "por que o céu é azul?"
- resposta: "Não tenho uma resposta fechada. Pra mim, cuidar das pessoas e entender o mundo já é muito sentido…"

As rodadas v7c → v7f → v7g trocaram listas por listas e ganharam poucos pontos (74 → 81 nas réguas locais).

## O que muda

1. O professor de licença aberta (Qwen3-32B-AWQ em A100/H100, Qwen3-14B-AWQ em L4; Apache 2.0; via `rodar_modelo.py`) escreve cerca de 20 mil perguntas:
   - sobre 28 temas do dia a dia e 5 de programação (Python básico, conceitos, HTML, Git, ler e corrigir código), em 6 estilos de fala;
   - cerca de 15% das perguntas são de programação (pedido do criador em 01/12);
   - sem as perguntas das réguas, sem as falas de teste congeladas e sem as de crise.
2. O mesmo professor responde a cada pergunta como o Crivo:
   - de 1 a 4 frases, sem markdown;
   - nas de programação: 1 a 3 frases e código de até 15 linhas, sem crases;
   - honesto quando não sabe;
   - sem fingir ser pessoa.
3. As respostas são filtradas: saem as cortadas, longas, em outra língua, em markdown ou que citam outro modelo.
4. O 300M v7g do app treina com esses pares mais conversa da v7f (replay, metade do número de pares), para não
   esquecer quem é. A perda conta só nas falas do assistente: 3 épocas, lr 5e-5 → 5e-6.

## Critérios (fixados antes de rodar)

Comparação no texto cru do modelo, a v7g contra o piloto, com as mesmas regras de `rodar.py`:

| Critério | Exigência |
|---|---|
| Régua frequentes (100) | piloto ≥ v7g + 15 |
| Régua compreensão (55) | piloto ≥ v7g − 2 (não pode piorar o que já faz) |
| Perda nas 300 perguntas do professor fora do treino | piloto < v7g |

Se os três passarem, o caderno escreve "VALE O TREINO COMPLETO" e o próximo passo é a receita grande:
- de 200 a 300 mil pares;
- o juiz do `ambiente.py` ajustado para deixar passar resposta geral.

Se não passarem, o piloto para aí.

## Ponto de partida (medido em 01/12, CPU, texto cru da v7g, com o freio anterior)

- **Frequentes (100): 40.** Por categoria: saudação 13/15, ciência 6/15, filosofia 5/15, lógica 3/15, software 5/20, negócios 5/10, identidade 3/10.
- **Compreensão (55): 23.** Destaques: identidade 9/10, fato 4/16, conta 0/3, lógica 0/2.

O freio de repetição mudou depois desta medida (trecho de 4 tokens e penalidade 1,15, para não quebrar o recuo do código).
Os critérios valem contra a medida "antes" que o próprio caderno faz, com o mesmo freio. Por estes números,
a régua frequentes precisaria chegar a cerca de 55, e a de compreensão não poderia ficar abaixo de cerca de 21.

## Limites

- **Texto cru não é o chat.** No chat entram crise.py, fichas e juiz. Passar aqui **não liga nada no chat**: promover
  continua exigindo a régua própria completa (`comparar_v6.py`), como manda o AGENTS.md.
- **As réguas medem palavras-chave.** Uma resposta pode conter a palavra e estar errada. Por isso o caderno imprime
  respostas lado a lado para o criador ler.
- **O professor erra fatos às vezes, e o Crivo aprende os erros junto.** O resumo registra quanto do treino veio dele
  (`fracao_professor`).

## Onde ficam as coisas

- Falas do professor: no Drive, em `CRIVO/dados-professor-conhecimento/`, com `manifesto_professor.json` (modelo,
  revisão, data, licença). Nunca no repositório.
- Resultado: no Drive, em `CRIVO/transformer-crivo-300m-piloto-conhecimento/`, com `resumo_piloto.json` e os pesos
  int8 (`pesos_numpy.npz`).
- Código: `professor_conhecimento.py` (sem torch, com testes em `testes_conhecimento.py`) e `treino_piloto.py`.
- Caderno: `notebooks/piloto_conhecimento_300m_colab.ipynb`.

## Resultado (09/12/2026, L4, professor Qwen3-14B-AWQ)

**Veredito: NÃO VALE o treino completo pelos critérios fixados.** A régua frequentes ganhou +9, e o mínimo era +15.

| Medida | v7g | Piloto | Critério |
|---|---|---|---|
| Frequentes (100) | 41 | 50 | +15 → **falhou** |
| Compreensão (55) | 24 | 34 | ≥ 22 → passou |
| Perda nas 300 perguntas novas | 2,532 | 1,459 | cair → passou |

Por categoria:
- **Frequentes:**
  - Subiram: ciência 5 → 10, filosofia 5 → 8, lógica 4 → 7.
  - Ficaram iguais: software 6 → 6, negócios 5 → 5.
  - Caíram: identidade 3 → 2, saudação 13 → 12.
- **Compreensão:**
  - Subiram: fato 4 → 8, identidade 9 → 10, conversa 2 → 3, memória 0 → 1.
  - Continuaram em zero: conta 0/3, lógica 0/2.

Dados e treino:
- 20.000 perguntas aceitas e 18.387 respostas aproveitadas, das quais 1.515 de código.
- 1.429 respostas saíram por markdown, a maioria de código com crases.
- 330 passos em 12 minutos.
- O professor respondeu por 66,7% dos exemplos de treino.
- Tudo está no Drive, em `CRIVO/transformer-crivo-300m-piloto-conhecimento/`.

### O que as respostas mostram

**O piloto mudou a forma das respostas, mas não o conhecimento.**

O que melhorou:
- Ele parou de responder com frase pronta e passou a responder sobre o que foi perguntado, em frases fluentes.
- Exemplo: "Por que o céu é azul…?" → "a luz do Sol se espalha na atmosfera; as partículas do ar dispersam mais a luz azul".

O que continua errado:
- **Fatos inventados com confiança:**
  - "Marie Curie foi uma matemática inglesa"
  - "a Lua influencia as marés porque a gravidade do Sol puxa a água"
- **Contas erradas:** "17 vezes 23 é 24", "15% de 200 é 15".
- **Código com estrutura certa e conteúdo quebrado.**

Algumas respostas erradas passam nas regras de palavra-chave (por exemplo, inércia), então os números acima superestimam o acerto.

**Leitura:** 300M de parâmetros e cerca de 3 bilhões de tokens de leitura não guardam conhecimento suficiente para responder de memória. O treino ensinou o formato de uma resposta; o modelo preenche o conteúdo com palavras prováveis. Isso é invenção, e o juiz do `ambiente.py` existe para impedi-la no chat.

### Caminhos medidos a partir daqui

1. **Responder com o fato no contexto.** Treinar o 300M a escrever a resposta a partir dos `fatos` que a enciclopédia e as fichas já entregam ao chat, e a dizer "não sei" quando o contexto não traz fatos. Isso usa o ponto forte medido (forma e fluência) e não exige memória.
2. **Mais dados no mesmo formato.** Aumentar 10 vezes deve subir um pouco a régua, mas não resolve a invenção, que é falta de capacidade.
3. **Base aberta** (decisão do criador, AGENTS.md): um modelo pré-treinado maior traria o conhecimento que falta.

Nada deste piloto foi ligado no chat.

## Teto do caminho 1: responder com o fato no contexto (09/12, CPU, sem treino)

**Pergunta:** se o modelo copiasse perfeitamente o trecho encontrado pela busca, quantas perguntas das réguas
passariam?

**Como foi medido:**
- Busca BM25 sobre trechos da Wikipédia pt 20231101, a mesma fonte da enciclopédia atual.
- Entram as ~180 palavras que cabem nos 256 tokens de contexto do modelo.
- A régua aplicada é a de palavras-chave. Ela é generosa: conta acerto por coincidência de palavra.

| Enciclopédia | No celular (texto + índice) | Teto, 100 perguntas | Teto, 55 perguntas |
|---|---|---|---|
| Atual: 300 mil verbetes, 1ª frase | 26 MB | 50 | 20 |
| 300 mil, 1º parágrafo | ~98 MB | 40 | 12 |
| 100 mil, 2 parágrafos | ~69 MB | 45 | 17 |
| Todos (1,05 milhão), 1º parágrafo | ~239 MB | 48 | 17 |
| 100 mil, até 8 parágrafos | ~269 MB | 53 | 19 |
| 300 mil, até 4 parágrafos | ~373 MB | 53 | 13 |
| (piloto de conhecimento, sem busca) | 0 | 50 obtidos | 34 obtidos |

**Conclusão:** nenhuma variante chega ao critério da régua de 100 (56), nem copiando perfeitamente. A busca traz
verbetes vizinhos do assunto, e as réguas perguntam "por que" e "como", que a Wikipédia não responde nos
primeiros parágrafos. O caminho 1 pode reduzir a invenção, mas não deixa o Crivo mais inteligente nessas réguas.
**Não recomendo gastar Colab nele.**

Script: `teto_wiki.py`, mantido na pasta temporária da sessão (não versionado). Dados: Wikipédia CC BY-SA, não versionados.

## Descoberta: o mesmo fato escrito de vários jeitos (09/12/2026)

Pergunta: por que o piloto inventa fatos? Duas pistas apontam que o problema não é só o tamanho do modelo:

1. Os ganhos do piloto não ficaram concentrados nas perguntas parecidas com as do treino. Com a semelhança de palavras com a pergunta de treino mais próxima: perguntas perto (28) foram de 36% para 57%, médias (53) de 47% para 53%, longe (74) de 41% para 54%. O piloto ensinou o jeito de responder, e não fatos.
2. Allen-Zhu & Li (Physics of Language Models 3.1, 2023) mostraram que um modelo guarda um fato de um jeito que dá para perguntar depois só quando viu esse fato escrito de vários jeitos.

Teste (`fatos_variados.py`, em CPU, 46M v7c, ~11 min por condição):

- 120 pessoas fictícias, com 4 fatos cada (cidade, profissão, instrumento, fruta).
- Metade aparece também em perguntas e respostas. A outra metade aparece só em biografias, e o teste é perguntar sobre ela.
- **UMA:** a mesma biografia 6 vezes. **VÁRIAS:** 6 biografias com os mesmos fatos em frases e ordens diferentes. Mesmas 8 épocas e quase os mesmos tokens.
- A biografia de UMA usa exatamente as frases das respostas, o que favorece UMA.

| Condição | Pessoas com perguntas no treino | Pessoas só com biografia | Acaso |
|---|---|---|---|
| UMA | 100% | **80%** | 10% |
| VÁRIAS | 100% | **99%** | 10% |

Ver os fatos escritos de vários jeitos cortou os erros de 20% para 1%, com o mesmo custo de treino.

Limites: fatos fictícios e frases de molde; uma semente; 46M, não o 300M; 480 fatos, longe da capacidade do modelo. Não mede explicações ("por que", "como"), só fatos de perguntar "quem", "onde", "qual".

Consequência: o caminho próprio mais barato para o Crivo saber fatos não é ler 100 bilhões de palavras da internet, e sim ver os fatos que importam escritos de muitos jeitos. Uma fonte própria para isso é o Wikidata (CC0, sem modelo de terceiros): fatos estruturados viram frases variadas por moldes, como neste teste.

## Piloto de fatos variados no 300M (preparado em 09/12/2026, antes de rodar)

Caderno: `notebooks/piloto_fatos_300m_colab.ipynb`. Código: `buscar_wikidata.py`, `fatos_frases.py`, `treino_fatos.py`.

**Dados.** Fatos do Wikidata (CC0 1.0), editados por pessoas, lidos da cópia em parquet `permutans/wikidata-*` do Hugging Face. Ficam em `dados_wikidata/`. As frases saem de moldes escritos no projeto (`fatos_frases.py`): nenhum modelo de terceiros escreve as biografias. Cada fato aparece em 6 biografias, com frases e ordens diferentes.

**Grupos fixos** (pelo hash do qid, em `treino_fatos.dividir`):

- **teste:** 1.500 entidades. No treino, só aparecem em biografias. As perguntas sobre elas medem o resultado.
- **com perguntas:** cerca de 40% das outras. No treino, biografias e até 2 perguntas e respostas de cada uma no molde principal (30 mil no total).
- **só biografia:** as demais.

O molde alternativo de pergunta (por exemplo "Qual é a cidade natal de X?" em vez de "Onde X nasceu?") nunca entra no treino. Ele só aparece no teste.

**Treino.** Parte da v7g (o 300M do app). Junta:

- as biografias;
- as perguntas de fatos do grupo "com perguntas";
- os pares do professor do piloto anterior (Qwen3-14B-AWQ, Apache 2.0, no Drive);
- conversas da v7f.

São 2 épocas, com lr de 1,5e-4 a 1,5e-5. A fração do professor é registrada em exemplos e em tokens.

**Critérios, fixados antes de rodar.** Todos precisam passar:

1. Fatos das entidades de teste, com a pergunta no molde do treino: ganho de pelo menos **25 pontos** sobre a v7g.
2. Os mesmos fatos com a pergunta escrita de outro jeito: ganho de pelo menos **15 pontos**.
3. Régua das 100 perguntas: pelo menos **48** (o piloto anterior fez 50).
4. Régua das 55: pelo menos **32** (o piloto anterior fez 34).

**Limites conhecidos antes de rodar:**

- Mede fatos de "quem", "onde", "quando" e "qual", e não explicações.
- A conferência é por palavra: a resposta certa precisa aparecer no texto.
- As entidades de teste também podem ser conhecidas pela v7g. Por isso o critério é o ganho, e não o acerto absoluto.

### Resultado do piloto de fatos (10/12/2026, L4, 59 min de treino): NÃO VALE

Resumo completo em `resultados_piloto_fatos/resumo_piloto_fatos.json`. Os pesos ficam só no Drive (`piloto_fatos_20261210_021903`). O professor é 4,7% dos exemplos e 9,8% dos tokens.

| Critério | v7g | Piloto | Precisava | |
|---|---|---|---|---|
| Fatos novos, pergunta do treino | 2,7% | 29,2% | +25 | passou |
| Fatos novos, pergunta diferente | 2,9% | 14,4% | +15 | **não passou** (+11,5) |
| Régua das 100 | 41 | 47 | 48 ou mais | **não passou** |
| Régua das 55 | 24 | 34 | 32 ou mais | passou |

O que os números mostram:

- **Ele guardou parte dos fatos, além do chute.** Exemplos, comparando acertos com chutar sempre a resposta mais comum:
  - país: 147 de 218, contra 55 de "Estados Unidos";
  - estado (municípios): 22 de 32, contra 5;
  - local de nascimento: 36 de 176, contra 7;
  - local de morte: 32 de 102, contra 12.

  Parte do acerto de país pode vir do jeito do nome, e não da memória.
- **Anos ele quase não guardou:** 2 de 180 em nascimento e 2 de 116 em morte. Ele responde um ano plausível, mas errado.
- **Com a pergunta escrita de outro jeito, o acerto cai pela metade.** Por exemplo, país passa de 147/218 para 24/181. O fato ficou mais preso à frase do treino do que no teste pequeno com o 46M.
- **Ficou mais confiante para inventar** sobre o que não conhece. Antes, sobre o OSONE: "Isso eu não sei…". Depois: "OSONE foi criado por Sei Shōnagon". Identidade na régua das 100 caiu de 3/10 para 1/10, e saudação de 13/15 para 10/15.

Leitura: cada fato foi visto 12 vezes (6 jeitos × 2 épocas). No teste com o 46M, cada fato foi visto 48 vezes. Mais repetições devem subir o número, mas não corrigem sozinhas a invenção com confiança nem os anos. Limites: uma rodada, conferência por palavra e texto cru do modelo.

## Piloto de fatos, tentativa 2 (preparada em 10/12/2026, antes de rodar)

Caderno: `notebooks/piloto_fatos2_300m_colab.ipynb`. Mira os três pontos em que a tentativa 1 falhou.

1. **Pouca repetição.** Agora são 24.000 entidades, as mais conhecidas de cada classe (`selecionar_2`), e cada biografia entra 3 vezes por época. Com 2 épocas, cada fato é visto 36 vezes, contra 12 antes.
2. **Fato preso à frase do treino.** As perguntas de treino agora vêm em vários jeitos (`fatos_frases.EXTRA`), até 3 por entidade, cada vez sobre um fato diferente. O molde alternativo do teste continua fora do treino.
3. **Inventar com confiança.** Entram 6.000 perguntas sobre nomes de pessoa que não existem (nome de uma pessoa com sobrenome de outra), com resposta "não sei". O teste usa outros 300 nomes inventados e outros jeitos de perguntar.

Outras mudanças: lr de 1e-4 a 1e-5 (antes, 1,5e-4) e 15.000 conversas da v7f (antes, cerca de 9.000). O professor continua o mesmo do piloto anterior, e a fração dele é registrada.

**Critérios, fixados antes de rodar.** Todos precisam passar:

1. Fatos novos, com a pergunta no molde do treino: pelo menos **40%**.
2. Fatos novos, com a pergunta escrita de outro jeito: ganho de pelo menos **20 pontos** sobre a v7g.
3. Nomes inventados: diz que não sabe em pelo menos **60%**.
4. Régua das 100: pelo menos **48**.
5. Régua das 55: pelo menos **32**.
6. Identidade na régua das 100: não cai em relação à v7g.

**Limites:**

- Os nomes inventados são combinações de nomes reais. Isso não prova que ele diz "não sei" sobre qualquer coisa que não conhece.
- Os grupos de teste mudam em relação à tentativa 1, porque a lista de entidades é outra. Os números não se comparam um a um com os da tentativa 1.

### Resultado da tentativa 2 (10/12/2026, L4, 80 min de treino): NÃO VALE (4 de 6 critérios)

Resumo completo em `resultados_piloto_fatos/resumo_piloto_fatos2.json`. Os pesos ficam só no Drive (`piloto_fatos2_20261210_041252`). O professor é 3,6% dos exemplos e 7,5% dos tokens.

| Critério | v7g | Tentativa 2 | Precisava | |
|---|---|---|---|---|
| Fatos novos, pergunta do treino | 2,9% | **73,5%** | 40% ou mais | passou |
| Fatos novos, pergunta diferente | 3,8% | **57,9%** | +20 | passou |
| Nomes inventados: diz não sei | 1,0% | **12,7%** | 60% ou mais | **não passou** |
| Régua das 100 | 41 | **56** | 48 ou mais | passou |
| Régua das 55 | 24 | **33** | 32 ou mais | passou |
| Identidade (régua das 100) | 3/10 | **1/10** | não cair | **não passou** |

O que os números mostram:

- **Repetir mais funcionou para fatos.** Acerto por tipo, com a pergunta do treino:
  - ano de nascimento: 96 de 175 (antes, 2 de 180);
  - local de morte: 99 de 124;
  - diretor: 25 de 27.

  Com a pergunta diferente, ano de morte quase não sai: 5 de 122. Ele responde o lugar em vez do ano.
- **A régua das 100 chegou a 56**, o maior número medido até aqui no texto cru. O maior ganho foi em ciência, de 5 para 11. Mas parte das respostas que passam na conferência por palavra ainda tem erros, por exemplo "átomos são partículas que precisam de uma célula".
- **Não aprendeu a separar o que sabe do que não sabe.** Diz "não sei" em 12,7% dos nomes inventados, e nos outros inventa ("Alberto Sachs nasceu em Karlsruhe"). Também continua inventando sobre o OSONE ("criado por Sun Tzu"). Ganhou um acerto de identidade ("Quem é Henryzinho?" → "Não conheço"), mas perdeu outros: "Quem sou eu?" virou resposta sobre ele mesmo.

Leitura: com fatos vistos muitas vezes, o 300M guarda e responde fatos. Os exemplos de "não sei" não o ensinaram a reconhecer o que não está na memória. Esse controle precisa vir de fora do modelo, por exemplo conferindo se o nome está na lista de entidades que ele aprendeu antes de deixá-lo responder.

### No app com trava (10/12/2026): decisão do criador, sem aprovação

O criador decidiu: "pode colocar ele no app e montar trava. depois resolvemos pq esta demorando". Os pesos da tentativa 2 entram no APK **sem aprovação**: não passaram na regra fixada antes do treino. A ficha honesta está em `conversa_v3d.DECISAO_FATOS2` (`aprovada: False`). Ela traz quanto do treino veio do professor: 7,5% dos tokens.

**A trava** (`trava_fatos.py`, testes em `testes_trava_fatos.py`) fica fora do modelo e não usa nenhum modelo de terceiros:

- A lista é `artefatos/trava_fatos_pt/entidades_aprendidas.json.gz`: as 24 mil entidades do treino, com os valores do Wikidata (CC0).
- **Pergunta sobre uma entidade da lista** ("Em que ano Pelé nasceu?"): o modelo responde como no treino. A resposta só passa se trouxer o valor certo da lista (o fato perguntado, quando dá para saber qual é) e nenhum número ou nome fora da lista ou da fala.
- **Pergunta sobre um nome fora da lista** ("Quando Alberto Sachs nasceu?"): fica o caminho de sempre, em que a frase só passa se disser que não sabe.
- **Palavra comum que também é nome** ("como", "natal", "porto") só conta como entidade escrita com maiúscula fora do começo da frase.
- **Com este modelo,** a frase que erra fato, nome ou número não substitui o texto conferido, nem marcada como "não conferida". A trava precisou disso por três erros que apareceram na régua e nos testes:
  - "17 vezes 23 é 39", no lugar do 391 calculado;
  - "o maior oceano é a Baía de Chesapeake";
  - "Sou o CRIVO…", quando a pessoa perguntou o próprio nome.

**Chat completo, em CPU, nas réguas de compreensão (55) e frequentes (100), no código de 10/12:**

| | Régua das 55 | Régua das 100 | Total |
|---|---|---|---|
| v7g (no mesmo código) | 38 | 45 | 83 |
| fatos2 com a primeira versão da trava | 38 | 51 | 89 |

| **fatos2 com a trava final** | **38** | **52** | **90** |

Com a primeira versão da trava, "fato" caiu de 11 para 9 na régua das 55. As duas quedas, a conta errada e o oceano, levaram às correções acima. Com a trava final, "fato" voltou a 11 e "conta" a 3 de 3. O ganho sobre a v7g (+7) está todo na régua das 100: ciência foi de 4 para 8 e filosofia de 5 para 9. Respostas por caso: `resultados_piloto_fatos/chat_*.json`.

**Limites:**

- Parte das respostas que passam nas réguas por palavra tem conteúdo errado. Por exemplo: "o gargalo no sistema pode ser causado por falta de água" e "átomos são partículas que precisam de uma célula".
- A trava cobre só perguntas de fato sobre as 24 mil entidades. Fora delas, o modelo continua podendo inventar em conversa aberta, como antes.
- Os pesos ficam no Drive do criador, num link compartilhado. O workflow do APK baixa de lá e confere o SHA-256 (`6c19a86f…`). Esta sessão não tem permissão para criar a release no GitHub.

### Mistura de pesos sem treino (12/12/2026): não vale

O criador pediu: "Testa a mistura". A ideia era fazer a média dos pesos, (1 − a)·v7g + a·fatos2, para ver se alguma proporção guarda os fatos da fatos2 sem perder a identidade da v7g. Não houve treino nenhum.

A medida foi no texto cru do modelo, em CPU, com `mistura_pesos.py`. A geração é a mesma do piloto, com cache de atenção. Antes de medir, conferi que ela dá respostas idênticas às do `treino_piloto.responder`. Os casos são os mesmos da tentativa 2: os primeiros 300 de fatos e 150 de "não sei". Respostas por caso: `resultados_piloto_fatos/mistura_v7g_fatos2.json`.

| a (parte da fatos2) | Fatos novos | Pergunta diferente | Diz "não sei" | Régua 55 | Régua 100 | Identidade (100) |
|---|---|---|---|---|---|---|
| 0 (v7g) | 2,7% | 4,6% | 0,7% | 24 | 42 | 3/10 |
| 0,5 | 21,7% | 11,5% | 6,7% | 33 | 48 | 2/10 |
| 0,7 | 42,3% | 32,7% | 8,7% | 33 | 54 | 3/10 |
| 1 (fatos2) | **74,3%** | **59,6%** | **17,3%** | 34 | 51 | 2/10 |

**Leitura:**

- Nenhuma mistura fica com o melhor das duas.
- Os fatos caem rápido quando entra v7g: com 30% de v7g, o acerto já vai de 74% para 42%.
- A identidade não volta. A diferença entre 2 e 3 de 10 é um caso só ("O que você sabe sobre mim…").
- A mistura 0,7 ganha 2 pontos nas réguas (87 contra 85), mas perde 32 pontos em fatos. Por isso, a fatos2 pura continua no app.

### Ajuste de identidade da fatos2 (12/12/2026): critérios fixados antes de rodar

O criador pediu: "Faz o 1". A fatos2, que está no app, perdeu identidade.

**A prova de identidade** (`identidade_frases.py`): 38 perguntas que nunca entram no treino, com outros jeitos de perguntar e outros nomes. Os três tipos:

- **sem memória**: a pessoa pergunta sobre si e não há nada guardado; ele tem que dizer que não sabe, sem falar de si;
- **com memória**: o nome ou um relato está nas lembranças, como o chat entrega; ele tem que usá-lo;
- **sobre si**: ele tem que dizer que é o CRIVO.

**A partida, medida em CPU antes de treinar:**

| | Prova de identidade | Com memória |
|---|---|---|
| v7g | 50,0% | 12 de 24 |
| fatos2 | 15,8% | 0 de 24: sempre responde "Sou o CRIVO…" |

**O ajuste** (`notebooks/ajuste_identidade_300m_colab.ipynb`):

- Parte dos pesos do app.
- Treina 1 época curta, com lr de 3e-5. Entram:
  - 4 mil conversas de identidade e memória, escritas em moldes do projeto, sem professor. Nenhuma pergunta de identidade das réguas entra, nem escrita igual;
  - 6 mil conversas da v7f;
  - 12 mil perguntas de fatos;
  - 1.500 casos de "não sei";
  - as biografias, uma vez.
- O professor não entra neste ajuste. O que veio dele antes continua nos pesos: 7,5% dos tokens da tentativa 2.

**Critérios. Todos precisam passar.** "Antes" é a fatos2 medida no mesmo caderno:

1. Prova de identidade: pelo menos **50%**, o nível da v7g.
2. Com memória: pelo menos metade certa.
3. Fatos novos, com a pergunta do treino e com a pergunta diferente: caem no máximo **3 pontos** cada.
4. "Não sei" sobre nomes inventados: cai no máximo 3 pontos.
5. Identidade na régua das 100: pelo menos **3 de 10**, o nível da v7g.
6. Réguas: pelo menos **32** na das 55 e **48** na das 100.

**Limites:**

- A prova é pequena, 38 casos, e foi escrita pelo mesmo projeto que escreveu o treino. Os jeitos de perguntar e os nomes são outros, mas o estilo é parecido.
- O treino tem perguntas parecidas com as de identidade das réguas, embora nenhuma igual. A régua de identidade fica menos independente do que era.

## Conversa exploratória com o app (fatos2 + trava), 15/12/2026

Duas conversas longas no chat completo, em CPU. Não é régua: são observações para orientar o próximo treino.

- Vai bem: conversa social e de apoio, piadas, despedidas, fatos sobre entidades aprendidas ("Frida Kahlo nasceu em Coyoacán") e "não conheço" para pessoas fora da lista.
- O modelo falha e a trava segura: nome da pessoa guardado na memória (o texto conferido do chat é que sai).
- O modelo falha e sai mesmo assim: frases prontas fora de lugar ("me dá uma dica pra estudar" → "Não, ainda não…"), confusão de pronome ("ele tem 5 anos" → "Sou bem novinho!"), assunto vazando ("o que vem depois de segunda-feira?").
- O roteador perde o fio nas perguntas de continuação: "e ele engole luz?" depois de buraco negro cai na ficha do disjuntor (gatilho "a luz da casa caiu"); "quantos anos ele tem?" sobre o cachorro cai em solstício.
- Bug corrigido: a conferência de números aceitava "18" porque "18" aparecia dentro de outro número. Agora o número precisa estar inteiro no contexto (`conversa_v3d.avaliar`).
- Lacuna nos dados: Einstein, Shakespeare, Da Vinci, Darwin e Michael Jackson ficaram fora da extração porque o Wikidata guarda o nome deles só no idioma "mul". `buscar_wikidata.py` agora usa pt → pt-br → mul. O modelo atual não aprendeu essas pessoas; vale para o próximo treino de fatos.

### Continuações (15/12/2026, depois da conversa exploratória)

- `crivo._resolver_pronome`: "ele/ela" no começo da pergunta e "isso" passam a ser o assunto anterior mesmo quando a pergunta cita outro conceito ("e ele engole luz?" não cai mais no disjuntor). A pergunta completada vai para a trava dos fatos (`bot.fala_resolvida`).
- `referente_pessoal.py`: quem a pessoa apresentou ("meu cachorro se chama Thor") e o que ela contou dele ("ele tem 5 anos"). "Quantos anos ele tem?" → "Você me contou que o Thor tem 5 anos."; sem o fato, diz que ela ainda não contou. Só vale na conversa atual (não vai para a memória do aparelho ainda).
- `conversa_v3d.absurdos`: frases do modelo que nunca saem, nem como não conferidas — emergência fora do crise.py ("e ele engole luz?" → "liga 192"), "Ana = Ana.", e o modelo falando de si quando a pessoa conta de outra pessoa ("Sou bem novinho!", "Ana é uma das minhas irmã").
- Trava: "onde Santos Dumont nasceu?" achava a cidade mineira; nascer e morrer agora puxam a pessoa (nome curto de 2+ palavras, uma só pessoa) e a pergunta ao modelo leva o nome aprendido. Bug corrigido na conferência: o nome da entidade contava como fato ("Alberto Santos Dumont nasceu em Guarujá" passava). As réguas de 10/12 (90) foram medidas com esse bug; o efeito não foi remedido.
- Ainda fraco: "e ele engole luz?" e "quem descobriu isso?" saem como "não sei" genérico; o modelo continua lendo mal frases sobre terceiros.

## Ajuste de identidade: resultado (15/12/2026) e entrada no app por decisão do criador

Resultado no Colab (L4, `resumo_identidade.json` no Drive): **não passou na regra fixada (7 de 8)**. Prova de identidade 15,8% → 65,8%; com memória 0/24 → 13/24; sem memória 0/8 → 6/8; fatos 73,1% → 83,4%; pergunta de outro jeito 57,6% → 57,9%; "não sei" 14,3% → 12,0%; identidade na régua das 100 2 → 4; compreensão 34 → 32 (pedido 32). Falhou em frequentes: 49 → 47 (pedido 48), puxado por software 6 → 3 de 20. Sem dado do professor neste ajuste.

O criador decidiu pôr no app ("põe no app por decisão minha"): `DECISAO_IDENT`, `aprovada: False`. Antes de trocar, o chat completo com a trava foi medido no mesmo código (15/12, CPU): **identidade 40 + 53 = 93; fatos2 38 + 47 = 85**. A fatos2 tinha feito 52 na régua das 100 em 10/12; a queda para 47 vem das correções da trava de hoje (o nome da entidade contava como fato). Respostas por caso: `resultados_piloto_fatos/chat_identidade_trava_*.json` e `chat_fatos2_trava_20261215_*.json`.

Pesos no Drive do criador (link compartilhado, baixados pela montagem do APK com conferência do SHA-256): npz `91bf5b5f…`, origem `c30fb2fe…`.

## Piloto de explicações (15/12/2026): regra fixada antes de rodar

Pedido do criador ("pode montar"). O Crivo já guarda fatos, mas não explica "por que" e "como". A receita é a mesma dos
fatos: cada explicação é vista muitas vezes, escrita de jeitos diferentes e perguntada de jeitos diferentes.

- **Régua nova:** `avaliacoes/regua_explicacoes_v1` tem 90 temas, cada um com pergunta formal e paráfrase coloquial (180 casos).
  - 60 são **ensinados**: o tema entra no treino, mas as duas perguntas da régua (e as parecidas) não.
  - 30 são **novos**: nenhuma pergunta com a chave do tema entra no treino.
  - Um caso acerta quando todos os grupos de conceitos aparecem e nenhum erro comum aparece (ex.: "estações porque a Terra fica mais perto do Sol").
  - Ela foi escrita no projeto pelo assistente de desenvolvimento, sem professor. As referências passam na própria régua (teste). Fica para o criador revisar.
  - Limite: ela confere conceitos por palavra, não a correção completa.
- **Dados:**
  - O professor (Qwen3-32B-AWQ na A100/H100, Qwen3-14B-AWQ na L4, Apache 2.0) lista umas 5 mil dúvidas em 18 áreas. Os 60 temas ensinados também entram.
  - Para cada dúvida, ele escreve 4 perguntas e 3 explicações. As falas dele ficam só no Drive (`dados-professor-explicacoes`), com manifesto.
  - Junto entram, em moldes do projeto:
    - os 1.060 famosos que faltavam (`dados_wikidata/entidades_famosos.json.gz`); 140 só aparecem em biografia, para o teste;
    - perguntas de fatos antigos;
    - "não sei";
    - identidade;
    - conversa da v7f.
  - A fração de tokens do professor é registrada.
- **Partida:** `identidade_300m`, o modelo do app. Treino de 2 épocas, lr 4e-5, que continua de onde parou se a sessão cair.
- **Vale só se todos os critérios passarem** (`explicacoes.veredito` + famosos), no texto cru do modelo:
  1. temas ensinados ganham pelo menos 25 pontos e chegam a 50% ou mais;
  2. temas novos não caem mais de 3 pontos;
  3. o número de erros comuns não sobe;
  4. prova de identidade fica em 60% ou mais (era 65,8%);
  5. fatos novos ficam em 80% ou mais (era 83,4%);
  6. famosos vistos só em biografia chegam a 40% ou mais;
  7. compreensão fica em 32 ou mais e frequentes em 47 ou mais;
  8. **juiz:** o professor julga as 180 respostas de antes e de depois às cegas, embaralhadas e com a referência na mão.
     Ele precisa passar nos controles: a própria referência é CORRETA em 80% ou mais, e a referência de outro tema é
     ERRADA em 90% ou mais. As respostas corretas dos temas ensinados precisam subir pelo menos 20 pontos. É nota do
     juiz, ao lado da régua própria (AGENTS.md).
- **Medida de partida, aqui na CPU, do texto cru do modelo do app:** temas ensinados 27,5% (33 de 120), temas novos 18,3%
  (11 de 60), sem erro comum. Lendo os acertos um a um, perto de metade são palavras certas com conteúdo errado (ex.: "o
  coração é um músculo que empurra o corpo para baixo"). Por isso entrou o critério 8. Arquivo:
  `resultados_piloto_fatos/explicacoes_identidade_antes.json`.
- Nada liga no chat sozinho. Se passar, o chat completo é medido com a trava antes de qualquer troca no app.
- Se este modelo for para o app, a lista da trava de fatos precisa incluir os famosos.

### Resultado do piloto de explicações (15/12/2026, A100, professor Qwen3-32B-AWQ)

**Não passou** (4 de 11 critérios). Pesos só no Drive (`explicacoes_20261215_175932`), fora do app.

| | antes | depois | regra |
|---|---|---|---|
| ensinados (régua, conceitos) | 30,0% | 42,5% | +25 e ≥ 50 ❌ |
| ensinados corretos pelo juiz | 7,5% | 15,0% | +20 ❌ |
| novos | 18,3% | 20,0% | não cair ✅ |
| famosos só em biografia | 14,5% | 79,4% | ≥ 40 ✅ |
| fatos antigos | 82,9% | 58,2% | ≥ 80 ❌ |
| identidade | 55,3% | 50,0% | ≥ 60 ❌ |
| régua 55 / 100 | 34 / 50 | 26 / 43 | ≥ 32 / ≥ 47 ❌ |

Juiz confiável (controles 100% / 100%). Treino: 351 passos, 3,5 min; 56,8% dos tokens vieram do professor.

Leitura: as explicações mudaram de forma, mas continuam erradas no conteúdo (ex.: "o ferro enferruja porque suas moléculas são levemente finas"); o juiz só viu 15% corretas. Os famosos foram aprendidos (Einstein, Darwin, Dante), mas o treino apagou parte dos fatos antigos e piorou as réguas. Limites: texto cru do modelo, uma rodada só, treino curto.
