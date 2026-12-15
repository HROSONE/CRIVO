# Fatos do Wikidata para o piloto de fatos

- **Origem:** Wikidata, editado por pessoas. Licença CC0 1.0. Lido em 09/12/2026 da cópia em parquet `permutans/wikidata-claims`, `-labels`, `-descriptions` e `-links` no Hugging Face (CC0), com `buscar_wikidata.py`.
- **Seleção:** itens com artigo na Wikipédia em português, em 17 classes (pessoas, países, cidades, municípios do Brasil, filmes, livros…). Em cada classe ficam os itens com mais declarações no Wikidata, até a cota (`cotas` no arquivo). São 54.350 entidades.
- **Não é texto:** são fatos estruturados (nome, profissão, local e ano de nascimento, capital, diretor…). As frases do treino saem de moldes escritos no projeto (`fatos_frases.py`). Nenhum modelo de terceiros entra nestes dados.
- Os valores podem ter erros do próprio Wikidata e mudam com o tempo, como população e cidadania.

## entidades_famosos.json.gz (15/12/2026)

Até 15/12 o extrator só lia nomes em `pt`. Desde 2024 o Wikidata guarda o nome de muita gente famosa só em `mul`
(multilíngue), e Albert Einstein, Shakespeare, Da Vinci, Darwin, Marie Curie e Michael Jackson ficavam de fora.
`buscar_wikidata.py` agora lê `pt`, depois `pt-br`, depois `mul`. Rodado de novo em 15/12/2026 (403.584 entidades),
este arquivo guarda só as **1.060** que entram nas mesmas cotas por classe de `entidades_piloto.json.gz` e não estavam
lá. Mesma origem e licença (CC0 1.0); moldes do projeto, sem modelo de terceiros.
