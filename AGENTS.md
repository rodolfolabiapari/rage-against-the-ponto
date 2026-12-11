# ponto-bot — agent instructions

## Domain language

Use the glossary in [CONTEXT.md](./CONTEXT.md) for all code, comments, and conversations. Key terms:

- **Batida** (not "ponto", "registro", "clock-in"): one of 4 daily punches. Types: Entrada, Saída Almoço, Retorno Almoço, Saída.
- **Agendamento** (not "schedule"): creating the 4 Batidas via `/agendar`.
- **Variação** (not "jitter"): ±N minutes symmetric random offset, drawn at Agendamento time.
- **Execução** (not "bater", "disparar"): performing a Batida.
- **Falha** (not "erro", "exceção"): a failed Execução.
- **Batida Perdida** (not "missed"): a Batida whose time passed while offline.

## Stack

Python 3.12+ with Playwright (headless Chromium). Do NOT use Selenium or Puppeteer.

Target: Raspberry Pi ARM64 + local dev AMD64. Single Docker container.

## Architecture rules

These are non-obvious and easy to get wrong:

1. **Login per Batida** — each Batida logs in fresh, does its work, closes the browser. No persistent session across Batidas.
2. **No retry** — a Falha notifies the user and stops. Do NOT add automatic retry logic.
3. **Batida Perdida = skip** — if the container was down during a scheduled time, skip it permanently and notify. Do NOT attempt late execution.
4. **Variação at schedule time** — the random ±N is drawn when `/agendar` runs, not at execution time. The exact time of each Batida is known immediately.
5. **Cancel** — `/cancelar` removes ALL remaining Batidas for the day. There is no single-Batida cancel.
6. **Terminal state, not the photo modal** — after clicking "Registrar", wait for a terminal state (success/error toast, auth modal, photo modal, CPF form) or timeout. Never wait for `.modal-captura-foto`: it only appears when the account requires a photo, and waiting for it hangs for 30 s.

## Project structure

Modular, not a single-file monolith:

```
ponto_bot/
├── bot/          # Telegram handlers (commands.py)
├── scheduler/    # Agendamento + execution timing (engine.py)
├── browser/      # Playwright + site interaction (tangerino.py)
├── db/           # SQLite (database.py) — pending Batidas only, no history
├── notifier/     # Telegram notifications (notify.py)
├── config.py     # Env var loading
└── main.py       # Entrypoint: bot. App handler + scheduler wire
```

## Configuration

All via env vars. No hardcoded values in the image.

```
SITE_CODIGO_EMPREGADOR, SITE_PIN
SITE_CPF                          # optional — only if second authentication step requires it
TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
ENTRADA, SAIDA_ALMOCO, RETORNO_ALMOCO, SAIDA          # HH:MM
VARIACAO_ENTRADA, VARIACAO_SAIDA_ALMOCO, VARIACAO_RETORNO_ALMOCO, VARIACAO_SAIDA  # minutes
TZ=America/Sao_Paulo
```

Timezone is handled by setting `TZ` on the container, not by converting in code.

## Bot commands

| Command      | Effect |
|--------------|--------|
| `/agendar`   | Create today's Agendamento (4 Batidas with Variação drawn) |
| `/bater`     | Execute one Batida immediately and reply with the site result |
| `/status`    | List today's Batidas with their state (pending/executed/lost) |
| `/cancelar`  | Cancel all pending Batidas |
| `/ping`      | Reply `pong` (liveness check) |
| `/help`      | List commands |

## Notifications

Every state change sends a Telegram message: Agendamento created, Batida executed, Falha (login or site), Agendamento cancelled, Batida Perdida, container startup.

## Persistence

SQLite for pending Batidas only. Survives container restarts via volume mount at `/data`. No execution history in v1 (Grafana is v2).

## Scheduling

Uses `asyncio.create_task` + `asyncio.sleep` for precise one-shot timing. No persistent scheduler library. On restart, pending Batidas are reloaded from SQLite: future ones get new tasks, past ones are marked as lost.

## Running

```bash
pip install -e .
python -m ponto_bot.main
```

Needs env vars set. See `env.example`.

## CI/CD

GitHub Actions (`docker.yml`) builds multi-arch (linux/arm64 + linux/amd64) Docker image. Push to `master` publishes `latest`; a `v*` tag publishes that version. Secrets required: `DOCKER_USERNAME`, `DOCKER_TOKEN`.

## Testing the browser module

The real Tangerino page layout is saved at `site/Bater Ponto.html` (saved with Dark Reader, but the selectors are accurate). Offline tests can reference this file as a fixture. Do NOT test against the real site — it creates real punches.