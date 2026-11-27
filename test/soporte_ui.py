"""Utilidades compartidas por las pruebas de interfaz por modulo."""

import re

from playwright.sync_api import Page, expect


def login(page: Page, credenciales) -> None:
    """Inicia sesion leyendo el CAPTCHA del DOM, sin desactivar nada."""
    page.goto('/auth/login')
    tiles = page.locator('.captcha-tile')
    expect(tiles).to_have_count(4)
    codigo = ''.join(texto.strip() for texto in tiles.all_text_contents())

    page.fill('#email', credenciales['email'])
    page.fill('#password', credenciales['password'])
    page.fill('#captcha_text', codigo)
    page.click('#btnLogin')
    page.wait_for_url(
        re.compile(r'/dashboard'),
        timeout=30_000,
        wait_until='domcontentloaded',
    )
