import asyncio
import logging
import os

from telegram import BotCommand
from telegram.ext import Application, CallbackQueryHandler, CommandHandler

from ponto_bot.config import config
from ponto_bot import db as db_module
from ponto_bot.notifier import notify
from ponto_bot.scheduler.engine import Engine
from ponto_bot.bot.commands import (
    comando_agendar,
    comando_cancelar,
    comando_ajuda,
    comando_status,
    comando_bater,
    comando_ping,
    confirmar_bater,
    enviar_lembrete_agendamento,
    executar_batida_wrapper,
    lembrete_callback,
)

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
log = logging.getLogger(__name__)

# httpx loga a URL completa das requisições, incluindo o token do bot.
for _nome in ("httpx", "httpcore"):
    logging.getLogger(_nome).setLevel(logging.WARNING)


async def post_init(app: Application):
    diretorio = os.path.dirname(config.DB_PATH)
    if diretorio:
        os.makedirs(diretorio, exist_ok=True)

    await app.bot.set_my_commands(
        [
            BotCommand("agendar", "Cria as 4 batidas de hoje"),
            BotCommand("bater", "Registra um ponto agora"),
            BotCommand("status", "Mostra as batidas de hoje"),
            BotCommand("cancelar", "Cancela as batidas pendentes"),
            BotCommand("ping", "Testa se o bot está online"),
            BotCommand("help", "Mostra a ajuda"),
        ]
    )

    await db_module.init_db()
    await notify.start()
    log.info("Notifier iniciado; banco em %s", config.DB_PATH)

    engine = Engine(db_module, notify, executar_batida_wrapper)
    app.bot_data["engine"] = engine

    await engine.carregar_pendentes()
    log.info("Batidas pendentes carregadas")

    job_queue = app.job_queue
    if job_queue is None:
        log.warning(
            "job_queue indisponivel; lembrete das %s nao sera agendado",
            config.LEMBRETE_AGENDAR_HORARIO,
        )
    else:
        job_queue.run_daily(
            enviar_lembrete_agendamento,
            time=config.LEMBRETE_AGENDAR_HORARIO.replace(tzinfo=db_module.TZ),
            days=config.LEMBRETE_AGENDAR_DIAS,
            name="lembrete-agendamento",
        )

    await notify.send("🤖 Bot iniciado")


def main():
    app = (
        Application.builder()
        .token(config.TELEGRAM_BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    app.add_handler(CommandHandler("agendar", comando_agendar))
    app.add_handler(CommandHandler("bater", comando_bater))
    app.add_handler(CallbackQueryHandler(confirmar_bater, pattern=r"^bater:(ok|no):"))
    app.add_handler(
        CallbackQueryHandler(lembrete_callback, pattern=r"^lembrete:(agendar|nao):")
    )
    app.add_handler(CommandHandler("status", comando_status))
    app.add_handler(CommandHandler("cancelar", comando_cancelar))
    app.add_handler(CommandHandler(["help", "ajuda", "start"], comando_ajuda))
    app.add_handler(CommandHandler("ping", comando_ping))

    log.info("Iniciando polling...")
    app.run_polling(allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    main()
