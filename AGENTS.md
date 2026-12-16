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
4. **Variação at schedule time** — the random ±N is drawn when `/agendar` runs, not at execution time. It applies to Entrada, Saída Almoço and Saída. The Retorno Almoço has no Variação of its own: it is Saída Almoço + Intervalo (50–60 min).
5. **Cancel** — `/cancelar` removes ALL remaining Batidas for the day. There is no single-Batida cancel.
6. **Terminal state, not the photo modal** — after clicking "Registrar", wait for a terminal state (success/error toast, auth modal, photo modal, CPF form) or timeout. Never wait for `.modal-captura-foto`: it only appears when the account requires a photo, and waiting for it hangs for 30 s.
7. **Jornada minimum** — Jornada = Saída − Entrada − Intervalo must be ≥ `JORNADA_MIN` (480 min). If the draw falls short, push the Saída to the minimum that closes the Jornada and notify. Never silently accept a short day.
8. **`/bater` confirms first** — it only executes after the inline Confirmar button within `BATER_CONFIRMACAO_SEGUNDOS` (30 s). No click means no punch. Scheduled Batidas do not ask for confirmation.
9. **Aviso 15 min per Batida** — every pending Batida schedules a separate notice task `AVISO_ANTECEDENCIA_MIN` minutes ahead. If the Batida is less than that away when (re)scheduled, the notice goes out immediately. It only sends if the Batida is still `pendente`. `/cancelar` cancels the notices too.
10. **Daily reminder** — `job_queue.run_daily` at `LEMBRETE_AGENDAR_HORARIO` on `LEMBRETE_AGENDAR_DIAS` (PTB maps `0=Sun..6=Sat`). It is suppressed when an Agendamento is already active for the day.
11. **Notices are silent** — reminder and Aviso use `disable_notification=True`. Execution, Falha, Perdida and cancelamento keep sound.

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
ENTRADA, SAIDA_ALMOCO, SAIDA      # HH:MM
VARIACAO_ENTRADA, VARIACAO_SAIDA_ALMOCO, VARIACAO_SAIDA  # minutes
ALMOCO_MIN, ALMOCO_MAX            # lunch duration range (minutes)
JORNADA_MIN                       # minimum worked minutes (480 = 8h)
SCHEDULER_DRY_RUN                 # optional: 1 blocks the punch POST in scheduled Batidas
LEMBRETE_AGENDAR_HABILITADO       # optional: 1 enables the daily reminder
LEMBRETE_AGENDAR_HORA             # optional: HH:MM (default 08:30)
LEMBRETE_AGENDAR_DIAS             # optional: 0=Sun..6=Sat (default 1,2,3,4,5)
AVISOS_HABILITADOS                # optional: 1 enables the pre-Batida notice
AVISO_ANTECEDENCIA_MIN            # optional: minutes before (default 15)
TZ=America/Sao_Paulo
```

Timezone is handled by setting `TZ` on the container, not by converting in code.

## Bot commands

| Command      | Effect |
|--------------|--------|
| `/agendar`   | Create today's Agendamento (4 Batidas with Variação drawn) |
| `/bater`     | Ask for inline confirmation within 30 s, then execute one Batida |
| `/status`    | List today's Batidas with their state (pending/executed/lost/simulated) |
| `/cancelar`  | Cancel all pending Batidas |
| `/ping`      | Reply `pong` (liveness check) |
| `/help`      | List commands |

## Notifications

Every state change sends a Telegram message: Agendamento created, Batida executed, Falha (login or site), Agendamento cancelled, Batida Perdida, dry-run simulation, Jornada adjustment, container startup.

Two notices are proactive and silent: the daily reminder (weekdays 08:30, asking whether to Agendar, with inline buttons) and the Aviso 15 min before each Batida (with the exact drawn time).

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

A local dry-run with `PLAYWRIGHT_CHANNEL=chrome` uses the system Chrome and does NOT validate the container's bundled Chromium. The Dockerfile installs the OS deps with `playwright install --with-deps chromium`; the CI `smoke` job launches the bundled Chromium; on the Pi, validate with `docker exec ponto-bot python -m ponto_bot.diagnostico` (dry-run, no punch).