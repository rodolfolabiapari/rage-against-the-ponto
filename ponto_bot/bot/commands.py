import datetime

from telegram import Update
from telegram.ext import ContextTypes

from ponto_bot import db as db_module
from ponto_bot.config import config
from ponto_bot.notifier.notify import construir_mensagem_execucao
from ponto_bot.browser.tangerino import executar_batida

STATUS_EMOJI = {
    "pendente": "⏳",
    "executada": "✅",
    "falha": "❌",
    "perdida": "⚠️",
    "cancelada": "🚫",
}


def _autorizado(update: Update) -> bool:
    chat = update.effective_chat
    return chat is not None and chat.id == config.TELEGRAM_CHAT_ID


async def comando_agendar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _autorizado(update):
        return
    engine = context.bot_data["engine"]
    msg = await engine.agendar()
    await update.message.reply_text(msg)


async def comando_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _autorizado(update):
        return
    data = db_module.hoje()
    batidas = await db_module.listar_batidas(data)
    if not batidas:
        await update.message.reply_text("Nenhum agendamento para hoje.")
        return
    linhas = [
        f"{STATUS_EMOJI.get(b['status'], '❓')} {b['tipo'].replace('_', ' ').title()} — {b['horario_agendado']} [{b['status']}]"
        for b in batidas
    ]
    await update.message.reply_text("Batidas de hoje:\n" + "\n".join(linhas))


async def comando_cancelar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _autorizado(update):
        return
    engine = context.bot_data["engine"]
    msg = await engine.cancelar()
    await update.message.reply_text(msg)


async def comando_bater(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _autorizado(update):
        return

    await update.message.reply_text("Executando batida...")
    try:
        resultado = await executar_batida()
    except Exception as e:  # noqa: BLE001 — qualquer erro vira Falha notificada
        resultado = f"falha: {e}"

    hora = datetime.datetime.now().strftime("%H:%M")
    if resultado.startswith("sucesso"):
        msg = f"✅ Ponto registrado às {hora} — {resultado}"
    else:
        msg = f"❌ Falha ao registrar às {hora} — {resultado}"
    await update.message.reply_text(msg)


async def comando_ajuda(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _autorizado(update):
        return
    await update.message.reply_text(
        "/agendar — Cria agendamento com as 4 batidas do dia\n"
        "/bater — Executa uma batida agora\n"
        "/status — Mostra batidas do dia com status\n"
        "/cancelar — Cancela todas as batidas pendentes do dia\n"
        "/ping — Testa se o bot está online\n"
        "/help — Mostra esta mensagem"
    )


async def comando_ping(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _autorizado(update):
        return
    await update.message.reply_text("pong")


async def executar_batida_wrapper(batida: dict, db, notifier):
    tipo = batida["tipo"]
    horario = batida["horario_agendado"]
    resultado = await executar_batida()
    status = "executada" if resultado.startswith("sucesso") else "falha"
    await db.atualizar_status(batida["id"], status)
    msg = construir_mensagem_execucao(tipo, horario, resultado)
    await notifier.send(msg)
