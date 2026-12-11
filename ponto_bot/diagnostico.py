"""Executa o fluxo de batida fora do Telegram.

Por padrão roda em dry-run: o POST de registro é bloqueado, então nenhum
ponto é batido. Use --real para registrar de verdade.
"""

import asyncio
import sys

from ponto_bot.browser.tangerino import executar_batida


def main() -> None:
    real = "--real" in sys.argv[1:]
    if real:
        print("MODO REAL: esta execucao vai registrar ponto.")
    else:
        print("MODO DRY-RUN: o POST de ponto sera bloqueado.")

    resultado = asyncio.run(executar_batida(dry_run=not real))
    print(resultado)
    raise SystemExit(0 if resultado.startswith(("sucesso", "dry-run")) else 1)


if __name__ == "__main__":
    main()
