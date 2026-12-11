from telegram import Bot

from ponto_bot.config import config

_bot: Bot | None = None


async def start():
    global _bot
    _bot = Bot(token=config.TELEGRAM_BOT_TOKEN)
    me = await _bot.get_me()
    return me


async def send(message: str):
    if _bot is None:
        raise RuntimeError("notifier nao iniciado")
    await _bot.send_message(chat_id=config.TELEGRAM_CHAT_ID, text=message)


def _nome(tipo: str) -> str:
    return tipo.replace("_", " ").title()


def construir_mensagem_agendamento(
    batidas: list[dict],
    intervalo: int | None = None,
    jornada: int | None = None,
    ajustada: bool = False,
) -> str:
    linhas = []
    for b in batidas:
        emoji = "⚠️" if b.get("status") == "perdida" else "🕓"
        linhas.append(f"{emoji} {_nome(b['tipo'])} — {b['horario_agendado']}")

    msg = "Agendamento criado para hoje:\n" + "\n".join(linhas)

    if intervalo is not None:
        msg += f"\n\n🍽️ Intervalo: {intervalo} min"
    if jornada is not None:
        msg += f"\n⏱️ Jornada: {jornada // 60}h{jornada % 60:02d}"
    if ajustada:
        msg += "\n⚠️ Saída ajustada para garantir a jornada mínima."

    perdidas = [b for b in batidas if b.get("status") == "perdida"]
    if perdidas:
        msg += "\n\n⚠️ Já passaram e não serão executadas: " + ", ".join(
            _nome(b["tipo"]) for b in perdidas
        )

    return msg


def construir_mensagem_execucao(tipo: str, horario: str, resultado: str) -> str:
    nome = _nome(tipo)
    if resultado.startswith("sucesso"):
        return f"✅ {nome} registrada às {horario}"
    if resultado.startswith("dry-run"):
        return f"🧪 [dry-run] {nome} — {horario}: fluxo ok, ponto não registrado"
    return f"❌ Falha ao registrar {nome}: {resultado}"


def construir_mensagem_perdida(batidas: list[dict]) -> str:
    linhas = [f"  ⏰ {_nome(b['tipo'])} — {b['horario_agendado']}" for b in batidas]
    return (
        "Batidas perdidas (não executadas):\n"
        + "\n".join(linhas)
        + "\n\nRegistre manualmente no site."
    )


def construir_mensagem_cancelamento(batidas: list[dict]) -> str:
    if not batidas:
        return "Nenhuma batida pendente para cancelar."
    linhas = [f"  ❌ {_nome(b['tipo'])} — {b['horario_agendado']}" for b in batidas]
    return "Agendamentos cancelados:\n" + "\n".join(linhas)
