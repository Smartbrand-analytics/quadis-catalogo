#!/usr/bin/env python3
"""Compone la imagen corporativa de un coche del catálogo: recorte sin fondo (PNG con alfa, de Magnific) sobre un fondo
corporativo fijo, encuadre estándar y lienzo 1:1 (1080x1080), con sombra y logo. Sin IA: siempre el mismo resultado.

Fondos:
  estudio_oscuro (por defecto) · plató azul marino con foco en el suelo y logo blanco: sigue la regla de las campañas QUADIS
                                 (coche claro → fondo medio-oscuro) y los fondos de estudio de las piezas de Social Ads.
  estudio_claro                · plató gris claro degradado y logo negro.

Uso: python3 scripts/catalogo/componer.py <carpeta_recortes> <carpeta_salida> [--fondo estudio_oscuro|estudio_claro]
     [--logo logo.png] [--lado 1080] [--sin-logo]
Cada <vehicle_id>.png de la carpeta de recortes produce <vehicle_id>.jpg en la salida (calidad 90, < 4 MB, requisito de Meta).
"""
import argparse, math, os, sys
from PIL import Image, ImageDraw, ImageFilter

FONDOS = {
    'estudio_oscuro': {'arriba': (12, 24, 44), 'medio': (22, 40, 70), 'suelo': (34, 54, 88), 'foco': (70, 96, 140), 'horizonte': 0.62, 'sombra': 230, 'reflejo': 0.38, 'logo': 'blanco'},
    'estudio_claro':  {'arriba': (247, 247, 248), 'medio': (236, 237, 239), 'suelo': (214, 216, 220), 'foco': (240, 241, 243), 'horizonte': 0.62, 'sombra': 150, 'reflejo': 0.22, 'logo': 'negro'},
}

def mezcla(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))

def suave(t):
    return t * t * (3 - 2 * t)

def fondo_estudio(lado, cfg):
    """Pared degradada arriba, suelo más claro con un foco elíptico bajo el coche. Todo paramétrico: igual para los 3.000 coches."""
    f = Image.new('RGB', (lado, lado))
    px = f.load()
    h = int(lado * cfg['horizonte'])
    for y in range(lado):
        if y < h:
            c = mezcla(cfg['arriba'], cfg['medio'], suave(y / max(1, h - 1)))
        else:
            c = mezcla(cfg['medio'], cfg['suelo'], suave((y - h) / max(1, lado - h - 1)))
        for x in range(lado):
            px[x, y] = c
    # foco: elipse grande y difuminada en el suelo, centrada bajo el coche
    foco = Image.new('RGBA', (lado, lado), (0, 0, 0, 0))
    d = ImageDraw.Draw(foco)
    cx, cy = lado // 2, int(lado * 0.80)
    d.ellipse([cx - int(lado * 0.55), cy - int(lado * 0.16), cx + int(lado * 0.55), cy + int(lado * 0.16)], fill=cfg['foco'] + (150,))
    foco = foco.filter(ImageFilter.GaussianBlur(lado * 0.09))
    f = Image.alpha_composite(f.convert('RGBA'), foco)
    return f

def reflejo_en_suelo(coche, x, y, lado, intensidad):
    """Reflejo del coche en un suelo brillante: la silueta volteada, comprimida y desvanecida hacia abajo.
    Es lo que más integra el recorte con el fondo sin IA (suelo de plató)."""
    if intensidad <= 0: return Image.new('RGBA', (lado, lado), (0, 0, 0, 0))
    alfa = coche.getchannel('A')
    w, h = coche.size
    px = alfa.load()
    fondo_col = [-1] * w
    for cx in range(w):
        for cy in range(h - 1, -1, -1):
            if px[cx, cy] > 96: fondo_col[cx] = cy; break
    volteado = coche.transpose(Image.FLIP_TOP_BOTTOM)
    alto = max(2, int(h * 0.55))
    volteado = volteado.resize((w, alto), Image.BILINEAR)
    # desvanecido vertical: fuerte junto a las ruedas, nada más abajo
    grad = Image.linear_gradient('L').resize((w, alto)).transpose(Image.FLIP_TOP_BOTTOM)
    grad = Image.eval(grad, lambda v: int((v / 255) ** 2.2 * 255 * intensidad))
    a = volteado.getchannel('A')
    from PIL import ImageChops
    volteado.putalpha(ImageChops.multiply(a, grad))
    volteado = volteado.filter(ImageFilter.GaussianBlur(lado * 0.004))
    capa = Image.new('RGBA', (lado, lado), (0, 0, 0, 0))
    # cada columna del reflejo empieza justo bajo el borde inferior real de esa columna (ruedas de atrás más altas)
    y_max = max(fondo_col)
    for cx in range(w):
        cy0 = fondo_col[cx]
        if cy0 < 0: continue
        desfase = y_max - cy0   # la columna se baja hasta su propio borde inferior
        col = volteado.crop((cx, 0, cx + 1, alto))
        capa.alpha_composite(col, (x + cx, y + cy0 + 1 - (h - 1 - cy0) * 0 + (alto - alto)))
    return capa

def sombra_desde_silueta(coche, x, y, lado, fuerza):
    """Sombra que sale de la silueta real del coche, no de una elipse: en una foto en tres cuartos las ruedas de atrás
    quedan más altas que las de delante, y una elipse bajo el ancho total parece que el coche flota.
    1) Contacto: bajo el borde inferior de cada columna de píxeles del coche, una franja corta y oscura que se desvanece.
    2) Ambiente: la silueta aplastada (18 % de alto), apoyada en el borde inferior, muy difusa y más suave."""
    alfa = coche.getchannel('A')
    w, h = alfa.size
    px = alfa.load()
    # borde inferior por columna (último píxel opaco de abajo arriba)
    fondo_col = [-1] * w
    for cx in range(w):
        for cy in range(h - 1, -1, -1):
            if px[cx, cy] > 96:
                fondo_col[cx] = cy
                break
    capa = Image.new('L', (lado, lado), 0)
    cp = capa.load()
    alto_contacto = max(6, int(lado * 0.035))
    for cx in range(w):
        cy0 = fondo_col[cx]
        if cy0 < 0: continue
        for k in range(alto_contacto):
            t = 1 - k / alto_contacto
            yy = y + cy0 - 2 + k
            xx = x + cx
            if 0 <= yy < lado and 0 <= xx < lado:
                cp[xx, yy] = max(cp[xx, yy], int(255 * t * t))
    contacto = capa.filter(ImageFilter.GaussianBlur(lado * 0.007))
    # ambiente: silueta aplastada, apoyada en el punto más bajo del coche
    y_min = min(v for v in fondo_col if v >= 0)
    y_max = max(fondo_col)
    aplastada = alfa.resize((int(w * 1.04), max(2, int(h * 0.18))), Image.BILINEAR)
    ambiente = Image.new('L', (lado, lado), 0)
    ax = x - (aplastada.width - w) // 2
    ay = y + y_max - int(aplastada.height * 0.72)
    ambiente.paste(aplastada, (ax, ay))
    ambiente = ambiente.filter(ImageFilter.GaussianBlur(lado * 0.028))
    # mezcla: contacto fuerte y ambiente suave; la fuerza la fija el fondo (más en el oscuro, menos en el claro)
    sombra = Image.new('RGBA', (lado, lado), (0, 0, 0, 0))
    mezcla_alpha = Image.eval(contacto, lambda v: int(v * fuerza / 255))
    amb_alpha = Image.eval(ambiente, lambda v: int(v * fuerza * 0.55 / 255))
    from PIL import ImageChops
    sombra.putalpha(ImageChops.lighter(mezcla_alpha, amb_alpha))
    return sombra

def recortar_a_contenido(im):
    bbox = im.getchannel('A').getbbox()
    return im.crop(bbox) if bbox else im

def componer(recorte, lado=1080, fondo='estudio_oscuro', logo=None, ancho_coche=0.86, linea_suelo=0.78):
    cfg = FONDOS[fondo]
    im = Image.open(recorte).convert('RGBA')
    im = recortar_a_contenido(im)
    if im.width == 0 or im.height == 0:
        raise ValueError('recorte vacío')
    escala = min(lado * ancho_coche / im.width, lado * 0.60 / im.height)
    coche = im.resize((max(1, round(im.width * escala)), max(1, round(im.height * escala))), Image.LANCZOS)
    lienzo = fondo_estudio(lado, cfg)
    x = (lado - coche.width) // 2
    y = round(lado * linea_suelo) - coche.height   # las ruedas apoyan en la misma línea de suelo en todos los coches
    lienzo = Image.alpha_composite(lienzo, reflejo_en_suelo(coche, x, y, lado, cfg.get('reflejo', 0.35)))
    lienzo = Image.alpha_composite(lienzo, sombra_desde_silueta(coche, x, y, lado, cfg['sombra']))
    lienzo.alpha_composite(coche, (x, y))
    if logo:
        lg = Image.open(logo).convert('RGBA')
        anchoLogo = int(lado * 0.17)
        lg = lg.resize((anchoLogo, max(1, round(lg.height * anchoLogo / lg.width))), Image.LANCZOS)
        lienzo.alpha_composite(lg, (int(lado * 0.05), lado - lg.height - int(lado * 0.05)))
    return lienzo.convert('RGB')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('recortes'); ap.add_argument('salida')
    ap.add_argument('--fondo', default='estudio_oscuro', choices=list(FONDOS))
    ap.add_argument('--logo', help='PNG con transparencia; por defecto el de la carpeta del script según el fondo (logo_blanco.png / logo_negro.png)')
    ap.add_argument('--sin-logo', action='store_true')
    ap.add_argument('--lado', type=int, default=1080)
    a = ap.parse_args()
    logo = None
    if not a.sin_logo:
        logo = a.logo or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logo_%s.png' % FONDOS[a.fondo]['logo'])
        if not os.path.exists(logo):
            print('aviso: no hay logo en', logo, '→ sin logo'); logo = None
    os.makedirs(a.salida, exist_ok=True)
    hechos, fallos = 0, []
    for f in sorted(os.listdir(a.recortes)):
        if not f.lower().endswith('.png'): continue
        try:
            out = componer(os.path.join(a.recortes, f), a.lado, a.fondo, logo)
            destino = os.path.join(a.salida, os.path.splitext(f)[0] + '.jpg')
            out.save(destino, 'JPEG', quality=90, optimize=True)
            if os.path.getsize(destino) > 4 * 1024 * 1024: out.save(destino, 'JPEG', quality=80, optimize=True)
            hechos += 1
        except Exception as e:
            fallos.append(f'{f}: {e}')
    print(f'{hechos} compuestas ({a.fondo})', ('· fallos: ' + ' | '.join(fallos)) if fallos else '')
    sys.exit(1 if fallos else 0)

if __name__ == '__main__':
    main()
