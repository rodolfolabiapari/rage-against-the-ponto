import asyncio
import datetime
import logging
import math
import random
from typing import Callable

from ponto_bot.config import config

log = logging.getLogger(__name__)

TIPOS = ["entrada", "saida_almoco", "retorno_almoco", "saida"]


def _minutos(hhmm: str) -> int:
    hh, mm = map(int, hhmm.split(":"))
    return hh * 60 + mm


def _hhmm(total: int) -> str:
    total = max(0, min(total, 24 * 60 - 1))
    return f"{total // 60:02d}:{total % 60:02d}"


def sortear_batidas(
    hoje: str, rng: random.Random | None = None
) -> tuple[list[dict], int, int, bool]:
    """Sorteia as 4 Batidas do dia.

    Retorna (batidas, intervalo, jornada, ajustada). O Retorno é derivado da
    Saída Almoço + Intervalo; se a Jornada ficar abaixo do mínimo, a Saída é
    empurrada e ``ajustada`` vira True.
    """
    rng = rng or random

    entrada = _minutos(config.ENTRADA) + rng.randint(
        -config.VARIACAO_ENTRADA, config.VARIACAO_ENTRADA
    )
    saida_almoco = _minutos(config.SAIDA_ALMOCO) + rng.randint(
        -config.VARIACAO_SAIDA_ALMOCO, config.VARIACAO_SAIDA_ALMOCO
    )
    intervalo = rng.randint(config.ALMOCO_MIN, config.ALMOCO_MAX)
    retorno = saida_almoco + intervalo
    saida = _minutos(config.SAIDA) + rng.randint(
        -config.VARIACAO_SAIDA, config.VARIACAO_SAIDA
    )

    jornada = saida - entrada - intervalo
    ajustada = False
    if jornada < config.JORNADA_MIN:
        saida = entrada + config.JORNADA_MIN + intervalo
        ajustada = True

    saida = max(0, min(saida, 24 * 60 - 1))
    jornada = saida - entrada - intervalo

    batidas = [
        {"tipo": "entrada", "data": hoje, "horario_agendado": _hhmm(entrada)},
        {"tipo": "saida_almoco", "data": hoje, "horario_agendado": _hhmm(saida_almoco)},
        {"tipo": "retorno_almoco", "data": hoje, "horario_agendado": _hhmm(retorno)},
        {"tipo": "saida", "data": hoje, "horario_agendado": _hhmm(saida)},
    ]
    return batidas, intervalo, jornada, ajustada


class Engine:
    def __init__(self, db, notifier, executar_batida_fn: Callable):
        self._db = db
        self._notifier = notifier
        self._executar_batida = executar_batida_fn
        self._tasks: dict[int, asyncio.Task] = {}
        self._avisos: dict[int, asyncio.Task] = {}

    async def agendar(self) -> str:
        hoje = self._db.hoje()

        if await self._db.tem_agendamento_hoje(hoje):
            return "⚠️ Já existe um agendamento para hoje. Se ainda houver batidas pendentes, use /cancelar para refazer."

        batidas, intervalo, jornada, ajustada = sortear_batidas(hoje)

        agora = self._db.agora()
        agora_min = agora.hour * 60 + agora.minute
        for b in batidas:
            if _minutos(b["horario_agendado"]) <= agora_min:
                b["status"] = "perdida"

        batidas = await self._db.criar_agendamento(batidas)
        msg = self._notifier.construir_mensagem_agendamento(
            batidas, intervalo=intervalo, jornada=jornada, ajustada=ajustada
        )

        for b in batidas:
            if b["status"] == "pendente":
                await self._agendar_task(b)
                await self._agendar_aviso(b)

        return msg

    async def carregar_pendentes(self):
        hoje = self._db.hoje()
        agora = self._db.agora_hhmm()

        antigas = await self._db.marcar_anteriores_perdidas(hoje)
        if antigas:
            await self._notifier.send(self._notifier.construir_mensagem_perdida(antigas))

        perdidas = await self._db.marcar_vencidas(hoje, agora)
        if perdidas:
            await self._notifier.send(self._notifier.construir_mensagem_perdida(perdidas))

        pendentes = await self._db.listar_batidas(hoje)
        for b in pendentes:
            if b["status"] == "pendente" and b["horario_agendado"] > agora:
                await self._agendar_task(b)
                await self._agendar_aviso(b)

    async def cancelar(self) -> str:
        hoje = self._db.hoje()
        canceladas = await self._db.cancelar_pendentes(hoje)
        for b in canceladas:
            task = self._tasks.pop(b["id"], None)
            if task and not task.done():
                task.cancel()
            aviso = self._avisos.pop(b["id"], None)
            if aviso and not aviso.done():
                aviso.cancel()

        return self._notifier.construir_mensagem_cancelamento(canceladas)

    def _horario_batida(self, batida: dict) -> datetime.datetime:
        dt_str = f"{batida['data']} {batida['horario_agendado']}:00"
        return datetime.datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S").replace(
            tzinfo=self._db.agora().tzinfo
        )

    async def _agendar_task(self, batida: dict):
        agora = self._db.agora()
        alvo = self._horario_batida(batida)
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
                log.exception("falha na execucao da %s", batida["tipo"])
                await self._db.atualizar_status(batida["id"], "falha")
                msg = self._notifier.construir_mensagem_execucao(
                    batida["tipo"], batida["horario_agendado"], f"falha: {e}"
                )
                try:
                    await self._notifier.send(msg)
                except Exception:
                    log.exception(
                        "falha ao notificar a Falha da %s", batida["tipo"]
                    )
            finally:
                self._tasks.pop(batida["id"], None)

        task = asyncio.create_task(esperar_e_executar())
        self._tasks[batida["id"]] = task

    async def _agendar_aviso(self, batida: dict):
        if not config.AVISOS_HABILITADOS:
            return

        agora = self._db.agora()
        alvo = self._horario_batida(batida)
        if alvo <= agora:
            return

        alvo_aviso = alvo - datetime.timedelta(minutes=config.AVISO_ANTECEDENCIA_MIN)

        async def esperar_e_aviso():
            try:
                segundos = (alvo_aviso - agora).total_seconds()
                if segundos > 0:
                    await asyncio.sleep(segundos)
                await self._enviar_aviso(batida)
            except asyncio.CancelledError:
                pass
            except Exception:
                log.exception("falha no aviso da %s", batida["tipo"])
            finally:
                self._avisos.pop(batida["id"], None)

        task = asyncio.create_task(esperar_e_aviso())
        self._avisos[batida["id"]] = task

    async def _enviar_aviso(self, batida: dict):
        atual = await self._db.buscar_batida(batida["id"])
        if atual is None or atual["status"] != "pendente":
            return

        agora = self._db.agora()
        alvo = self._horario_batida(atual)
        minutos = max(1, math.ceil((alvo - agora).total_seconds() / 60))
        msg = self._notifier.construir_mensagem_aviso(
            atual["tipo"], atual["horario_agendado"], minutos
        )
        await self._notifier.send(msg, silent=True)
