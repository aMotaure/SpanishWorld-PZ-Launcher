"""Recorre todas las pantallas con datos simulados en Edge oculto y guarda capturas y una hoja de contacto.
Uso: .venv/Scripts/python ui/tests/recorrido.py <carpeta_salida>"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
errors, shots = [], []
VIEWS = ["home", "install", "repair", "server", "community", "account", "support"]
SECTIONS = ["map", "ranking", "profile", "rules", "suggestions"]
VIEWPORTS = [{"width": 1100, "height": 752}, {"width": 1920, "height": 1080}, {"width": 2560, "height": 1440}]

OVERFLOW = """() => {
  const bad = [];
  for (const el of document.querySelectorAll('#app *')) {
    const s = getComputedStyle(el);
    if (!el.clientWidth || s.display === 'inline') continue;
    const scrolls = /(auto|scroll)/.test(s.overflowX + s.overflowY);
    if (!scrolls && s.overflow !== 'hidden' && el.scrollWidth - el.clientWidth > 3) bad.push('ancho ' + el.className);
    if (s.overflowY === 'hidden' && el.scrollHeight - el.clientHeight > 6 && el.textContent.trim()) bad.push('cortado ' + el.className);
  }
  return [...new Set(bad)].slice(0, 8);
}"""

with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True, args=["--allow-file-access-from-files"])
    page = browser.new_page(viewport=VIEWPORTS[0])
    page.on("requestfailed", lambda r: errors.append("falta " + r.url.split("/ui/")[-1][:80]))
    page.on("pageerror", lambda exc: errors.append(str(exc)[:200]))
    page.on("console", lambda msg: errors.append(msg.text[:200]) if msg.type == "error" else None)
    page.goto((root / "index.html").as_uri())
    page.wait_for_timeout(1500)

    def snap(name):
        page.wait_for_timeout(700)
        target = out / f"{name}.png"
        page.screenshot(path=str(target))
        shots.append(target)
        issues = page.evaluate(OVERFLOW)
        if "[object " in page.inner_text("body"):
            print(name, "-> hay un [object HTML...] en pantalla")
        if issues:
            print(name, "->", issues)

    snap("00_bienvenida")
    if page.locator("#enter-launcher").count():
        page.locator("#enter-launcher").click()
    page.wait_for_timeout(800)
    page.evaluate("() => { const o = document.getElementById('overlay'); if (o) o.remove(); }")
    snap("01_home")
    page.goto((root / "index.html").as_uri() + "?ready=1")
    page.wait_for_timeout(1200)
    page.evaluate("() => { for (const id of ['overlay']) { const o = document.getElementById(id); if (o) o.remove(); } }")
    if page.locator("#enter-launcher").count():
        page.locator("#enter-launcher").click()
        page.wait_for_timeout(900)
        page.evaluate("() => { const o = document.getElementById('overlay'); if (o) o.remove(); }")
    snap("01_home_listo")  # hasAccount
    for view in VIEWS[1:]:
        tab = page.locator(f'[data-view="{view}"]')
        if not tab.count():
            print("sin pestaña", view)
            continue
        tab.first.click()
        if view == "community":
            buttons = page.locator(".community__nav button")
            for i in range(buttons.count()):
                page.locator(".community__nav button").nth(i).click()
                snap(f"05_com_{i}_{SECTIONS[i] if i < len(SECTIONS) else i}")
        else:
            snap(f"{VIEWS.index(view) + 1:02d}_{view}")
    for viewport in VIEWPORTS[1:]:
        width, height = viewport["width"], viewport["height"]
        page.set_viewport_size(viewport)
        for view in VIEWS:
            page.locator(f'[data-view="{view}"]').first.click()
            if view == "community":
                page.locator(".community__nav button").nth(2).click()
            snap(f"08_{width}x{height}_{view}")
    page.set_viewport_size({"width": 1100, "height": 752})
    page.locator("#lang-en").click() if page.locator("#lang-en").count() else page.get_by_text("EN", exact=True).click()
    page.wait_for_timeout(900)
    for view in ("home", "server", "support", "community"):
        page.locator(f'[data-view="{view}"]').first.click()
        snap(f"09_en_{view}")
    browser.close()

thumbs = [Image.open(s).resize((550, 350), Image.LANCZOS) for s in shots]
for sheet in range(0, len(thumbs), 6):
    group = thumbs[sheet:sheet + 6]
    board = Image.new("RGB", (1110, 3 * 370), (200, 200, 200))
    draw = ImageDraw.Draw(board)
    for i, image in enumerate(group):
        x, y = (i % 2) * 560, (i // 2) * 370
        board.paste(image, (x, y + 20))
        draw.text((x + 4, y + 4), shots[sheet + i].stem, fill=(0, 0, 0))
    board.save(out / f"hoja_{sheet // 6 + 1}.png")
print("capturas", len(shots), "errores", len(errors))
for e in errors[:8]:
    print("  ", e)
