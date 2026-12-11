import asyncio
import datetime
import random
from typing import Callable

from ponto_bot.config import config

TIPOS = ["entrada", "saida_almoco", "retorno_almoco", "saida"]

HORARIOS_BASE = {
    "entrada": config.ENTRADA,
    "saida_almoco": config.SAIDA_ALMOCO,
    "retorno_almoco": config.RETORNO_ALMOCO,
    "saida": config.SAIDA,
}

VARIACOES = {
    "entrada": config.VARIACAO_ENTRADA,
    "saida_almoco": config.VARIACAO_SAIDA_ALMOCO,
    "retorno_almoco": config.VARIACAO_RETORNO_ALMOCO,
    "saida": config.VARIACAO_SAIDA,
}


class Engine:
    def __init__(self, db, notifier, executar_batida_fn: Callable):
        self._db = db
        self._notifier = notifier
        self._executar_batida = executar_batida_fn
        self._tasks: dict[int, asyncio.Task] = {}

    async def agendar(self) -> str:
        hoje = self._db.hoje()

        if await self._db.tem_agendamento_hoje(hoje):
            msg = "⚠️ Já existe um agendamento para hoje. Use /cancelar primeiro se quiser refazer."
            return msg

        batidas = []
        for tipo in TIPOS:
            hh, mm = map(int, HORARIOS_BASE[tipo].split(":"))
            variacao = VARIACOES[tipo]
            offset = random.randint(-variacao, variacao)
            total_min = hh * 60 + mm + offset
            total_min = max(0, min(total_min, 24 * 60 - 1))
            hora = f"{total_min // 60:02d}:{total_min % 60:02d}"
            batidas.append({"tipo": tipo, "data": hoje, "horario_agendado": hora})

        batidas = await self._db.criar_agendamento(batidas)
        msg = self._notifier.construir_mensagem_agendamento(batidas)
        await self._notifier.send(msg)

        for b in batidas:
            await self._agendar_task(b)

        return msg

    async def carregar_pendentes(self):
        hoje = self._db.hoje()
        agora = self._db.agora_hhmm()

        perdidas = await self._db.marcar_vencidas(hoje, agora)
        if perdidas:
            msg = self._notifier.construir_mensagem_perdida(perdidas)
            await self._notifier.send(msg)

        pendentes = await self._db.listar_batidas(hoje)
        for b in pendentes:
            if b["status"] == "pendente" and b["horario_agendado"] >= agora:
                await self._agendar_task(b)

    async def cancelar(self) -> str:
        hoje = self._db.hoje()
        canceladas = await self._db.cancelar_pendentes(hoje)
        for b in canceladas:
            task = self._tasks.pop(b["id"], None)
            if task and not task.done():
                task.cancel()

        msg = self._notifier.construir_mensagem_cancelamento(canceladas)
        await self._notifier.send(msg)
        return msg

    async def _agendar_task(self, batida: dict):
        hoje = self._db.hoje()
        dt_str = f"{hoje} {batida['horario_agendado']}:00"
        alvo = datetime.datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S")
        alvo = alvo.replace(tzinfo=None)
        agora = datetime.datetime.now().replace(tzinfo=None)
        segundos = (alvo - agora).total_seconds()

        if segundos <= 0:
            return

        async def esperar_e_executar():
            try:
                await asyncio.sleep(segundos)
                await self._executar_batida(batida, self._db, self._notifier)
            except asyncio.CancelledError:
                pass
            except Exception as e:
                await self._db.atualizar_status(batida["id"], "falha")
                msg = self._notifier.construir_mensagem_execucao(
                    batida["tipo"], batida["horario_agendado"], f"falha: {e}"
                )
                await self._notifier.send(msg)
            finally:
                self._tasks.pop(batida["id"], None)

        task = asyncio.create_task(esperar_e_executar())
        self._tasks[batida["id"]] = task