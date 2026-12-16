# TopPeças 3D

Descobre **quais peças impressas em 3D mais vendem na Shopee** e manda o resultado no
**Telegram a cada 30 minutos**. Roda sozinho no GitHub, de graça, sem computador ligado.

Não é caçador de promoção: o critério é a **quantidade de peças vendidas**. A ideia é saber o que
imprimir e vender (chaveiro? pente? suporte de celular?) antes de gastar filamento.

## Como funciona

1. O robô busca na Shopee cada tipo de peça do arquivo **`monitoramento.yml`** (chaveiro 3d,
   pente 3d, vaso 3d...), já ordenado pelos **mais vendidos**.
2. Fica só com o que é **peça impressa em 3D**: tira impressora, filamento, caneta 3D, papel de
   parede 3D e outras coisas que aparecem na busca.
3. Anota o **total de vendas** de cada peça. Comparando com as anotações anteriores, ele sabe
   quantas peças foram vendidas **nos últimos 7 dias** (o que vende AGORA, não só o que vendeu
   muito há dois anos) e se a venda está **subindo, estável ou caindo**.
4. Manda no Telegram:
   - **a cada 30 minutos**: as peças que venderam desde a última conferência;
   - **uma vez por dia, às 8h**: o ranking completo, com os tipos de peça que mais vendem.

Exemplo do ranking do dia:

```
🧩 TOPPEÇAS 3D · o que mais vende na Shopee
📅 16/12/2026

🏆 Tipos de peça que mais vendem (últimos 7 dias)
1. chaveiro 3d: 560 vendas · preço comum R$ 9,90
2. suporte controle 3d: 210 vendas · preço comum R$ 34,90
3. organizador 3d: 84 vendas · preço comum R$ 24,90

🔥 Peças que mais venderam nos últimos 7 dias
1. Chaveiro personalizado impresso em 3D
   📦 560 vendas em 7 dia(s) · total 3.940 · ⭐ 4,8 · R$ 9,90 · 📈 subindo · ver
```

E a cada 30 minutos:

```
⏱️ TOPPEÇAS 3D · 16/12 14:37
Peças 3D que venderam nos últimos 30 min:

1. Chaveiro personalizado impresso em 3D
   🛒 +7 · total 3.947 · R$ 9,90 · ver
```

> Nos primeiros dias o ranking usa o total de vendas da Shopee. As vendas do período aparecem
> a partir do segundo dia, e a tendência (📈 / 📉) depois de 14 dias de histórico.

## De onde vêm os dados (e por que não "ler o site")

Os dados vêm da **API oficial de Afiliados da Shopee** (Shopee Affiliate Open API). Ela devolve
nome, preço, nota e o **total de vendas** de cada produto e ordena pelos mais vendidos.

Ler o site da Shopee direto (raspagem) vai contra os termos de uso e a Shopee bloqueia. Por isso
este projeto **não faz raspagem**: sem as chaves de afiliado ele só avisa o que falta.

**A Shopee não divulga quantas vezes cada produto é pesquisado.** O jeito de medir "mais
procurado" é pelas vendas: o que mais vende no período é o que mais gente está comprando agora.

## Passo a passo

### 1. Pegar as chaves da Shopee Afiliados

1. Cadastre-se em https://affiliate.shopee.com.br/ e aguarde a aprovação.
2. No painel de afiliado, abra **Open API** e peça acesso. Você recebe um **AppID** e uma **Secret**.

> Bônus: os links das peças já saem como **link de afiliado**. Se alguém comprar por eles, você
> ganha comissão.

### 2. Criar o robô do Telegram

1. No Telegram, abra o **@BotFather**, mande `/newbot` e siga as instruções. Ele te dá um **token**.
2. Crie um **canal** (ou grupo) e adicione o robô como **administrador** com permissão de publicar.

### 3. Cadastrar as chaves no GitHub (uma vez só)

No repositório: **Settings → Secrets and variables → Actions → New repository secret**.

| Name | Secret |
|---|---|
| `SHOPEE_APP_ID` | AppID da Shopee Afiliados |
| `SHOPEE_SECRET` | Secret da Shopee Afiliados |
| `TELEGRAM_BOT_TOKEN` | token do robô (BotFather) |
| `TELEGRAM_CHAT_ID` | `@link_do_canal` |

> Os secrets ficam criptografados: nem quem visita o repositório consegue ver.

### 4. Testar agora

Aba **Actions → TopPeças 3D → Run workflow**. Marque **"Só simular"** para ver a mensagem no log
sem postar. Deixe desmarcado para postar de verdade. Depois disso ele roda sozinho a cada 30 minutos.

## Escolher o que acompanhar (`monitoramento.yml`)

```yaml
dias: 7                 # período do ranking
buscas:
  - chaveiro 3d         # cada busca vira um "tipo de peça"
  - termo: impressão 3d
    paginas: 2          # cada página = até 50 produtos
filtro:
  exigir: ["3d", "impress"]   # o título precisa ter uma destas
  excluir: [impressora, filamento, caneta 3d]
  vendidos_min: 5
telegram:
  pecas: 10             # peças por mensagem
  so_quando_vender: true   # a cada 30 min só manda se alguma peça vendeu
  relatorio_do_dia: 8   # hora (Brasília) do ranking completo
```

### Mudar o intervalo das mensagens

O intervalo fica no arquivo `.github/workflows/radar.yml`, na linha do `cron` (horário em UTC):

| Quero | cron |
|---|---|
| A cada 30 minutos (padrão) | `"7,37 * * * *"` |
| A cada hora | `"7 * * * *"` |
| Uma vez por dia, 8h de Brasília | `"7 11 * * *"` |

> O GitHub às vezes atrasa alguns minutos o horário agendado, e pausa os agendamentos de
> repositórios sem nenhuma atividade por 60 dias (ele avisa por e-mail; basta clicar em
> "Enable workflow").

### Quanto isso gasta

- **Shopee:** cada busca de 1 página é 1 chamada na API. Com as 12 buscas do arquivo, são 13
  chamadas a cada 30 minutos (~620 por dia).
- **GitHub Actions:** grátis e sem limite em repositório **público**. Em repositório **privado**
  o plano grátis dá 2.000 minutos por mês, e rodar a cada 30 minutos gasta perto de 1.500.

## Onde ficam os dados

- O histórico de vendas fica guardado entre as rodadas (cache do GitHub Actions).
- Uma vez por dia (8h de Brasília) o robô salva a pasta **`dados/`** no repositório:
  - `historico.json`: total de vendas e preço de cada peça, dia a dia;
  - `ranking.json`: o último ranking;
  - `relatorio.md`: o relatório do dia, para ler direto no GitHub.
- Cada execução também mostra o relatório na aba **Actions** (resumo da execução).

## API e painel

Além das mensagens, tem uma API com painel no navegador.

### No seu computador

`./run.sh` (Linux/macOS) ou `run.bat` (Windows) e abra http://localhost:8000.
Na primeira vez ele cria o `.env` a partir do `.env.example`: preencha as chaves ali.

Para ver funcionando **sem as chaves**, coloque `DEMO=true` no `.env`: o painel mostra dados de
exemplo (inventados, marcados com `[EXEMPLO]`).

### Na Vercel (opcional)

Importe o repositório na Vercel e cadastre a variável `API_KEY`. A API publicada lê a pasta
`dados/` que o robô salva todo dia (só leitura; quem busca na Shopee é o GitHub Actions).

### Rotas

Todas as rotas `/api` pedem o header `X-API-Key` com o valor de `API_KEY`.

| Método | Rota | O que faz |
|---|---|---|
| GET | `/` | Painel no navegador |
| GET | `/api/pecas/ranking?dias=7&ordem=periodo` | Peças que mais venderam no período (`ordem=vendidos` usa o total da Shopee) |
| GET | `/api/pecas/categorias?dias=7` | Que tipo de peça vende mais |
| GET | `/api/pecas/buscar?q=pente 3d` | Busca agora na Shopee, ordenado pelos mais vendidos |
| GET | `/api/pecas/{item_id}/historico` | Vendas e preço de uma peça, dia a dia |
| POST | `/api/radar/rodar?simular=true` | Roda uma conferência agora (no computador) |
| GET | `/api/integracoes` | Quais chaves estão preenchidas |
| GET | `/docs` | Documentação técnica das rotas |

## Configuração (.env)

| Variável | Para que serve |
|---|---|
| `API_KEY` | Chave exigida no header `X-API-Key` |
| `CORS_ORIGINS` | Sites que podem chamar a API (separados por vírgula) |
| `SHOPEE_APP_ID` / `SHOPEE_SECRET` | Chaves da API de Afiliados da Shopee |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | Robô e canal do Telegram |
| `DATA_DIR` | Pasta do histórico (padrão `dados`) |
| `GUARDAR_DIAS` | Dias de histórico guardados por peça (padrão 120) |
| `DEMO` | `true` mostra dados de exemplo, sem buscar nada |

## Estrutura

```
app/
  services/shopee.py    busca na API de Afiliados (assinatura, páginas, mais vendidos)
  services/telegram.py  formata e envia as mensagens
  filtro.py             separa peça 3D de impressora, filamento etc.
  historico.py          anota o total de vendas de cada peça por dia
  ranking.py            calcula vendas do período, tendência e tipos de peça
  radar.py              o robô que roda a cada 30 min (python -m app.radar)
  main.py               a API (FastAPI) e o painel
api/index.py            entrada da Vercel
monitoramento.yml       o que acompanhar
.github/workflows/      robô (radar.yml) e testes (testes.yml)
```

## Testes

```bash
pip install -r requirements-dev.txt
pytest
```

Os testes usam dados falsos, então não precisam de internet, Shopee nem Telegram.

## Limitações conhecidas

- Sem as chaves de afiliado não há dados: a Shopee bloqueia o acesso direto ao site.
- O total de vendas é o que a Shopee informa. Se ela atualizar esse número só de tempos em
  tempos, algumas mensagens de 30 minutos podem vir sem peça nenhuma (por isso o padrão é só
  mandar quando alguma peça vendeu).
- A busca devolve os mais vendidos de cada termo: peças que não aparecem em nenhuma busca do
  `monitoramento.yml` ficam de fora. Acrescente termos para cobrir mais tipos de peça.
