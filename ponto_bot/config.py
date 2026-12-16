import datetime
import os

from dotenv import load_dotenv

load_dotenv()


def _flag(nome: str, default: str = "0") -> bool:
    return os.environ.get(nome, default).strip().lower() in {"1", "true", "yes", "on"}


def _dias(nome: str, default: str) -> tuple[int, ...]:
    """Dias da semana no mapeamento do PTB: 0=domingo .. 6=sabado."""
    bruto = os.environ.get(nome, default).strip()
    if not bruto:
        return ()
    valores: list[int] = []
    for parte in bruto.split(","):
        parte = parte.strip()
        if not parte:
            continue
        valor = int(parte)
        if not 0 <= valor <= 6:
            raise ValueError(f"{nome}: dia invalido {valor} (0=domingo..6=sabado)")
        valores.append(valor)
    return tuple(valores)


def _hora(nome: str, default: str) -> datetime.time:
    bruto = os.environ.get(nome, default).strip()
    hh, mm = map(int, bruto.split(":"))
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        raise ValueError(f"{nome}: hora invalida {bruto} (use HH:MM)")
    return datetime.time(hour=hh, minute=mm)


class Config:
    SITE_CODIGO_EMPREGADOR: str = os.environ["SITE_CODIGO_EMPREGADOR"]
    SITE_PIN: str = os.environ["SITE_PIN"]
    SITE_CPF: str | None = os.environ.get("SITE_CPF") or None

    TELEGRAM_BOT_TOKEN: str = os.environ["TELEGRAM_BOT_TOKEN"]
    TELEGRAM_CHAT_ID: int = int(os.environ["TELEGRAM_CHAT_ID"])

    ENTRADA: str = os.environ["ENTRADA"]
    SAIDA_ALMOCO: str = os.environ["SAIDA_ALMOCO"]
    SAIDA: str = os.environ["SAIDA"]

    VARIACAO_ENTRADA: int = int(os.environ.get("VARIACAO_ENTRADA", "3"))
    VARIACAO_SAIDA_ALMOCO: int = int(os.environ.get("VARIACAO_SAIDA_ALMOCO", "10"))
    VARIACAO_SAIDA: int = int(os.environ.get("VARIACAO_SAIDA", "5"))

    # Intervalo de almoço: o Retorno é derivado da Saída Almoço + Intervalo.
    ALMOCO_MIN: int = int(os.environ.get("ALMOCO_MIN", "50"))
    ALMOCO_MAX: int = int(os.environ.get("ALMOCO_MAX", "60"))
    JORNADA_MIN: int = int(os.environ.get("JORNADA_MIN", "480"))

    SITE_URL: str = os.environ.get(
        "SITE_URL",
        "https://app.tangerino.com.br/Tangerino/pages/baterPonto/wicket:pageMapName/wicket-0",
    )

    DB_PATH: str = os.environ.get("DB_PATH", "./data/pontobot.db")
    HEADLESS: bool = _flag("HEADLESS", "1")
    TIMEOUT_MS: int = int(os.environ.get("TIMEOUT_MS", "30000"))
    # "chrome" usa o Chrome instalado; vazio usa o Chromium do Playwright.
    CHANNEL: str | None = os.environ.get("PLAYWRIGHT_CHANNEL", "chrome") or None
    # Executa o fluxo do scheduler com o POST de registro bloqueado.
    SCHEDULER_DRY_RUN: bool = _flag("SCHEDULER_DRY_RUN", "0")
    # Janela de confirmação do /bater antes de descartar o pedido.
    BATER_CONFIRMACAO_SEGUNDOS: int = int(
        os.environ.get("BATER_CONFIRMACAO_SEGUNDOS", "30")
    )

    # Lembrete diário (job_queue do Telegram) perguntando se quer agendar.
    LEMBRETE_AGENDAR_HABILITADO: bool = _flag("LEMBRETE_AGENDAR_HABILITADO", "1")
    LEMBRETE_AGENDAR_HORARIO: datetime.time = _hora(
        "LEMBRETE_AGENDAR_HORA", "08:30"
    )
    LEMBRETE_AGENDAR_DIAS: tuple[int, ...] = _dias(
        "LEMBRETE_AGENDAR_DIAS", "1,2,3,4,5"
    )

    # Aviso silencioso antes de cada Batida.
    AVISOS_HABILITADOS: bool = _flag("AVISOS_HABILITADOS", "1")
    AVISO_ANTECEDENCIA_MIN: int = int(os.environ.get("AVISO_ANTECEDENCIA_MIN", "15"))


config = Config()
