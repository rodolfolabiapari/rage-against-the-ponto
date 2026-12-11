import json
import time

from playwright.async_api import Page, async_playwright

from ponto_bot.config import config

SELECTORS = {
    "codigo_empregador": "#codigoEmpregador",
    "codigo_pin": "#codigoPin",
    "registrar": "#registraPonto",
    "cpf": "#cpf",
    "continuar": ".btnContinuar",
    "form_segunda_etapa": "#formValidacaoSegundaEtapa",
    "modal_captura": ".modal-captura-foto",
    "confirmar_ponto": "#btn-modal-confirm",
    "modal_autorizacao": ".modal-solicata-autorizacao",
    "captcha": "#captcha",
}

POST_PONTO = "**/pontoWS/**"


async def executar_batida(dry_run: bool = False) -> str:
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=config.HEADLESS,
            channel=config.CHANNEL,
            args=[
                "--disable-gpu",
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ],
        )
        context = await browser.new_context(
            permissions=[],
            locale="pt-BR",
            timezone_id="America/Sao_Paulo",
            viewport={"width": 1280, "height": 720},
        )
        page = await context.new_page()

        try:
            await page.goto(config.SITE_URL, wait_until="domcontentloaded", timeout=config.TIMEOUT_MS)
            await page.wait_for_selector(SELECTORS["registrar"], state="visible", timeout=config.TIMEOUT_MS)
            # $(document).ready() do site precisa ter rodado antes do clique.
            await page.wait_for_timeout(1000)

            await page.fill(SELECTORS["codigo_empregador"], config.SITE_CODIGO_EMPREGADOR)
            await page.fill(SELECTORS["codigo_pin"], config.SITE_PIN)

            estado: dict[str, str | None] = {"post": None}
            if dry_run:
                await page.route(POST_PONTO, _bloquear_post(estado))

            await page.click(SELECTORS["registrar"])
            return await _aguardar_resultado(page, estado)

        finally:
            await browser.close()


def _bloquear_post(estado: dict[str, str | None]):
    async def handler(route):
        print(f"[dry-run] interceptado: {route.request.url}", flush=True)
        estado["post"] = route.request.post_data
        await route.abort()

    return handler


async def _aguardar_resultado(page: Page, estado: dict[str, str | None]) -> str:
    limite = time.monotonic() + config.TIMEOUT_MS / 1000
    cpf_enviado = False

    while time.monotonic() < limite:
        if estado.get("post") is not None:
            return _resumo_dry_run(estado["post"])

        for seletor, prefixo in (
            (".toast-success", "sucesso"),
            (".toast-error", "erro"),
            (".toast-warning", "aviso"),
        ):
            texto = await _texto_visivel(page, seletor)
            if texto is not None:
                # O toast do POST bloqueado pode aparecer durante o await
                # acima; nesse caso o resumo do dry-run tem prioridade.
                if estado.get("post") is not None:
                    return _resumo_dry_run(estado["post"])
                return f"{prefixo}: {texto}".strip()

        if await _visivel(page, SELECTORS["modal_autorizacao"]):
            return "falha: dispositivo nao autorizado — solicite aprovacao no site"
        if await _visivel(page, SELECTORS["modal_captura"]):
            return "falha: conta exige foto e nao ha camera disponivel"
        if await _visivel(page, SELECTORS["captcha"]):
            return "falha: captcha exigido — resolva manualmente no site"

        if not cpf_enviado and await _visivel(page, SELECTORS["form_segunda_etapa"]):
            if not config.SITE_CPF:
                return "falha: CPF exigido e SITE_CPF nao configurado"
            await page.fill(SELECTORS["cpf"], config.SITE_CPF)
            await page.click(SELECTORS["continuar"])
            cpf_enviado = True

        await page.wait_for_timeout(250)

    return "falha: tempo esgotado aguardando o site responder"


async def _loc_visivel(page: Page, seletor: str):
    locator = page.locator(seletor)
    for i in range(await locator.count()):
        item = locator.nth(i)
        if await item.is_visible():
            return item
    return None


async def _visivel(page: Page, seletor: str) -> bool:
    return await _loc_visivel(page, seletor) is not None


async def _texto_visivel(page: Page, seletor: str) -> str | None:
    item = await _loc_visivel(page, seletor)
    if item is None:
        return None
    return (await item.text_content() or "").strip()


def _resumo_dry_run(post_data: str | None) -> str:
    if not post_data:
        return "dry-run: fluxo chegou ao POST (corpo vazio)"

    try:
        corpo = json.loads(post_data)
    except json.JSONDecodeError:
        return "dry-run: fluxo chegou ao POST (corpo ilegivel)"

    foto = bool(corpo.get("foto"))
    geo = corpo.get("latitude") is not None and corpo.get("longitude") is not None
    recaptcha = bool(corpo.get("recaptcha"))

    return (
        "dry-run: fluxo chegou ao POST e foi bloqueado — "
        f"foto={'sim' if foto else 'nao'}, geo={'sim' if geo else 'nao'}, "
        f"recaptcha={'sim' if recaptcha else 'nao'}"
    )
