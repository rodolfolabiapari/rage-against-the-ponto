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
    "simulada": "🧪",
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
        "🕐 ponto-bot\n\n"
        "/agendar — cria as 4 batidas de hoje: Entrada, Saída Almoço, Retorno e Saída\n"
        "/bater — registra um ponto agora (real)\n"
        "/status — mostra as batidas de hoje e o estado de cada uma\n"
        "/cancelar — cancela as batidas pendentes de hoje\n"
        "/ping — testa se o bot está online\n"
        "/help — esta mensagem\n\n"
        "Regras:\n"
        "• 1 agendamento por dia; /cancelar libera para refazer\n"
        "• Retorno = Saída Almoço + almoço (50–60 min)\n"
        "• Jornada mínima de 8h; a Saída é ajustada se necessário"
    )


async def comando_ping(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _autorizado(update):
        return
    await update.message.reply_text("pong")


async def executar_batida_wrapper(batida: dict, db, notifier):
    tipo = batida["tipo"]
    horario = batida["horario_agendado"]
    resultado = await executar_batida(dry_run=config.SCHEDULER_DRY_RUN)

    if resultado.startswith("sucesso"):
        status = "executada"
    elif resultado.startswith("dry-run"):
        status = "simulada"
    else:
        status = "falha"

    await db.atualizar_status(batida["id"], status)
    msg = construir_mensagem_execucao(tipo, horario, resultado)
    await notifier.send(msg)
