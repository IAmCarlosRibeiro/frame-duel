from functools import lru_cache
import math
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BG = "#101218"
PANEL = "#181b24"
EDGE = "#2b3040"
TEXT = "#f2f4f9"
MUTED = "#a7b0c4"
MINT = "#61f1ca"
BLUE = "#8bafff"
LIME = "#c2f985"
SKY = "#90b2f5"
METRICS = (
    ("fps", "FPS médio"), ("peak", "Pico em 1 s"), ("low", "1% low"),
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
    if value is None:
        return "—"
    if key in ("frames", "peak"):
        return f"{value:,}".replace(",", ".")
    return f"{value:.2f}".replace(".", ",")



def fit(draw, text, width, face):
    if draw.textlength(text, font=face) <= width:
        return text
    while text and draw.textlength(text + "…", font=face) > width:
        text = text[:-1]
    return text + "…"


def scale(value):
    base = 10 ** math.floor(math.log10(value / 4)) if value > 0 else 1
    step = next(mark * base for mark in (1, 2, 2.5, 5, 10) if mark * base >= value / 4)
    return step * 4


def box(draw, rect, fill=PANEL, outline=EDGE, radius=16):
    draw.rounded_rectangle(rect, radius=radius, fill=fill, outline=outline)


def chart(draw, rect, group, title, detail, series, limit, leaders):
    left, top, right, bottom = rect
    box(draw, rect)
    draw.text((left + 23, top + 18), title, font=font(27, True), fill=TEXT)
    draw.text((left + 23, top + 57), detail, font=font(17), fill=MUTED)
    x0, x1 = left + 172, right - 85
    axis_y = top + 112
    for index in range(5):
        x = x0 + (x1 - x0) * index / 4
        draw.line((x, axis_y, x, bottom - 19), fill=EDGE)
        tick = f"{limit * index / 4:g}".replace(".", ",")
        draw.text((x, axis_y - 7), tick, anchor="ms", font=font(14), fill=MUTED)
    for index, (slot, item) in enumerate(group):
        y = axis_y + 12 + 54 * index
        name = fit(draw, item["name"], 136, font(17, True))
        draw.text((left + 23, y + 15), name, anchor="lm", font=font(17, True), fill=TEXT)
        for lane, (key, color) in enumerate(series):
            by = y + lane * 20 + (9 if len(series) == 1 else 0)
            width = round((x1 - x0) * item[key] / limit)
            draw.rounded_rectangle((x0, by, x0 + max(width, 3), by + 12), radius=5, fill=color)
            ink = LIME if slot in leaders and lane == 0 else TEXT
            draw.text((x0 + width + 9, by + 6), number(key, item[key]), anchor="lm", font=font(15, True), fill=ink)


def graphics(folder, results, demo=False):
    rows = sorted(results.items(), key=lambda pair: (-pair[1]["fps"], pair[0]))
    if not rows:
        return
    fps_limit = scale(max(max(row["fps"], row["low"]) for _, row in rows))
    p99_limit = scale(max(row["p99"] for _, row in rows))
    top_fps = number("fps", rows[0][1]["fps"])
    best_p99 = number("p99", min(row["p99"] for _, row in rows))
    leaders = {slot for slot, row in rows if number("fps", row["fps"]) == top_fps}
    smoothest = {slot for slot, row in rows if number("p99", row["p99"]) == best_p99}
    leader_names = " / ".join(row["name"] for slot, row in rows if slot in leaders)
    smooth_names = " / ".join(row["name"] for slot, row in rows if slot in smoothest)
    ranks = {}
    for index, (_, row) in enumerate(rows, 1):
        ranks.setdefault(number("fps", row["fps"]), index)
    page_size = 6
    pages = (len(rows) + page_size - 1) // page_size

    for offset in range(0, len(rows), page_size):
        group = rows[offset:offset + page_size]
        page = offset // page_size + 1
        chart_bottom = 418 + 54 * len(group)
        table_top = chart_bottom + 19
        table_bottom = table_top + 84 + 42 * len(group)
        height = table_bottom + 61
        image = Image.new("RGB", (1440, height), BG)
        draw = ImageDraw.Draw(image)
        icon = badge(54)
        image.paste(icon, (32, 27), icon)
        draw.text((100, 30), "Frame Duel", font=font(31, True), fill=TEXT)
        caption = "Exemplo com dados simulados" if demo else "Captura de apresentações pelo PresentMon"
        draw.text((101, 70), caption, font=font(17), fill=MUTED)
        draw.text((1405, 50), f"{len(rows)} {'build' if len(rows) == 1 else 'builds'}   ·   {page}/{pages}",
                  anchor="rm", font=font(19), fill=MUTED)

        cards = (
            (32, 482, "MAIOR FPS MÉDIO" if len(rows) > 1 else "FPS MÉDIO",
             top_fps, "FPS", leader_names, LIME),
            (495, 945, "MENOR P99" if len(rows) > 1 else "P99",
             best_p99, "ms", smooth_names, SKY),
            (958, 1408, "DIFERENÇA ENTRE AS DUAS PRIMEIRAS" if len(rows) > 1 else "DURAÇÃO MEDIDA",
             "", "", "", TEXT),
        )
        for position, (left, right, title, value, unit, subtitle, color) in enumerate(cards):
            if position == 2:
                if len(rows) > 1:
                    second = rows[1][1]
                    value = number("fps", 100 * (rows[0][1]["fps"] / second["fps"] - 1))
                    unit = "%"
                    subtitle = "Empate na precisão exibida" if len(leaders) > 1 else f"À frente de {second['name']}"
                else:
                    value, unit = number("seconds", rows[0][1]["seconds"]), "s"
                    subtitle = f"{number('frames', rows[0][1]['frames'])} quadros registrados"
            box(draw, (left, 114, right, 260))
            draw.text((left + 22, 132), title, font=font(16, True), fill=MUTED)
            draw.text((left + 22, 155), value, font=font(45, True), fill=color)
            unit_x = left + 34 + draw.textlength(value, font=font(45, True))
            draw.text((unit_x, 177), unit, font=font(19), fill=MUTED)
            draw.text((left + 23, 222), fit(draw, subtitle, right - left - 45, font(19)), font=font(19), fill=TEXT)

        chart(draw, (32, 279, 852, chart_bottom), group, "Taxa de quadros", "FPS médio (verde)  •  1% low (azul)",
              (("fps", LIME), ("low", SKY)), fps_limit, leaders)
        chart(draw, (869, 279, 1408, chart_bottom), group, "Tempo de quadro", "P99 em milissegundos  •  menor é melhor",
              (("p99", SKY),), p99_limit, smoothest)

        box(draw, (32, table_top, 1408, table_bottom))
        draw.text((55, table_top + 12), "Métricas por build", font=font(23, True), fill=TEXT)
        columns = (509, 637, 760, 875, 1015, 1158, 1300)
        headings = ("FPS médio", "Pico (1 s)", "1% low", "P99 (ms)", "Mediana (ms)", "Quadros", "Tempo (s)")
        for x, title in zip(columns, headings):
            draw.text((x, table_top + 60), title, anchor="mm", font=font(17, True), fill=MUTED)
        draw.text((56, table_top + 60), "Posição / Build", anchor="lm", font=font(17, True), fill=MUTED)
        for index, (slot, row) in enumerate(group):
            y = table_top + 78 + index * 42
            rank = ranks[number("fps", row["fps"])]
            leader = slot in leaders and len(rows) > 1
            if leader or index % 2 == 0:
                box(draw, (43, y, 1397, y + 38), "#263428" if leader else "#202533", outline=None, radius=7)
            draw.text((56, y + 18), f"{rank:02}", anchor="lm", font=font(17, True), fill=LIME if leader else MUTED)
            draw.text((98, y + 18), fit(draw, row["name"], 339, font(18, True)),
                      anchor="lm", font=font(18, True), fill=TEXT)
            for (key, _), x in zip(METRICS, columns):
                color = LIME if key == "fps" and leader else SKY if key == "p99" and slot in smoothest else TEXT
                draw.text((x, y + 18), number(key, row[key]), anchor="mm", font=font(19, True), fill=color)

        foot = "Ordenado por FPS médio. O pico é o máximo de apresentações em uma janela completa de 1 segundo."
        draw.text((32, table_bottom + 24), foot, font=font(16), fill=MUTED)
        path = folder / f"Relatorio-{page:02d}.png"
        temporary = path.with_suffix(".tmp")
        image.save(temporary, format="PNG")
        temporary.replace(path)
