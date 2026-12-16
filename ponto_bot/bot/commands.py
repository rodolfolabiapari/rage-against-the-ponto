import datetime
import logging
import secrets

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

from ponto_bot import db as db_module
from ponto_bot.config import config
from ponto_bot.notifier import notify
from ponto_bot.notifier.notify import (
    construir_mensagem_execucao,
    construir_mensagem_lembrete_agendamento,
    resumir_erro,
    truncar,
)
from ponto_bot.browser.tangerino import executar_batida

log = logging.getLogger(__name__)

STATUS_EMOJI = {
    "pendente": "⏳",
    "executada": "✅",
    "falha": "❌",
    "perdida": "⚠️",
    "cancelada": "🚫",
    "simulada": "🧪",
}

PENDENTES_BATER = "bater_pendentes"


def _autorizado(update: Update) -> bool:
    chat = update.effective_chat
    return chat is not None and chat.id == config.TELEGRAM_CHAT_ID


def _pendentes(context: ContextTypes.DEFAULT_TYPE) -> dict:
    return context.application.bot_data.setdefault(PENDENTES_BATER, {})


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

    segundos = config.BATER_CONFIRMACAO_SEGUNDOS
    token = secrets.token_urlsafe(8)
    _pendentes(context)[token] = {
        "chat_id": update.effective_chat.id,
        "expira": datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(seconds=segundos),
    }

    hora = db_module.agora().strftime("%H:%M")
    mensagem = await update.message.reply_text(
        f"Confirmar batida de ponto agora ({hora})? Você tem {segundos}s.",
        reply_markup=InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("Confirmar", callback_data=f"bater:ok:{token}"),
                    InlineKeyboardButton("Cancelar", callback_data=f"bater:no:{token}"),
                ]
            ]
        ),
    )

    if context.job_queue is not None:
        context.job_queue.run_once(
            _expirar_bater,
            when=segundos,
            data={
                "token": token,
                "chat_id": mensagem.chat_id,
                "message_id": mensagem.message_id,
            },
            name=f"bater-exp-{token}",
        )


async def _expirar_bater(context: ContextTypes.DEFAULT_TYPE):
    dados = context.job.data
    if _pendentes(context).pop(dados["token"], None) is None:
        return

    try:
        await context.bot.edit_message_text(
            chat_id=dados["chat_id"],
            message_id=dados["message_id"],
            text="⌛ Confirmação expirou — nenhum ponto foi registrado.",
        )
    except Exception:  # a mensagem pode já ter sido editada/apagada
        log.debug("nao foi possivel editar a mensagem expirada", exc_info=True)


async def confirmar_bater(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.message is None or query.message.chat_id != config.TELEGRAM_CHAT_ID:
        return

    try:
        _, acao, token = (query.data or "").split(":")
    except ValueError:
        return

    pendentes = _pendentes(context)
    dados = pendentes.pop(token, None)
    if dados is None or datetime.datetime.now(datetime.timezone.utc) > dados["expira"]:
        await _editar(query, "⌛ Confirmação expirada — nenhum ponto foi registrado.")
        return

    if acao == "no":
        await _editar(query, "❌ Batida cancelada — nenhum ponto foi registrado.")
        return

    await _editar(query, "Executando batida...")
    try:
        resultado = await executar_batida()
    except Exception as e:  # noqa: BLE001 — qualquer erro vira Falha notificada
        log.exception("falha na batida manual")
        resultado = f"falha: {e}"

    hora = db_module.agora().strftime("%H:%M")
    if resultado.startswith("sucesso"):
        msg = f"✅ Ponto registrado às {hora} — {resultado}"
    else:
        msg = f"❌ Falha ao registrar às {hora} — {resumir_erro(resultado)}"
    await _editar(query, msg)


async def _editar(query, texto: str):
    try:
        await query.edit_message_text(truncar(texto))
    except Exception:  # mensagem ja editada ou muito antiga
        log.warning("nao foi possivel editar a mensagem da confirmacao", exc_info=True)


async def comando_ajuda(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _autorizado(update):
        return
    segundos = config.BATER_CONFIRMACAO_SEGUNDOS
    await update.message.reply_text(
        "🕐 ponto-bot\n\n"
        "/agendar — cria as 4 batidas de hoje: Entrada, Saída Almoço, Retorno e Saída\n"
        f"/bater — pede confirmação em {segundos}s e registra um ponto\n"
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


async def enviar_lembrete_agendamento(context: ContextTypes.DEFAULT_TYPE):
    """Callback do job diário: pergunta se o usuário quer agendar hoje."""
    if not config.LEMBRETE_AGENDAR_HABILITADO:
        return

    if context.application.bot_data.get("engine") is None:
        return

    hoje = db_module.hoje()
    if await db_module.tem_agendamento_hoje(hoje):
        return

    await notify.send(
        construir_mensagem_lembrete_agendamento(),
        silent=True,
        reply_markup=InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        "Agendar agora", callback_data=f"lembrete:agendar:{hoje}"
                    ),
                    InlineKeyboardButton(
                        "Hoje não", callback_data=f"lembrete:nao:{hoje}"
                    ),
                ]
            ]
        ),
    )


async def lembrete_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.message is None or query.message.chat_id != config.TELEGRAM_CHAT_ID:
        return

    try:
        _, acao, data = (query.data or "").split(":")
    except ValueError:
        return

    if data != db_module.hoje():
        await _editar(query, "⌛ Lembrete antigo — peça um novo.")
        return

    engine = context.bot_data["engine"]
    if acao == "nao":
        await _editar(query, "Ok, sem agendamento hoje. 👍")
        return

    if acao != "agendar":
        return

    await _editar(query, "Agendando...")
    msg = await engine.agendar()
    await _editar(query, msg)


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
