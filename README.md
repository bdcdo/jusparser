# jusparser

Lê, por regra e sem LLM, o que decidem as sentenças coletadas com o [juscraper](https://github.com/jtrecenti/juscraper). O juscraper traz o texto; o jusparser tira dele uma variável.

**Experimental.** Por enquanto há uma leitura só: se a sentença condena por **dano moral** e em quanto. Ela foi feita e medida em sentenças do TJSP sobre negativação e protesto indevidos. Fora disso, meça antes de usar.

## Uso

```bash
uv add "jusparser @ git+https://github.com/bdcdo/jusparser" juscraper
```

```python
import juscraper as jus
import jusparser

tjsp = jus.scraper("tjsp")
sentencas = tjsp.cjpg(
    '"dano moral" e "cadastro de inadimplentes"',
    data_julgamento_inicio="01/08/2024",
    data_julgamento_fim="31/08/2024",
    paginas=range(1, 4),
)
lidas = jusparser.ler_tabela(sentencas)  # o texto está em "decisao"; para outra coluna, coluna="..."
lidas[["dano_moral_condena", "dano_moral_valor", "dano_moral_salarios_minimos", "dano_moral_via"]]
```

Para um texto só:

```python
>>> jusparser.ler_dano_moral("Ante o exposto, julgo procedente o pedido e condeno a ré a pagar R$ 8.000,00 por danos morais.")
DanoMoral(condena=True, valor=8000.0, salarios_minimos=None, via='dispositivo')
```

| Campo | O que é |
|---|---|
| `condena` | há condenação por dano moral |
| `valor` | o valor em reais, como está na sentença, sem correção monetária |
| `salarios_minimos` | o valor em salários mínimos, quando a sentença o fixa assim |
| `via` | o caminho da leitura (`dispositivo`, `fundamentacao`, `negado`, `improcedente`...), útil para conferir por tipo |

`condena` com `valor` e `salarios_minimos` vazios quer dizer que a condenação foi achada, e o valor, não.

## Como lê

1. Normaliza o texto e acha o dispositivo ("ante o exposto", "dispositivo", "julgo procedente").
2. Tira as custas, os honorários e o recurso.
3. Escolhe o valor mais próximo de "dano moral", fora os de multa, dívida, dano material e os só pedidos.
4. Se o dispositivo condena sem dizer o valor, procura o que foi fixado na fundamentação.

## Quanto acerta

Medido em dezembro de 2026, na replicação de um artigo sobre abalo ao crédito, com sentenças do TJSP de 2014 a 2025. A regra foi congelada antes do teste.

| Amostra | Sentenças | Acerto |
|---|---|---|
| Teste, 2014 a 2023, ponderado pelo tamanho de cada grupo | 700 | 97,0% (IC95% 95,8% a 98,2%) |
| — 2014 a 2016 | 210 | 96,6% |
| — 2017 a 2019 | 210 | 94,9% |
| — 2020 e 2021 | 140 | 99,2% |
| — 2022 e 2023 | 140 | 99,0% |
| Período posterior, 2024 e 2025 | 300 | 98,7% |

Acertar é coincidir com a referência em haver condenação e, se houver, no valor.

**A referência é um LLM (gpt-6-luna), e não uma pessoa.** O erro que a regra e o LLM cometem juntos não aparece nesses números.

## Limites

- **Outros temas: não medido, e há sinal de que acerta menos.** Em 40 sentenças do TJSP sobre atraso de voo (agosto de 2024), lidas por um LLM e sem amostra sorteada, 4 leituras estavam erradas ou provavelmente erradas. Em todas, a regra tomou por dano moral um valor de dano material, ou achou condenação onde só havia a material. Tema em que o dano material é comum pede medida própria.
- **Vários autores.** O valor pode sair por pessoa ou no total, conforme a sentença escreve.
- **Só sentenças do TJSP.** Outros tribunais e acórdãos não foram testados. O acórdão que mantém ou muda a sentença pede outra leitura.
- **Faixa.** Valores abaixo de 100 reais ou acima de 1 milhão são ignorados.

Para usar em outra pesquisa: sorteie uma amostra por ano e por tipo de texto, codifique-a por outro meio e relate o acerto por período. Um erro concentrado em alguns anos pode parecer mudança no tempo.

## Desenvolvimento

```bash
uv run pytest
uv run ruff check && uv run ruff format --check
```

Os testes usam sentenças inventadas. Não inclua sentença real, nome de parte nem dado coletado no repositório. Mudança na regra invalida a tabela de acerto acima, até nova medição em amostra que não serviu para o ajuste.
