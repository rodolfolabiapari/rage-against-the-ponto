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


def construir_mensagem_agendamento(batidas: list[dict]) -> str:
    linhas = [f"🕓 {b['tipo'].replace('_', ' ').title()} — {b['horario_agendado']}" for b in batidas]
    return f"Agendamento criado para hoje:\n" + "\n".join(linhas)


def construir_mensagem_execucao(tipo: str, horario: str, resultado: str) -> str:
    if resultado.startswith("sucesso"):
        return f"✅ {tipo.replace('_', ' ').title()} registrada às {horario}"
    return f"❌ Falha ao registrar {tipo.replace('_', ' ').title()}: {resultado}"


def construir_mensagem_perdida(batidas: list[dict]) -> str:
    linhas = [f"  ⏰ {b['tipo'].replace('_', ' ').title()} — {b['horario_agendado']}" for b in batidas]
    return "Batidas perdidas (container offline):\n" + "\n".join(linhas) + "\n\nRegistre manualmente no site."


def construir_mensagem_cancelamento(batidas: list[dict]) -> str:
    if not batidas:
        return "Nenhuma batida pendente para cancelar."
    linhas = [f"  ❌ {b['tipo'].replace('_', ' ').title()} — {b['horario_agendado']}" for b in batidas]
    return "Agendamentos cancelados:\n" + "\n".join(linhas)