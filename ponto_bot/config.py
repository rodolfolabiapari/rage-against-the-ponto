import os


class Config:
    SITE_CODIGO_EMPREGADOR: str = os.environ["SITE_CODIGO_EMPREGADOR"]
    SITE_PIN: str = os.environ["SITE_PIN"]
    SITE_CPF: str | None = os.environ.get("SITE_CPF")

    TELEGRAM_BOT_TOKEN: str = os.environ["TELEGRAM_BOT_TOKEN"]
    TELEGRAM_CHAT_ID: int = int(os.environ["TELEGRAM_CHAT_ID"])

    ENTRADA: str = os.environ["ENTRADA"]
    SAIDA_ALMOCO: str = os.environ["SAIDA_ALMOCO"]
    RETORNO_ALMOCO: str = os.environ["RETORNO_ALMOCO"]
    SAIDA: str = os.environ["SAIDA"]

    VARIACAO_ENTRADA: int = int(os.environ.get("VARIACAO_ENTRADA", "5"))
    VARIACAO_SAIDA_ALMOCO: int = int(os.environ.get("VARIACAO_SAIDA_ALMOCO", "3"))
    VARIACAO_RETORNO_ALMOCO: int = int(os.environ.get("VARIACAO_RETORNO_ALMOCO", "3"))
    VARIACAO_SAIDA: int = int(os.environ.get("VARIACAO_SAIDA", "5"))

    SITE_URL: str = "https://app.tangerino.com.br/Tangerino/pages/baterPonto/wicket:pageMapName/wicket-0"

    DB_PATH: str = os.environ.get("DB_PATH", "/data/pontobot.db")


config = Config()