"""Dibuja icono.png y icono.ico: una foto nocturna con la etiqueta de sus metadatos. Uso: python crear_icono.py"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

S = 1024  # se dibuja grande y se reduce: bordes suaves
CIAN, ROSA, AMARILLO = "#22e6d3", "#ff3d8b", "#ffd23f"


def capa():
    im = Image.new("RGBA", (S, S))
    return im, ImageDraw.Draw(im)


def degradado(arriba, abajo):
    im = Image.new("RGB", (1, S))
    for y in range(S):
        im.putpixel((0, y), tuple(round(a + (b - a) * y / S) for a, b in zip(arriba, abajo)))
    return im.resize((S, S)).convert("RGBA")


def recortar(im, caja, radio):
    mascara = Image.new("L", (S, S))
    ImageDraw.Draw(mascara).rounded_rectangle(caja, radio, fill=255)
    fuera = Image.new("RGBA", (S, S))
    fuera.paste(im, (0, 0), mascara)
    return fuera


def con_brillo(base, dibujo, radio=26):
    base.alpha_composite(dibujo.filter(ImageFilter.GaussianBlur(radio)))
    base.alpha_composite(dibujo)


icono = recortar(degradado((34, 26, 54), (11, 10, 18)), (24, 24, S - 24, S - 24), 220)

# La foto: cielo, sol y montaña
foto_caja = (150, 190, 790, 730)
foto = degradado((70, 24, 110), (20, 14, 40))
d = ImageDraw.Draw(foto)
d.ellipse((500, 270, 660, 430), fill=AMARILLO)
d.polygon([(150, 730), (370, 400), (590, 730)], fill="#0fa99b")
icono.alpha_composite(recortar(foto, foto_caja, 70))
marco, d = capa()
d.rounded_rectangle(foto_caja, 70, outline=CIAN, width=30)
con_brillo(icono, marco)

# La etiqueta, con su agujero y sus líneas de datos, separada de la foto por un borde oscuro
puntos = [(430, 700), (560, 560), (900, 560), (900, 840), (560, 840)]
borde, d = capa()
d.polygon(puntos, fill="#0e0c16")
d.line(puntos + puntos[:2], fill="#0e0c16", width=110, joint="curve")
icono.alpha_composite(borde)
etiqueta, d = capa()
d.polygon(puntos, fill=ROSA)
d.line(puntos + puntos[:2], fill=ROSA, width=50, joint="curve")
con_brillo(icono, etiqueta, 20)
d = ImageDraw.Draw(icono)
d.ellipse((500, 664, 572, 736), fill="#0e0c16")
for y, ancho in ((610, 250), (680, 190), (750, 230)):
    d.rounded_rectangle((630, y, 630 + ancho, y + 40), 20, fill="white")

icono = recortar(icono, (24, 24, S - 24, S - 24), 220)
aqui = Path(__file__).parent
icono.resize((256, 256), Image.LANCZOS).save(aqui / "icono.png")
icono.resize((256, 256), Image.LANCZOS).save(aqui / "icono.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
