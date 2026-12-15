# Régua de raciocínio de conversa (v1, 15/12/2026)

50 casos de vários turnos, escritos no projeto pelo assistente de desenvolvimento, para o criador revisar. Só avaliação:
não entra em nenhum dado de treino nem nos pedidos ao professor.

**Categorias:**
- referente: "ele", "lá", "esse livro";
- seguimento: "e da Itália?", "e quanto de água?";
- intenção: o que a pessoa precisa sem dizer;
- correção: "na verdade é quinta";
- lembrar o que foi dito na conversa;
- pedido ambíguo: tem que perguntar;
- tom;
- terceira pessoa: não falar de si quando o assunto é outra pessoa;
- lógica simples em cima do que foi dito.

**Regras:** as mesmas de `regua_compreensao_v1/rodar.py`, mais `contem_grupos`: todos os grupos precisam aparecer, cada um com pelo menos uma alternativa.

**Como rodar:** `REGUA_CASOS=avaliacoes/regua_conversa_v1/casos.json python avaliacoes/regua_compreensao_v1/rodar.py saida.json`

## Partida (modelo do app, identidade_300m, CPU)

| | Total | Referente | Seguimento | Intenção | Correção | Lembrar | Ambíguo | Tom | Terceiro | Lógica |
|---|---|---|---|---|---|---|---|---|---|---|
| Chat completo | **9/50** | 2/8 | 2/9 | 1/7 | 0/3 | 2/7 | 1/4 | 0/3 | 1/4 | 0/5 |
| Modelo sozinho | **5/50** | 0/8 | 2/9 | 1/7 | 0/3 | 0/7 | 1/4 | 1/3 | 0/4 | 0/5 |

**O que as respostas mostram** (arquivos em `resultados/`):

1. **O chat escolhe ficha por palavra, sem olhar a conversa.**
   - "e dividido por 4?" vira insetos.
   - "e qual é o maior?" (estados) vira baleia-azul.
   - "quantos anos ele faz em 2026?" vira solstício.
   - "o que eu posso levar pra ela?" vira rotação e translação.
   - "qual é o nome do meu cachorro?" vira "Você se chama Thor".
   - "onde eu moro agora?" ignora a correção.
2. **O modelo sozinho quase só devolve frase pronta do treino de conversa.**
   - "esqueci o aniversário da minha namorada" vira "Que alegria! Me conta mais sobre essa pessoa?".
   - "tenho 20 reais, comprei um lanche de 12, quanto sobrou?" vira "Que notícia boa!".
   - Ele não aprendeu a ler os turnos anteriores.

Limite: são 50 casos e as regras são por palavra.

## Leitura da conversa no chat (16/12/2026)

`leitura_conversa.py`: regras, sem modelo, que leem as falas anteriores da pessoa:
- lembrar e corrigir o que ela contou;
- contas, horários, idade, ordem e condição sobre o que foi dito;
- o tom da fala anterior;
- pergunta sem referente;
- "esse livro" e "e qual é o maior?" com o referente no lugar.

Cada leitura só responde quando acha na conversa tudo de que precisa.

**Reserva:** 37 casos com outras frases e situações, escritos e commitados antes do código (`casos_reserva.json`, commit d92499e). Só foram rodados no fim.

Chat completo, mesmo modelo (identidade_300m), mesma máquina, código de antes e de depois rodados lado a lado:

| | Antes | Depois |
|---|---|---|
| Régua de conversa (50, usada no desenvolvimento) | 10 | **31** |
| Reserva (37, nunca vista no desenvolvimento) | 8 | **30** |
| Régua de 55 | 39 | 39 |
| Régua de 100 | 51 | 51 |

**Detalhes:**
- Nas réguas de 55 e de 100, nenhum caso mudou de resultado. As respostas diferentes são cortes de prazo do modelo ("…") e a hora do relógio.
- O que continua falhando depende de conhecimento ou de intenção:
  - comidas de Salvador, Louvre, o maior estado;
  - o que levar pra quem está internado;
  - fome com pouco dinheiro, bateria no fim.
- Isso não foi resolvido com respostas prontas para os casos da régua.

**Limites:**
- As regras cobrem as formas de falar que foram escritas.
- Uma frase fora delas cai no chat de antes.
- Os casos foram escritos no projeto, não por usuários reais.

**Ajuste depois dos testes:**
- O nome dito por inteiro e "qual é o nome do meu gato?" voltaram para a memória de nomes (`memoria_nomes.py`). Com isso, 4 testes que tinham quebrado voltaram a passar.
- O juiz do modelo passou a barrar "Você se chama Thor" quando a pergunta é o nome do cachorro.
- Medido de novo: conversa 31, reserva 30.

**Testes:** fora as duas baterias de composição, que são lentas e não rodaram, passam os mesmos testes de antes. As 6 falhas que sobram já falhavam no código de antes:
- `testes_ampliacao` (1)
- `testes_bateria` (2)
- `testes_contato_contextual` (1)
- `testes_modelo_de_si` (1)
- `testes_saudacoes_compostas` (1)
