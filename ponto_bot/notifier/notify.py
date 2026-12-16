from telegram import Bot, InlineKeyboardMarkup

from ponto_bot.config import config

_bot: Bot | None = None

LIMITE_TELEGRAM = 3900


def truncar(texto: str, limite: int = LIMITE_TELEGRAM) -> str:
    if len(texto) <= limite:
        return texto
    return texto[: limite - 20].rstrip() + "\n… (truncado)"


def resumir_erro(erro) -> str:
    """Resume uma exceção longa (ex.: log do Chromium) para caber no Telegram."""
    texto = str(erro)
    linhas = [linha.strip() for linha in texto.splitlines() if linha.strip()]
    if not linhas:
        return "erro sem detalhes"

    resumo = [linhas[0]]
    for linha in linhas:
        if (
            "error while loading shared libraries" in linha
            or "cannot open shared object" in linha
        ):
            resumo.append(linha)
            break

    return truncar(" | ".join(dict.fromkeys(resumo)), 600)


async def start():
    global _bot
    _bot = Bot(token=config.TELEGRAM_BOT_TOKEN)
    me = await _bot.get_me()
    return me


async def send(
    message: str,
    *,
    silent: bool = False,
    reply_markup: InlineKeyboardMarkup | None = None,
):
    if _bot is None:
        raise RuntimeError("notifier nao iniciado")
    await _bot.send_message(
        chat_id=config.TELEGRAM_CHAT_ID,
        text=truncar(message),
        disable_notification=silent,
        reply_markup=reply_markup,
    )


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
    return f"❌ Falha ao registrar {nome}: {resumir_erro(resultado)}"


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


def construir_mensagem_lembrete_agendamento() -> str:
    return "🔔 Bom dia! Quer que eu agende as batidas de hoje?"


def construir_mensagem_aviso(tipo: str, horario: str, minutos: int) -> str:
    nome = _nome(tipo)
    if minutos <= 0:
        return f"⏰ Vou bater {nome} às {horario}."
    return f"⏰ Em {minutos} min vou bater {nome} às {horario}."
