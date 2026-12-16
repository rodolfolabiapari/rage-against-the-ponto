# ponto-bot

Automação de registro de ponto via Telegram. Agenda 4 batidas diárias no site de ponto, executa via browser headless (Playwright), notifica resultados e trata falhas.

## Como funciona

O bot Telegram escuta comandos. Ao receber `/agendar`, ele:

1. Sorteia a **Variação** da Entrada, Saída Almoço e Saída e o **Intervalo** do almoço; o **Retorno Almoço** é derivado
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
| `/agendar` | Agenda as 4 batidas do dia com variação aleatória (apenas 1x por dia) |
| `/bater` | Pede confirmação por 30s (botões) e, se confirmado, registra um ponto |
| `/status` | Mostra as batidas do dia com status (⏳ pendente, ✅ executada, ❌ falha, ⚠️ perdida, 🧪 simulada) |
| `/cancelar` | Cancela todas as batidas pendentes do dia |
| `/ping` | Testa se o bot está online (responde "pong") |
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
| `ENTRADA` | `08:55` | Início do expediente |
| `SAIDA_ALMOCO` | `13:00` | Início do almoço |
| `SAIDA` | `18:05` | Fim do expediente |

O Retorno Almoço não tem horário base: é sempre `SAIDA_ALMOCO` + `ALMOCO_MIN..ALMOCO_MAX`.

### Variação (± minutos)

| Variável | Padrão | Descrição |
|---|---|---|
| `VARIACAO_ENTRADA` | `3` | Variação simétrica na Entrada |
| `VARIACAO_SAIDA_ALMOCO` | `10` | Variação simétrica na Saída Almoço |
| `VARIACAO_SAIDA` | `5` | Variação simétrica na Saída |

### Almoço e jornada

| Variável | Padrão | Descrição |
|---|---|---|
| `ALMOCO_MIN` | `50` | Duração mínima do almoço (min) |
| `ALMOCO_MAX` | `60` | Duração máxima do almoço (min) |
| `JORNADA_MIN` | `480` | Jornada mínima trabalhada (min) |

`Jornada = SAIDA − ENTRADA − ALMOCO`. Se o sorteio ficar abaixo de `JORNADA_MIN`, a Saída é empurrada para o mínimo e o bot avisa.

Exemplo: `ENTRADA=08:55` + `VARIACAO_ENTRADA=3` → a Entrada será registrada entre 08:52 e 08:58.

### Fuso horário

`TZ=America/Sao_Paulo` — o container respeita essa variável.

### Lembretes e avisos

| Variável | Padrão | Descrição |
|---|---|---|
| `LEMBRETE_AGENDAR_HABILITADO` | `1` | Liga/desliga o lembrete diário |
| `LEMBRETE_AGENDAR_HORA` | `08:30` | Horário do lembrete (fuso `TZ`) |
| `LEMBRETE_AGENDAR_DIAS` | `1,2,3,4,5` | Dias do lembrete, `0=domingo .. 6=sábado` |
| `AVISOS_HABILITADOS` | `1` | Liga/desliga o aviso de 15 min antes de cada Batida |
| `AVISO_ANTECEDENCIA_MIN` | `15` | Minutos de antecedência do aviso |

- O lembrete só envia se **não** houver Agendamento ativo no dia; tem botões
  **Agendar agora** e **Hoje não**.
- O aviso usa o horário exato sorteado no Agendamento. Se a Batida estiver a
  menos de 15 min quando for (re)agendada, o aviso sai na hora.
- Ambos são silenciosos (`disable_notification`). Os demais eventos continuam
  com som.
- `/cancelar` cancela também os avisos das Batidas canceladas.

## Execução local

```bash
pip install -e .
python -m ponto_bot.main
```

### Dry-run (não bate ponto)

Percorre o fluxo do site até o POST e bloqueia a requisição de registro. Serve para validar credencial, dispositivo e se a conta exige foto/CPF/captcha sem gerar ponto:

```bash
cp env.example .env   # preencher as credenciais
python -m ponto_bot.diagnostico
```

Para registrar de verdade pela linha de comando (equivale ao `/bater`):

```bash
python -m ponto_bot.diagnostico --real
```

Playwright instala o Chromium na primeira execução via Dockerfile. Localmente, execute também:

```bash
playwright install chromium
```

### Setup do ambiente de desenvolvimento

```bash
# (opcional) criar virtualenv
python -m venv .venv
source .venv/bin/activate

# instalar o pacote em modo editável
pip install -e .

# instalar o Chromium para Playwright
playwright install chromium

# configurar variáveis de ambiente
cp env.example .env
# editar .env com suas credenciais reais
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
| Lembrete diário (seg-sex, 08:30) | 🔔 Quer agendar as batidas de hoje? — com botões, silencioso |
| Aviso de Batida (15 min antes) | ⏰ Em 15 min vou bater a Entrada às 08:55 — silencioso |

## Solução de problemas

### Bot não responde no Telegram
- Verifique se `TELEGRAM_BOT_TOKEN` está correto
- Confirme que `TELEGRAM_CHAT_ID` é o ID numérico do seu chat (não o username)
- Veja os logs: `docker compose logs -f`

### `/agendar` retorna "Já existe um agendamento para hoje"
- Apenas 1 agendamento por dia é permitido. Use `/cancelar` antes de refazer.

### Captcha ou autorização de dispositivo
- Se o site exibir captcha ou pedir autorização de dispositivo, o bot retorna falha com mensagem clara. Resolva manualmente no site e tente novamente.

### Erro de permissão do Playwright
- No container, o Chromium precisa de `--no-sandbox`. O Dockerfile já configura isso.
- Localmente, instale as dependências: `playwright install-deps chromium`

### Chromium não abre no container
- `error while loading shared libraries: libXfixes.so.3`: faltam libs de sistema. O Dockerfile usa `playwright install --with-deps chromium`; valide com `docker exec ponto-bot python -m ponto_bot.diagnostico`.
- Se a mensagem de Falha no Telegram chegar cortada, o traceback completo está em `docker logs ponto-bot`.

### Como criar o bot no Telegram
1. Abra o Telegram e procure [@BotFather](https://t.me/BotFather)
2. Envie `/newbot` e escolha um nome
3. BotFather retorna o token — defina como `TELEGRAM_BOT_TOKEN`
4. Envie uma mensagem para o seu bot
5. Acesse `https://api.telegram.org/bot<TOKEN>/getUpdates` no navegador
6. O `chat.id` aparece no JSON — defina como `TELEGRAM_CHAT_ID`

## Testes

O projeto não possui testes automatizados (v2). Para validar o módulo browser offline, use `site/Bater Ponto.html` como fixture — os seletores CSS do Tangerino estão preservados.

## Arquitetura

- **Login por batida**: cada execução faz login, registra e fecha o browser. Sem sessão persistente.
- **Sem retry**: falha notifica e para. O usuário decide o próximo passo.
- **Batida perdida = skip**: se o container estava offline durante o horário, a batida é ignorada permanentemente.
- **Variação no agendamento**: o sorteio da Entrada, Saída Almoço, Saída e Intervalo acontece quando `/agendar` é executado; o Retorno é derivado e o horário exato já é conhecido na hora.
- **Jornada mínima**: se o sorteio não fechar 8h, a Saída é empurrada para o mínimo e o usuário é avisado.
- **SQLite**: apenas batidas pendentes são persistidas. Histórico (Grafana) é v2.
- **Agendamento**: `asyncio.create_task` + `asyncio.sleep`. Sem biblioteca externa de scheduler.
- **Aviso 15 min**: cada Batida agenda uma task de aviso separada; antes de enviar, confere que a Batida segue `pendente`.
- **Lembrete diário**: `job_queue.run_daily` do Telegram, com dias e hora configuráveis e fuso `TZ`.
- **Notificações silenciosas**: lembrete e aviso usam `disable_notification=True`.

## CI/CD

GitHub Actions (`.github/workflows/docker.yml`):

- Push na branch `master` dispara build multi-arch (linux/arm64 + linux/amd64) e publica `latest`
- Push de tag `v*` publica a versão (ex.: `DOCKER_USERNAME/ponto-bot:v1.0.1`)
- Secrets necessários: `DOCKER_USERNAME`, `DOCKER_TOKEN`