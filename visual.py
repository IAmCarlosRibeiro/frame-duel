from functools import lru_cache
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BG = "#0b1220"
PANEL = "#142035"
EDGE = "#243654"
TEXT = "#f3f7ff"
MUTED = "#a4b7d2"
MINT = "#61f1ca"
BLUE = "#8bafff"
METRICS = (
    ("fps", "FPS médio"), ("peak", "FPS máximo"), ("low", "1% low"),
    ("p99", "P99 (ms)"), ("median", "Quadro mediano (ms)"),
    ("frames", "Quadros"), ("seconds", "Duração (s)"),
)


@lru_cache(maxsize=30)
def font(size, bold=False):
    name = "segoeuib.ttf" if bold else "segoeui.ttf"
    return ImageFont.truetype(str(Path(os.environ["WINDIR"]) / "Fonts" / name), size)


def badge(side=256):
    image = Image.new("RGBA", (256, 256))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((8, 8, 248, 248), radius=55, fill=PANEL, outline=EDGE, width=5)
    for x, top, color in ((52, 145, BLUE), (108, 116, BLUE), (164, 81, MINT)):
        draw.rounded_rectangle((x, top, x + 38, 196), 12, fill=color)
    draw.line([(53, 116), (100, 86), (128, 95), (190, 47)], fill=MINT, width=10)
    draw.ellipse((180, 37, 200, 57), fill=MINT)
    return image.resize((side, side), Image.Resampling.LANCZOS)


def number(key, value):
    if key == "frames":
        return f"{value:,}".replace(",", ".")
    return f"{value:.2f}".replace(".", ",")


def graphics(folder, results, demo=False):
    rows = list(results.items())
    if not rows:
        return
    page_size = 8
    pages = (len(rows) + page_size - 1) // page_size
    maximum = max(item["fps"] for _, item in rows)
    for offset in range(0, len(rows), page_size):
        group = rows[offset:offset + page_size]
        page = offset // page_size + 1
        height = 292 + 85 * len(group)
        image = Image.new("RGB", (1460, height), BG)
        draw = ImageDraw.Draw(image)
        image.paste(badge(72), (47, 37), badge(72))
        draw.text((137, 36), "FRAME DUEL", font=font(21, True), fill=MINT)
        title = "Comparativo de desempenho" if len(rows) > 1 else "Teste de desempenho"
        draw.text((135, 62), title, font=font(42, True), fill=TEXT)
        caption = "Dados simulados para demonstração" if demo else "Captura de apresentações do jogo | PresentMon"
        draw.text((49, 137), caption, font=font(22), fill=MUTED)
        draw.text((1405, 58), f"{len(rows)} build(s)  •  {page}/{pages}", anchor="ra", font=font(21), fill=MUTED)
        columns = (445, 621, 768, 890, 1025, 1176, 1329)
        for (key, label), x in zip(METRICS, columns):
            header = "Mediana (ms)" if key == "median" else label
            draw.text((x, 190), header, anchor="ma", font=font(18, True), fill=MUTED)
        for index, (slot, item) in enumerate(group):
            y = 223 + 85 * index
            draw.rounded_rectangle((48, y, 1412, y + 72), 15, fill=PANEL, outline=EDGE)
            label = f"{slot}  {item['name']}"
            while draw.textlength(label, font=font(22, True)) > 302:
                label = label.rstrip("…")[:-2] + "…"
            draw.text((67, y + 9), label, font=font(22, True), fill=TEXT)
            draw.rounded_rectangle((68, y + 49, 360, y + 56), 3, fill=EDGE)
            length = max(4, round(item["fps"] / maximum * 292))
            draw.rounded_rectangle((68, y + 49, 68 + length, y + 56), 3, fill=MINT)
            for (key, _), x in zip(METRICS, columns):
                color = MINT if key == "fps" else TEXT
                draw.text((x, y + 36), number(key, item[key]), anchor="mm", font=font(24, True), fill=color)
        draw.text((49, height - 40), "FPS máximo usa o intervalo mais curto. Barras proporcionais ao maior FPS médio do teste.",
                  font=font(18), fill=MUTED)
        path = folder / f"Relatorio-{page:02d}.png"
        temporary = path.with_suffix(".tmp")
        image.save(temporary, format="PNG")
        temporary.replace(path)
