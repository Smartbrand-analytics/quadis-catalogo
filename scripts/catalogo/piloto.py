#!/usr/bin/env python3
"""Piloto del catálogo corporativo para una concesión: parte determinista del proceso (sin Magnific).

Las llamadas a Magnific (recorte y generación con referencias) las hace la sesión de Claude Code o, más adelante,
n8n con la credencial «Magnific API»; aquí solo se guarda su resultado. El estado vive en <carpeta>/piloto.json.

Subcomandos:
  filtrar  <feed.csv> <carpeta> --concesion "QUADIS Autolica - Autolica; QUADIS Autolica - MB Motors" (una o varias, separadas por «;»)
           Lee el feed, se queda con la concesión y actualiza piloto.json: altas (estado «pendiente»),
           cambios de foto (vuelven a «pendiente») y bajas (estado «baja», se conservan por si vuelven).
  descargar <carpeta> [--max N]
           Descarga la foto principal de los coches pendientes a <carpeta>/fotos/<vehicle_id>.jpg.
  csv      <feed.csv> <carpeta> --concesion ... --base-url https://.../piloto/autolica
           Escribe <carpeta>/meta-vehiculos-<clave>.csv: las filas de la concesión tal cual, y en los coches con imagen
           «lista» nuestra imagen pasa a image[0].url y las fotos originales se desplazan una posición (se pierde la 20.ª).
           En todas las filas, custom_label_1 lleva el precio formateado («52.900€») para la plantilla del anuncio.
  revision <carpeta> --base-url ...
           Escribe <carpeta>/revision.html con antes y después de cada coche para Marc y Quadis.
  resumen  <carpeta>
"""
import argparse, csv, hashlib, html, json, os, re, subprocess, sys, datetime

ESTADOS = ('pendiente', 'recortado', 'generado', 'lista', 'rechazada', 'baja')
COLS_IMG = ['image[%d].url' % i for i in range(20)]


TODAS = 'todas'   # «--concesion todas»: el catálogo completo de QUADIS, sin filtrar por concesión (30-11)


def concesiones(texto):
    """«A; B; C» → [A, B, C]: el piloto puede llevar varias concesiones en un solo CSV (Autolica: cuatro, 20-11).
    «todas» → [] : todo el feed."""
    if texto.strip().lower() == TODAS: return []
    return [x.strip() for x in texto.split(';') if x.strip()]


def clave(concesion):
    # con varias concesiones manda la primera: el CSV, la carpeta de Bunny y el estado siguen llamándose igual
    lista = concesiones(concesion)
    if not lista: return 'quadis'
    return lista[0].split(' - ')[-1].strip().lower().replace('quadis ', '').replace(' ', '-')


def cargar(carpeta):
    p = os.path.join(carpeta, 'piloto.json')
    if os.path.exists(p):
        return json.load(open(p, encoding='utf-8'))
    return {'concesion': None, 'coches': {}, 'historial': []}


def guardar(carpeta, est):
    os.makedirs(carpeta, exist_ok=True)
    json.dump(est, open(os.path.join(carpeta, 'piloto.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def leer_feed(ruta, concesion):
    with open(ruta, encoding='utf-8-sig', newline='') as f:
        lector = csv.DictReader(f)
        quiero = set(concesiones(concesion))
        filas = [r for r in lector if not quiero or r.get('dealer_name') in quiero]
        return lector.fieldnames, filas


def filtrar(a):
    est = cargar(a.carpeta)
    est['concesion'] = a.concesion
    _, filas = leer_feed(a.feed, a.concesion)
    hoy = datetime.date.today().isoformat()
    vistos = set(); altas = cambios = bajas = 0
    for r in filas:
        v = r['vehicle_id']; vistos.add(v)
        foto = r['image[0].url']
        h = hashlib.sha1(foto.encode()).hexdigest()[:12]
        c = est['coches'].get(v)
        if c is None:
            est['coches'][v] = {'titulo': r['title'], 'concesion': r['dealer_name'], 'foto': foto, 'foto_hash': h, 'estado': 'pendiente', 'alta': hoy}
            altas += 1
        else:
            if c.get('estado') == 'baja':
                c['estado'] = 'pendiente' if c.get('foto_hash') != h or not c.get('bunny') else 'lista'
                c['alta'] = hoy; altas += 1
            if c.get('foto_hash') != h:
                c.update({'foto': foto, 'foto_hash': h, 'estado': 'pendiente', 'magnific': {}, 'bunny': None}); cambios += 1
            c['titulo'] = r['title']; c['concesion'] = r['dealer_name']
    for v, c in est['coches'].items():
        if v not in vistos and c.get('estado') != 'baja':
            c['estado'] = 'baja'; c['baja'] = hoy; bajas += 1
    est['historial'].append({'fecha': hoy, 'en_feed': len(filas), 'altas': altas, 'cambios_foto': cambios, 'bajas': bajas})
    guardar(a.carpeta, est)
    from collections import Counter
    for k_, n_ in Counter(r['dealer_name'] for r in filas).most_common(): print(f'  {n_:>4}  {k_}')
    print(f'{a.concesion}: {len(filas)} coches en el feed · altas {altas} · cambios de foto {cambios} · bajas {bajas}')


def descargar(a):
    est = cargar(a.carpeta)
    d = os.path.join(a.carpeta, 'fotos'); os.makedirs(d, exist_ok=True)
    n = 0
    for v, c in est['coches'].items():
        if c['estado'] != 'pendiente': continue
        destino = os.path.join(d, v + '.jpg')
        if not os.path.exists(destino):
            r = subprocess.run(['curl', '-sS', '--fail-with-body', '-L', '-o', destino, c['foto']])
            if r.returncode != 0:
                if os.path.exists(destino): os.remove(destino)   # no dejar fotos a medias: la próxima vez se reintenta
                print('fallo al descargar', v); continue
        n += 1
        if a.max and n >= a.max: break
    print(f'{n} fotos descargadas en {d}')


COL_PRECIO_TEXTO = 'custom_label_1'   # precio ya formateado para la plantilla del anuncio (petición de Quadis, 20-11)


def precio_texto(valor):
    """«52900 EUR» o «52900.00 EUR» → «52.900€»; con céntimos, «52.900,50€». Vacío si no se puede leer."""
    try:
        num, moneda = valor.strip().split()
        n = float(num)
    except ValueError:
        return ''
    simbolo = {'EUR': '€'}.get(moneda.upper(), ' ' + moneda.upper())
    entero = f'{int(n):,}'.replace(',', '.')
    cent = round((n - int(n)) * 100)
    return f'{entero},{cent:02d}{simbolo}' if cent else f'{entero}{simbolo}'


# ── Nomenclatura oficial de Mercedes-Benz (petición del cliente, 4-12) ─────────────────────────────────────────────
# Criterio: la marca no va delante del modelo («Clase A», no «Mercedes-Benz Clase A»); AMG se escribe «Mercedes-AMG»;
# «Clase» solo en modelos de una letra («GLA», no «Clase GLA»); «4MATIC», «200d» y «Paquete Night».
# Se aplica al escribir el CSV, en las filas de Mercedes, sobre title, make, model, trim y description.
MARCAS_MB = ('Mercedes-Benz', 'Mercedes-Benz Industriales', 'AMG')
SEP_MOTOR = ''  # «200d», «350de», «250e»: juntos (agencia de marca, 22-12; del 4-12 al 21-12 iban separados)
MODELOS_MB = (r'(?:Clase [A-Z]|GL[ABCES]|CLA|CLE|CLS|EQ[ABCEST]|SL|GT|Sprinter|Vito|Citan|eVito|eSprinter)'
              r'(?: (?:Coupé|SUV|Shooting Brake|Berlina|Estate|Cabrio|Compacto|Largo))?')
NOMBRE_OFICIAL = {'CITAN': 'Citan', 'VITO': 'Vito', 'CLE COUPÉ': 'CLE Coupé', 'AMG GT': 'GT'}


def _fichas_mb(t, texto_libre=False):
    """Arreglos de palabra sueltos. En texto libre (descripción) la motorización solo se toca detrás de una
    designación («GLE 300 de», «A 180 d»), para no pegar el «de» o el «e» del castellano a una cifra."""
    t = re.sub(r'\bMercedes-Benz AMG\b', 'Mercedes-AMG', t)
    t = re.sub(r'\bClase (?=(?:GL[A-Z]|CL[A-Z]|EQ[A-Z]|GT|SL)\b)', '', t)               # «Clase GLE» → «GLE»
    t = re.sub(r'\b4[- ]?MATIC\b|\b4-?Matic\b|\b4matic\b|\b4M\b', '4MATIC', t)
    motor = r'\b([A-Z]{1,3}|Coupé|SUV|Estate|Berlina|Brake|Cabrio) (\d{3}) ?(d|de|e|D)\b'
    if texto_libre:
        t = re.sub(motor, lambda m: f'{m.group(1)} {m.group(2)}{SEP_MOTOR}{m.group(3).lower()}', t)
    else:
        t = re.sub(r'\b(\d{3}) ?(d|de|e|D)\b', lambda m: f'{m.group(1)}{SEP_MOTOR}{m.group(2).lower()}', t)
    t = re.sub(r'\b[Pp]aquete [Nn]oche\b', 'Paquete Night', t)
    if not texto_libre:
        t = re.sub(r'\bMERCEDES(?:-BENZ)? ', '', t)                                        # «NUEVA MERCEDES VITO» → «NUEVA VITO»
    return re.sub(r'[ \t]{2,}', ' ', t).strip()


def _amg_delante(t):
    """«GT 53 Mercedes-AMG 4MATIC+» → «Mercedes-AMG GT 53 4MATIC+»."""
    if 'Mercedes-AMG' in t and not t.startswith('Mercedes-AMG'):
        t = 'Mercedes-AMG ' + re.sub(r'\s*Mercedes-AMG\s*', ' ', t).strip()
    return re.sub(r'^(Mercedes-AMG )(?:Mercedes-AMG )+', r'\1', t)


def _modelo_mb(modelo):
    modelo = NOMBRE_OFICIAL.get(modelo, modelo)
    return re.sub(r'^Clase (?=(?:GL[A-Z]|CL[A-Z]|EQ[A-Z]|GT|SL)\b)', '', modelo)


def _nombre_mb(modelo, version):
    """Modelo + versión sin repetir el modelo: «GLA» + «GLA 250» → «GLA 250»; «Clase C» + «C 200» → «Clase C 200»;
    «GLC Coupé» + «GLC 220d» → «GLC Coupé 220d»; «Clase V» + «250d» → «Clase V 250d»."""
    if version.startswith('Mercedes-AMG'):
        resto = version[len('Mercedes-AMG'):].strip()
        base = re.sub(r'^(?:Clase |Mercedes-AMG )', '', modelo).split()
        if not base: nombre = version
        elif resto.startswith(base[0]):
            extra = [w for w in base[1:] if w.lower() not in resto.lower()]              # «GLE» + «Coupé» que falta
            nombre = ' '.join(['Mercedes-AMG', base[0]] + extra + [resto[len(base[0]):].strip()])
        else:
            nombre = ' '.join(['Mercedes-AMG'] + base + [resto])
    elif modelo and modelo.lower() in version.lower():
        nombre = version
    else:
        palabras = modelo.split()
        letra = palabras[1] if modelo.startswith('Clase ') and len(palabras) > 1 else palabras[0] if palabras else ''
        if letra and re.match(re.escape(letra) + r'\b', version):
            resto = version[len(letra):].strip()
            extra = ' '.join(w for w in palabras[1:] if w != letra and w.lower() not in version.lower())
            nombre = ('Clase ' + letra if modelo.startswith('Clase ') else letra) + (' ' + extra if extra else '') + ' ' + resto
        else:
            nombre = f'{modelo} {version}'.strip()
    return _amg_delante(_fichas_mb(nombre))


def nomenclatura_mb(r):
    """Corrige una fila del feed si es de Mercedes. Devuelve True si ha cambiado algo."""
    if r.get('make') not in MARCAS_MB: return False
    antes = (r.get('title'), r.get('make'), r.get('model'), r.get('trim'), r.get('description'))
    modelo = _modelo_mb(r.get('model', ''))
    version = _fichas_mb(r.get('trim', ''))
    r['title'] = f"{_nombre_mb(modelo, version)} {r.get('year', '')}".strip()   # año al final (decisión del 4-12)
    if r['make'] == 'AMG': r['make'] = 'Mercedes-AMG'
    r['model'] = modelo
    r['trim'] = _amg_delante(version)
    if r.get('description'):
        d = _fichas_mb(r['description'], texto_libre=True)
        version = r'(?: [A-Z]{1,3})?(?: \d{3}(?: ?(?:de|d|e)(?![\w])|\+)?)?(?: 4MATIC\+?)?'
        d = re.sub(r'\bMercedes-Benz (' + MODELOS_MB + version + r')(?![\w+])', r'\1 de Mercedes-Benz', d)
        d = re.sub(r'\bClase ([A-Z]) \1 (?=\d)', r'Clase \1 ', d)                                # «Clase E E 220d» → «Clase E 220d»
        d = re.sub(r'\b(GL[A-Z]|CL[A-Z]|EQ[A-Z])((?: Coupé| SUV| Shooting Brake)?) \1 (?=\d)', r'\1\2 ', d)  # «GLE Coupé GLE 300d»
        r['description'] = d
    return antes != (r.get('title'), r.get('make'), r.get('model'), r.get('trim'), r.get('description'))


def escribir_csv(a):
    est = cargar(a.carpeta)
    campos, filas = leer_feed(a.feed, a.concesion)
    k = clave(a.concesion)
    salida = os.path.join(a.carpeta, f'meta-vehiculos-{k}.csv')
    con_imagen = 0; con_precio = 0; pisados = 0; nombres_mb = 0
    with open(salida, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=campos); w.writeheader()
        for r in filas:
            if COL_PRECIO_TEXTO in campos:
                texto = precio_texto(r.get('sale_price') or r.get('price') or '')
                if r.get(COL_PRECIO_TEXTO) and r[COL_PRECIO_TEXTO] != texto: pisados += 1
                r[COL_PRECIO_TEXTO] = texto; con_precio += bool(texto)
            nombres_mb += nomenclatura_mb(r)
            c = est['coches'].get(r['vehicle_id'])
            if c and c.get('estado') in ('lista', 'baja') and c.get('bunny') and c.get('foto_hash') == hashlib.sha1(r['image[0].url'].encode()).hexdigest()[:12]:
                originales = [r[col] for col in COLS_IMG if r.get(col)]
                nuevas = [c['bunny']] + originales
                for i, col in enumerate(COLS_IMG):
                    r[col] = nuevas[i] if i < len(nuevas) else ''
                con_imagen += 1
            w.writerow(r)
    print(f'{salida}: {len(filas)} filas, {con_imagen} con imagen corporativa, {con_precio} con precio en {COL_PRECIO_TEXTO}, {nombres_mb} Mercedes con nomenclatura corregida'
          + (f' · AVISO: {pisados} filas ya traían {COL_PRECIO_TEXTO} del feed y se han sustituido' if pisados else ''))
    return salida


def nombre_concesion(texto):
    return 'todo QUADIS' if not concesiones(texto) else ', '.join(x.split(' - ')[-1] for x in concesiones(texto))


def revision(a):
    est = cargar(a.carpeta)
    k = clave(est['concesion'])
    coches = [(v, c) for v, c in est['coches'].items() if c.get('estado') in ('lista', 'generado', 'rechazada')]
    filas = []
    for v, c in coches:
        filas.append(f'<tr><td class="info"><b>{html.escape(c["titulo"])}</b><br><small>{html.escape(c.get("concesion", ""))} · vehicle_id {v} · {c["estado"]}</small></td>'
                     f'<td><img src="{html.escape(c["foto"])}" loading="lazy"></td>'
                     f'<td><img src="{html.escape(c.get("bunny") or "")}" loading="lazy"></td></tr>')
    pagina = f'''<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Catálogo corporativo · {html.escape(nombre_concesion(est["concesion"]))}</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{{font-family:Montserrat,system-ui,sans-serif;margin:24px;color:#1a1a1a;background:#f6f6f6}}h1{{font-size:22px}}table{{border-collapse:collapse;width:100%}}
td,th{{border-bottom:1px solid #ddd;padding:8px;vertical-align:top;text-align:left}}img{{width:100%;max-width:420px;background:#eee}}td.info{{width:22%;font-size:14px}}small{{color:#666}}</style></head>
<body><h1>Catálogo corporativo · {html.escape(nombre_concesion(est["concesion"]))}</h1>
<p>{len(coches)} coches con imagen generada. Columna izquierda: foto actual en Meta. Derecha: imagen corporativa (fondo de madera, calidad extra). Generado el {datetime.date.today().isoformat()}.</p>
<table><tr><th>Coche</th><th>Foto actual</th><th>Imagen corporativa</th></tr>{"".join(filas)}</table></body></html>'''
    salida = os.path.join(a.carpeta, 'revision.html')
    open(salida, 'w', encoding='utf-8').write(pagina)
    print(f'{salida}: {len(coches)} coches')


def resumen(a):
    est = cargar(a.carpeta)
    from collections import Counter
    print(est['concesion'], Counter(c['estado'] for c in est['coches'].values()))
    for h in est['historial'][-5:]: print(' ', h)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('filtrar'); p.add_argument('feed'); p.add_argument('carpeta'); p.add_argument('--concesion', required=True); p.set_defaults(f=filtrar)
    p = sub.add_parser('descargar'); p.add_argument('carpeta'); p.add_argument('--max', type=int, default=0); p.set_defaults(f=descargar)
    p = sub.add_parser('csv'); p.add_argument('feed'); p.add_argument('carpeta'); p.add_argument('--concesion', required=True); p.add_argument('--base-url', required=True); p.set_defaults(f=escribir_csv)
    p = sub.add_parser('revision'); p.add_argument('carpeta'); p.add_argument('--base-url', required=True); p.set_defaults(f=revision)
    p = sub.add_parser('resumen'); p.add_argument('carpeta'); p.set_defaults(f=resumen)
    a = ap.parse_args(); a.f(a)


if __name__ == '__main__':
    main()
