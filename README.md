# ponto-bot

Automação de registro de ponto via Telegram. Agenda 4 batidas diárias no site de ponto, executa via browser headless (Playwright), notifica resultados e trata falhas.

## Como funciona

O bot Telegram escuta comandos. Ao receber `/agendar`, ele:

1. Sorteia uma **Variação** (±N minutos configurável por batida)
2. Armazena os 4 horários exatos no SQLite
3. Cria tarefas assíncronas que disparam no momento certo

Cada batida faz login separado no site, clica em "Registrar" + "Registra Ponto" no modal de confirmação, e detecta se houve sucesso ou erro. Tudo notificado no Telegram.

```
/scheduler ── cria ──▶ 4 Batidas no SQLite ──▶ asyncio.sleep() até o horário
                                                        │
                                                   browser (Playwright)
                                                        │
                                              login + registrar + confirmar
                                                        │
                                              notificar resultado no Telegram
```

## Comandos

| Comando | Efeito |
|---|---|
| `/agendar` | Agenda as 4 batidas do dia com variação aleatória |
| `/status` | Mostra as batidas do dia com status (⏳ pendente, ✅ executada, ❌ falha, ⚠️ perdida) |
| `/cancelar` | Cancela todas as batidas pendentes do dia |
| `/help` | Lista os comandos |

## Requisitos

- Python 3.12+
- Playwright (Chromium headless)
- Conta no [Sólides/Tangerino](https://app.tangerino.com.br)
- Bot do Telegram (criado via [@BotFather](https://t.me/BotFather))

## Configuração

Copie `env.example` para `.env` e preencha:

### Site de ponto

| Variável | Descrição |
|---|---|
| `SITE_CODIGO_EMPREGADOR` | Código do empregador (5 dígitos) |
| `SITE_PIN` | PIN de acesso |
| `SITE_CPF` | CPF (opcional — só se o site exigir segunda autenticação) |

### Telegram

1. Abra o Telegram e procure por [@BotFather](https://t.me/BotFather)
2. Envie `/newbot` e siga as instruções para criar um novo bot
3. BotFather retornará um token no formato `123456789:ABCdefGHIjklmNOPqrSTUvWXyz`
4. Defina `TELEGRAM_BOT_TOKEN` com esse valor

Para descobrir o `TELEGRAM_CHAT_ID`:

1. Inicie uma conversa com o seu bot (clique em "Iniciar" ou envie `/start`)
2. Faça uma requisição para: `https://api.telegram.org/bot<SEU_TOKEN>/getUpdates`
3. Envie uma mensagem qualquer para o bot
4. Atualize a URL — o `chat.id` aparece no JSON retornado (ex: `123456789`)
5. Defina `TELEGRAM_CHAT_ID` com esse número

| Variável | Descrição |
|---|---|
| `TELEGRAM_BOT_TOKEN` | Token do bot (de @BotFather) |
| `TELEGRAM_CHAT_ID` | ID numérico do seu chat com o bot |

### Horários base

| Variável | Padrão | Descrição |
|---|---|---|
| `ENTRADA` | `08:00` | Início do expediente |
| `SAIDA_ALMOCO` | `12:00` | Pausa para almoço |
| `RETORNO_ALMOCO` | `13:00` | Volta do almoço |
| `SAIDA` | `18:00` | Fim do expediente |

### Variação (± minutos)

| Variável | Padrão | Descrição |
|---|---|---|
| `VARIACAO_ENTRADA` | `5` | Variação simétrica na Entrada |
| `VARIACAO_SAIDA_ALMOCO` | `3` | Variação simétrica na Saída Almoço |
| `VARIACAO_RETORNO_ALMOCO` | `3` | Variação simétrica no Retorno Almoço |
| `VARIACAO_SAIDA` | `5` | Variação simétrica na Saída |

Exemplo: `ENTRADA=08:00` + `VARIACAO_ENTRADA=5` → a batida será executada entre 07:55 e 08:05.

### Fuso horário

`TZ=America/Sao_Paulo` — o container respeita essa variável.

## Execução local

```bash
pip install -e .
python -m ponto_bot.main
```

Playwright instala o Chromium na primeira execução via Dockerfile. Localmente, execute também:

```bash
playwright install chromium
```

## Docker

### docker-compose

```yaml
services:
  ponto-bot:
    image: seuusuario/ponto-bot:latest
    container_name: ponto-bot
    restart: unless-stopped
    volumes:
      - ./data:/data
    env_file:
      - .env
    environment:
      - TZ=America/Sao_Paulo
```

```bash
docker compose up -d
```

### Build manual

```bash
docker build -t ponto-bot .
docker run -d --restart unless-stopped --env-file .env -v ./data:/data --name ponto-bot ponto-bot
```

## Notificações

| Evento | Mensagem |
|---|---|
| Container iniciado | 🤖 Bot iniciado |
| `/agendar` | 🕓 4 batidas agendadas com horários exatos |
| Batida executada | ✅ Entrada registrada às 08:03 |
| Falha | ❌ Falha ao registrar: ... |
| Batida perdida | ⚠️ Container ficou offline e perdeu batidas |
| `/cancelar` | ❌ Agendamentos cancelados |

## Arquitetura

- **Login por batida**: cada execução faz login, registra e fecha o browser. Sem sessão persistente.
- **Sem retry**: falha notifica e para. O usuário decide o próximo passo.
- **Batida perdida = skip**: se o container estava offline durante o horário, a batida é ignorada permanentemente.
- **Variação no agendamento**: o sorteio acontece quando `/agendar` é executado. O horário exato já é conhecido na hora.
- **SQLite**: apenas batidas pendentes são persistidas. Histórico (Grafana) é v2.
- **Agendamento**: `asyncio.create_task` + `asyncio.sleep`. Sem biblioteca externa de scheduler.

## CI/CD

GitHub Actions (`.github/workflows/docker.yml`):

- Push na branch `main` dispara build multi-arch (linux/arm64 + linux/amd64)
- Publica em `DOCKER_USERNAME/ponto-bot:latest`
- Secrets necessários: `DOCKER_USERNAME`, `DOCKER_TOKEN`