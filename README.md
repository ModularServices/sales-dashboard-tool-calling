# 📊 Data Pilot

O **Data Pilot** é um painel de vendas em Python com um assistente de IA integrado via **function calling (tool calling)**. Você navega pelas métricas no painel ou faz perguntas em português no chat — e o modelo escolhe sozinho qual função chamar para responder.

> **Regra do projeto:** o **Python calcula**, a **IA só explica**. O modelo nunca faz contas de cabeça nem inventa números.

---

## O que o app faz

A aplicação em Streamlit tem dois menus na barra lateral:

1. **Painel** — visão geral de vendas com filtro por **categoria** e **período** (data inicial/final), além de botão para limpar filtros:
   - KPIs com sparklines mensais: **receita total**, **pedidos concluídos**, **ticket médio** e **receita média por cliente**;
   - KPIs de clientes e operação: **clientes únicos**, **taxa de recompra** (% com 2+ pedidos concluídos), **taxa de cancelamento** e **receita cancelada**;
   - Gráficos em Plotly organizados em cards:
     - **Receita por mês** com linha de média mensal;
     - **Pedidos por status** (rosca: concluídos, pendentes e cancelados);
     - **Top 8 produtos por receita**;
     - **Top 5 cidades que mais vendem**.
2. **Conversa com os dados** — chat em português conectado ao [OpenRouter](https://openrouter.ai/) usando o modelo gratuito `openrouter/free`:
   - O modelo recebe a lista de ferramentas (`src/tools.py`), escolhe qual função chamar e recebe o resultado calculado em Python;
   - Em cada resposta, o app exibe um expansor **"Ferramentas chamadas"** mostrando a função, os argumentos e o valor retornado.

---

## De onde vêm os dados

A base `data/sales.csv` é um conjunto **sintético** gerado pelo script `scripts/gerar_base_exemplo.py` (semente fixa `42`), simulando vendas em 2025 propositalmente "sujas": variações de escrita no status (`Concluído`, `CONCLUÍDO`, `concluido `, etc.), datas e cidades ausentes e linhas duplicadas.

O pipeline de limpeza em `src/data_prep.py`:
- converte `order_date` para data e descarta linhas sem data válida;
- garante `quantity` e `unit_price` numéricos e positivos;
- padroniza `status` (`concluido`, `cancelado`, `pendente`);
- remove espaços extras e preenche cidade ausente ou vazia com `Não informada`;
- remove duplicados (após padronizar o status);
- cria a coluna `revenue = quantity * unit_price`;
- salva em `data/sales_clean.csv` com `;` como separador, `,` como decimal e encoding `utf-8-sig` (compatível com Excel em português), e lê da mesma forma.

No conjunto incluído no repositório: **2.060** linhas brutas → **12** sem data removidas → **60** duplicadas removidas → **1.988** linhas limpas (período de `2025-01-01` a `2025-12-15`).

---

## Estrutura do projeto

```text
.
├── app.py                        # Interface Streamlit (Painel + Chat)
├── data/
│   ├── sales.csv                 # Base bruta de exemplo
│   └── sales_clean.csv           # Base limpa (';' e vírgula decimal)
├── images/                       # Prints do painel e da conversa
├── scripts/
│   └── gerar_base_exemplo.py     # Gera uma base sintética suja
├── src/
│   ├── data_prep.py              # Etapa 1: limpeza e leitura/escrita do CSV
│   ├── metrics.py                # Etapa 2: funções de métricas de negócio
│   ├── chat.py                   # Etapa 4: integração OpenRouter + loop de tools
│   └── tools.py                  # Etapa 5: schemas e execução das ferramentas
├── tests/
│   └── test_datapilot.py         # Testes unitários (métricas, limpeza, tools e chat)
├── .env.example                  # Modelo de variáveis de ambiente
└── requirements.txt              # Dependências Python
```

---

## Como instalar e rodar

### 1. Criar ambiente virtual e instalar dependências

```bash
python -m venv .venv
source .venv/bin/activate   # No Windows (PowerShell): .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configurar o `.env`

1. Crie uma conta e gere uma chave gratuita em [openrouter.ai/keys](https://openrouter.ai/keys).
2. Copie o `.env.example` para `.env`:
   ```bash
   cp .env.example .env      # No Windows (PowerShell): copy .env.example .env
   ```
3. Preencha sua chave no `.env`:
   ```env
   OPENROUTER_API_KEY=sua_chave_real_aqui
   OPENROUTER_MODEL=openrouter/free
   ```

> **Atenção:** o modelo gratuito tem limite de uso e velocidade variável — se uma chamada falhar, aguarde alguns segundos e tente novamente. Se trocar o `OPENROUTER_MODEL`, confira no OpenRouter se o modelo escolhido suporta **tool calling** (`tools`).

### 3. (Opcional) Regerar e limpar os dados

```bash
python scripts/gerar_base_exemplo.py
python -m src.data_prep
```

*(Se `data/sales_clean.csv` não existir, o próprio app gera o arquivo na primeira execução.)*

### 4. Rodar o app

Execute com `streamlit run` (e não com `python app.py`):

```bash
streamlit run app.py
```

### 5. Rodar os testes

Os testes não precisam de internet nem de chave da API (usam um modelo falso para validar o loop de ferramentas):

```bash
pytest
```

---

## Ferramentas que o modelo pode chamar

Todas as ferramentas (exceto `taxa_cancelamento`, que considera todos os pedidos) calculam exclusivamente sobre pedidos com status `concluido`. Todas aceitam os parâmetros opcionais `categoria`, `data_inicio` (`AAAA-MM-DD`) e `data_fim` (`AAAA-MM-DD`).

| Ferramenta | Descrição | Parâmetros extras | Retorno principal |
| --- | --- | --- | --- |
| `receita_total` | Receita total (em R$) dos pedidos concluídos | — | `receita_total_reais` |
| `total_pedidos` | Quantidade de pedidos concluídos | — | `pedidos_concluidos` |
| `ticket_medio` | Receita total ÷ pedidos concluídos | — | `ticket_medio_reais` |
| `clientes_unicos` | Clientes distintos com pedido concluído | — | `clientes_unicos` |
| `taxa_cancelamento` | Percentual de pedidos cancelados sobre o total | — | `taxa_cancelamento_percentual` |
| `receita_media_por_cliente` | Receita total ÷ clientes únicos | — | `receita_media_por_cliente_reais` |
| `taxa_recompra` | Percentual de clientes com 2+ pedidos concluídos | — | `taxa_recompra_percentual` |
| `resumo_status` | Pedidos e receita agrupados por status (`concluido`, `pendente`, `cancelado`) | — | `resumo_status` |
| `receita_por_mes` | Série mensal de receita (`AAAA-MM`) | — | `receita_por_mes` |
| `receita_por_categoria` | Receita por categoria, ordenada da maior para a menor | — | `receita_por_categoria` |
| `top_cidades` | Ranking das cidades que mais vendem | `n` (1 a 20, padrão `5`) | `top_cidades` |
| `top_produtos` | Ranking dos produtos que mais vendem | `n` (1 a 20, padrão `5`) | `top_produtos` |

### Exemplos de perguntas para testar no chat

- *"Qual foi a receita total?"*
- *"Qual o ticket médio da categoria Moda?"*
- *"Quantos pedidos tivemos em março?"*
- *"Qual a taxa de recompra?"*
- *"Quais os 5 produtos mais vendidos?"*
- *"Quantos pedidos estão pendentes e quanto perdemos em cancelamentos?"*
- *"Quais as 3 cidades que mais vendem?"*
- *"Quanto vendemos entre 2025-10-01 e 2025-12-15?"*

---

## Melhorias implementadas

Além dos exemplos iniciais sugeridos no desafio, o projeto incorpora melhorias próprias no painel, nas métricas e no chat:

1. **Novas métricas:** `receita_media_por_cliente`, **`taxa_recompra`** (% de clientes com 2 ou mais pedidos concluídos) e **`receita_cancelada`** (valor perdido em cancelamentos), além de sparklines mensais nos KPIs principais.
2. **Novos gráficos (Plotly) e filtros no painel:** filtro por **período (data inicial e final)** direto no painel (além de categoria), linha de **média mensal** no gráfico de receita, gráfico de rosca de **pedidos por status**, **Top 8 produtos por receita** e **Top 5 cidades que mais vendem**.
3. **Novas intenções e parâmetros no chat:** ferramentas **`taxa_recompra`**, **`top_produtos`** (com parâmetro `n`), **`resumo_status`**, `top_cidades` e `receita_por_categoria`, além de filtros opcionais de período (`data_inicio` e `data_fim`) com validação.
4. **Documentação e testes:** este `README.md`, `.env.example`, `.gitignore` e suíte `pytest` cobrindo limpeza, métricas, validação das ferramentas e loop de *function calling*.

---

## Evidências (Prints)

> Adicione os prints após rodar `streamlit run app.py` em `images/painel.png` e `images/chat.png`.

### Painel de vendas
![Painel de vendas](images/painel.png)

### Conversa com os dados (com ferramentas chamadas)
![Conversa com os dados](images/chat.png)
