from playwright.async_api import async_playwright, Page

from ponto_bot.config import config

SELECTORS = {
    "codigo_empregador": "#codigoEmpregador",
    "codigo_pin": "#codigoPin",
    "registrar": "#registraPonto",
    "cpf": "#cpf",
    "continuar": ".btnContinuar",
    "modal_captura": ".modal-captura-foto",
    "confirmar_ponto": "#btn-modal-confirm",
}


async def executar_batida() -> str:
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=True,
            args=[
                "--disable-gpu",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--use-fake-ui-for-media-stream",
            ],
        )
        context = await browser.new_context(
            permissions=[],
            locale="pt-BR",
            timezone_id="America/Sao_Paulo",
        )
        page = await context.new_page()

        try:
            await page.goto(config.SITE_URL, wait_until="networkidle")

            await page.fill(SELECTORS["codigo_empregador"], config.SITE_CODIGO_EMPREGADOR)
            await page.fill(SELECTORS["codigo_pin"], config.SITE_PIN)

            await page.click(SELECTORS["registrar"])

            cpf_form = page.locator(SELECTORS["cpf"])
            if await cpf_form.is_visible():
                if not config.SITE_CPF:
                    return "CPF exigido mas nao configurado (variavel SITE_CPF)"
                await page.fill(SELECTORS["cpf"], config.SITE_CPF)
                await page.click(SELECTORS["continuar"])

            await page.wait_for_selector(SELECTORS["modal_captura"], state="visible")

            await page.click(SELECTORS["confirmar_ponto"])

            await page.wait_for_timeout(3000)

            resultado = await _detectar_resultado(page)
            return resultado

        finally:
            await browser.close()


async def _detectar_resultado(page: Page) -> str:
    toast_success = page.locator(".toast-success")
    toast_error = page.locator(".toast-error")
    toast_info = page.locator(".toast-info, .toast-warning")

    for toast, prefix in [
        (toast_success, "sucesso"),
        (toast_error, "erro"),
        (toast_info, "info"),
    ]:
        if await toast.is_visible():
            texto = await toast.text_content() or ""
            return f"{prefix}: {texto.strip()}"

    body = page.locator("body")
    texto = (await body.text_content()) or ""
    if "sucesso" in texto.lower() or "registrado" in texto.lower():
        return "sucesso: Ponto registrado"
    if "erro" in texto.lower() or "não permitido" in texto.lower():
        return f"erro: {texto[:200]}"

    return "sucesso: Ponto registrado (sem confirmacao visual)"