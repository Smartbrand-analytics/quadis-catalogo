#!/usr/bin/env python3
"""Ayudante del piloto de catálogo: lo que va entre las llamadas a Magnific y la publicación diaria.

Las llamadas a Magnific (subir, recortar, generar, esperar) las hace la sesión de Claude Code; este script guarda
sus resultados en <carpeta>/piloto.json y hace todo lo demás. Clave de Bunny: la inyecta el entorno (no hace falta variable).

  preparar <carpeta> <feed_url> --concesion "..."  («todas» = todo QUADIS) descarga el feed, actualiza altas/bajas/cambios, baja las fotos nuevas
                                                    y deja en <carpeta>/pendientes.json los coches que hay que generar
  listar   <carpeta> <N> [estado] [--parte k/m] [--fondo F]  N coches en ese estado (por defecto «pendiente»), sin fotos
                                                    repetidas; --parte k/m reparte los pendientes entre m operadores en paralelo;
                                                    --fondo madera|concesion solo los coches que van con ese fondo
  fondo    <madera|concesion>                      referencia de Magnific y prompt exacto de ese fondo (data/fondos_catalogo.json)
  anotar   <carpeta> <campo>                       stdin {vehicle_id: id_magnific}; campo = original | recorte | generada
  cerrar   <carpeta> <base_url> [--fondo F]         stdin {vehicle_id: url_png}: JPG, sube a Bunny, marca «lista» y apunta su fondo
                                                    (--fondo concesion: ruta <id>_concesion.jpg; para pasar coches ya hechos)
  publicar <carpeta> <base_url> --concesion "..."  copia fotos idénticas, regenera CSV y revisión, sube y purga, guarda el estado en data/
"""
import argparse, csv, datetime, fcntl, hashlib, json, os, subprocess, sys
from collections import Counter

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PILOTO = os.path.join(RAIZ, 'scripts', 'catalogo', 'piloto.py')
# zona de almacenamiento de Bunny; plantillas.json era del repositorio del builder y no viene a este (18-12)
_PL = os.path.join(RAIZ, 'data', 'plantillas.json')
ZONA = (json.load(open(_PL))['validadores']['bunny']['storage_zone'] if os.path.exists(_PL)
        else 'smartbrand-validacion-html')
RAIZ_BUNNY = 'Quadis%20Social%20Ads%20Catalogo'


def ruta_bunny(k):
    # el catálogo completo («todas», clave «quadis») va en su propia carpeta; los pilotos por concesión, en piloto/<clave>
    return f'{RAIZ_BUNNY}/quadis' if k == 'quadis' else f'{RAIZ_BUNNY}/piloto/{k}'
PULLZONE = 5012038   # zona «smartbrand-validacion-html» del CDN
SIGUIENTE = {'original': 'subido', 'recorte': 'recortado', 'generada': 'generado'}
FONDOS = json.load(open(os.path.join(RAIZ, 'data', 'fondos_catalogo.json'), encoding='utf-8'))


def fondo_de(x):
    """Fondo que le toca a un coche (14-12): madera para Autolica y para todo Mercedes-Benz/smart (los que coinciden con
    el CSV de Autolica, aunque sean de otra concesión); el fondo de concesión para el resto de QUADIS. Mientras el fondo
    de concesión no esté activo (data/fondos_catalogo.json), todo va con madera."""
    if not FONDOS.get('concesion_activo'): return 'madera'
    t = x.get('titulo', '')
    if 'Autolica' in x.get('concesion', '') or 'Mercedes' in t or ' smart ' in f' {t.lower()} ': return 'madera'
    return 'concesion'


def fondo_hecho(x): return x.get('fondo', 'madera')   # todo lo generado antes del 14-12 lleva madera


def cargar(c): return json.load(open(os.path.join(c, 'piloto.json'), encoding='utf-8'))
def guardar(c, e): json.dump(e, open(os.path.join(c, 'piloto.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
def clave(concesion):
    if concesion.strip().lower() == 'todas': return 'quadis'
    return concesion.split(';')[0].split(' - ')[-1].strip().lower().replace('quadis ', '').replace(' ', '-')
def curl(*args): return subprocess.run(['curl', '-sS', '--fail-with-body', *args]).returncode == 0


def subir(local, destino, tipo):
    return curl('-o', '/dev/null', '-X', 'PUT', f'https://storage.bunnycdn.com/{ZONA}/{destino}', '-H', f'Content-Type: {tipo}', '--data-binary', '@' + local)


def sha(datos): return hashlib.sha256(datos).hexdigest()


class bloqueo:
    """Bloqueo exclusivo de <carpeta>/.lock mientras se lee, cambia y guarda piloto.json: varios operadores a la vez (30-11)."""
    def __init__(self, carpeta): os.makedirs(carpeta, exist_ok=True); self.f = open(os.path.join(carpeta, '.lock'), 'w')
    def __enter__(self): fcntl.flock(self.f, fcntl.LOCK_EX); return self
    def __exit__(self, *_): fcntl.flock(self.f, fcntl.LOCK_UN); self.f.close()


def publicar_fijo(local, destino, url_cdn, tipo, intentos=6):
    """Publica un archivo que se sobrescribe (CSV, revisión) y comprueba que el CDN sirve la versión nueva.

    Bunny replica tarde las sobrescrituras a sus réplicas (el CDN tira de Nueva York) y la purga por archivo no siempre
    basta (19-11): se borra antes de subir, se purga el archivo y, si el CDN sigue sirviendo la vieja, toda la zona."""
    import time, urllib.request
    objetivo = sha(open(local, 'rb').read())
    subprocess.run(['curl', '-sS', '-o', '/dev/null', '-X', 'DELETE', f'https://storage.bunnycdn.com/{ZONA}/{destino}'])
    if not subir(local, destino, tipo): print(os.path.basename(local), 'FALLO al subir'); return False
    for i in range(intentos):
        time.sleep(30)
        curl('-o', '/dev/null', '-X', 'POST', f'https://api.bunny.net/purge?url={url_cdn}&async=false')
        if i >= 1: curl('-o', '/dev/null', '-X', 'POST', f'https://api.bunny.net/pullzone/{PULLZONE}/purgeCache', '-H', 'Content-Type: application/json', '-d', '{}')
        time.sleep(5)
        try: servido = sha(urllib.request.urlopen(url_cdn, timeout=60).read())
        except Exception as ex: servido = str(ex)
        if servido == objetivo: print(os.path.basename(local), f'publicado y comprobado en el CDN (intento {i + 1})'); return True
    print(os.path.basename(local), 'AVISO: el CDN sigue sirviendo la versión anterior; repetir «publicar» más tarde'); return False


def preparar(a):
    c = a.carpeta; os.makedirs(c, exist_ok=True)
    if not os.path.exists(os.path.join(c, 'piloto.json')):          # carpeta nueva: parte del estado guardado en el repo
        guardar(c, json.load(open(os.path.join(RAIZ, 'data', f'catalogo_piloto_{clave(a.concesion)}.json'), encoding='utf-8')))
    feed = os.path.join(c, f'feed_{datetime.date.today().isoformat()}.csv')
    if not curl('-o', feed, a.feed_url): sys.exit('no se pudo descargar el feed')
    subprocess.run([sys.executable, '-I', PILOTO, 'filtrar', feed, c, '--concesion', a.concesion], check=True)
    # 30-12: un coche que vuelve de baja con su foto de siempre recupera su imagen; si la hizo con otro fondo
    # (madera de antes del 29-12 y ahora le toca concesión), se vuelve a generar con el que le toca (antes de descargar)
    e = cargar(c); hoy = datetime.date.today().isoformat()
    for x in e['coches'].values():
        if x['estado'] == 'lista' and x.get('alta') == hoy and fondo_de(x) != fondo_hecho(x): x['estado'] = 'pendiente'
    guardar(c, e)
    subprocess.run([sys.executable, '-I', PILOTO, 'descargar', c], check=True)
    e = cargar(c)
    for v, x in e['coches'].items():
        if x['estado'] == 'pendiente':
            f = os.path.join(c, 'fotos', v + '.jpg')
            if os.path.exists(f): x['contenido'] = hashlib.sha1(open(f, 'rb').read()).hexdigest()[:12]
    guardar(c, e)
    e['ultimo_feed'] = feed; guardar(c, e)
    pend = listar_(e, 1000, 'pendiente')
    json.dump(pend, open(os.path.join(c, 'pendientes.json'), 'w'), indent=0)
    print(f'feed: {feed} · a generar: {len(pend)} · estados {dict(Counter(x["estado"] for x in e["coches"].values()))}')


def listar_(e, n, estado, parte='0/1', fondo=None):
    """N coches en ese estado. `parte` k/m reparte los pendientes entre m operadores en paralelo (por vehicle_id), 30-11.
    `fondo` deja solo los coches que van con ese fondo (14-12)."""
    k, m = (int(t) for t in parte.split('/'))
    sel = {}; vistos = {(fondo_hecho(x), x.get('contenido')) for x in e['coches'].values() if x['estado'] not in ('pendiente', 'baja')}
    for v, x in e['coches'].items():
        if x['estado'] != estado: continue
        if int(v) % m != k: continue                           # el reparto vale para todos los estados (1-12)
        if fondo and fondo_de(x) != fondo: continue
        if estado == 'pendiente':
            c = (fondo_de(x), x.get('contenido'))
            if c in vistos: continue                           # misma foto y mismo fondo que otro coche: se copia al publicar
            vistos.add(c)
        sel[v] = x['foto'] if estado == 'pendiente' else x.get('magnific', {})
        if len(sel) >= n: break
    return sel


def cerrar(a):
    from PIL import Image
    e0 = cargar(a.carpeta); k = clave(e0['concesion']); m = json.load(sys.stdin); hechos = {}; fallos = []
    d = os.path.join(a.carpeta, 'generadas'); os.makedirs(d, exist_ok=True)
    # El fondo es el que le toca a cada coche (fondo_de) o el que fuerce --fondo (28-12, paso de coches hechos con madera
    # al fondo de concesión). Con fondo de concesión el JPG va a <id>_concesion.jpg: ruta propia para que el CDN y Meta no
    # sigan sirviendo de su caché la imagen de madera que tenía el coche (29-12: vale también para la tarea diaria)
    for v, u in m.items():                       # descargas y subidas fuera del bloqueo: pueden tardar minutos
        f = a.fondo or fondo_de(e0['coches'][v]); sufijo = '' if f == 'madera' else f'_{f}'
        png, jpg = os.path.join(d, v + sufijo + '.png'), os.path.join(d, v + sufijo + '.jpg')
        if not curl('-o', png, u): fallos.append(v); continue
        Image.open(png).convert('RGB').save(jpg, 'JPEG', quality=90)
        if not subir(jpg, f'{ruta_bunny(k)}/{v}{sufijo}.jpg', 'image/jpeg'): fallos.append(v); continue
        hechos[v] = (f, sufijo)
    with bloqueo(a.carpeta):
        e = cargar(a.carpeta)
        for v, (f, sufijo) in hechos.items():
            x = e['coches'][v]; x['bunny'] = f'{a.base_url}/{v}{sufijo}.jpg'; x['estado'] = 'lista'; x['fondo'] = f
        guardar(a.carpeta, e)
    print(f'{len(hechos)} listas · fallos {fallos} · estados {dict(Counter(x["estado"] for x in e["coches"].values()))}')


FEED_AUTOLICA = 'https://www.mercedesocasion.com/meta-vehiculos.csv'


def publicar_autolica(c, base_url):
    """El catálogo de Meta de Mercedes/Autolica sigue leyendo el CSV del piloto (piloto/autolica, 10-12). Se regenera cada
    día desde el feed de mercedesocasion.com (sus enlaces van a esa web) con el estado del catálogo completo: imágenes,
    nombres de Mercedes y precio del día. El feed de mercedesocasion.com solo sirve para esto; nunca para `preparar`."""
    conc = json.load(open(os.path.join(RAIZ, 'data', 'catalogo_piloto_autolica.json'), encoding='utf-8'))['concesion']
    feed = os.path.join(c, f'feed_autolica_{datetime.date.today().isoformat()}.csv')
    if not any(curl('-o', feed, FEED_AUTOLICA) for _ in range(3)):
        print('AVISO: no se ha podido descargar el feed de mercedesocasion.com; el CSV de Autolica no se ha actualizado'); return
    subprocess.run([sys.executable, '-I', PILOTO, 'csv', feed, c, '--concesion', conc, '--base-url', base_url], check=True)
    f = 'meta-vehiculos-autolica.csv'; base = base_url.replace('/quadis', '/piloto/autolica')
    publicar_fijo(os.path.join(c, f), f'{ruta_bunny("autolica")}/{f}', f'{base}/{f}', 'text/csv')


def publicar(a):
    c = a.carpeta; k = clave(a.concesion); n = 0
    with bloqueo(c):   # los operadores pueden estar anotando a la vez (30-11)
        e = cargar(c)
        listas = {(fondo_hecho(x), x.get('contenido')): x for x in e['coches'].values() if x['estado'] == 'lista'}
        for x in e['coches'].values():
            fc = (fondo_de(x), x.get('contenido'))              # ojo: «c» es la carpeta
            if x['estado'] == 'pendiente' and fc in listas:      # misma foto y mismo fondo (14-12)
                o = listas[fc]; x['magnific'] = dict(o.get('magnific', {})); x['bunny'] = o['bunny']; x['estado'] = 'lista'; x['fondo'] = fc[0]; n += 1
        guardar(c, e)
    print(f'{n} coches resueltos por foto idéntica')
    subprocess.run([sys.executable, '-I', PILOTO, 'csv', e['ultimo_feed'], c, '--concesion', a.concesion, '--base-url', a.base_url], check=True)
    subprocess.run([sys.executable, '-I', PILOTO, 'revision', c, '--base-url', a.base_url], check=True)
    for f, tipo in ((f'meta-vehiculos-{k}.csv', 'text/csv'), ('revision.html', 'text/html')):
        publicar_fijo(os.path.join(c, f), f'{ruta_bunny(k)}/{f}', f'{a.base_url}/{f}', tipo)
    if k == 'quadis': publicar_autolica(c, a.base_url)
    with bloqueo(c): e = cargar(c)   # estado fresco: puede haber avanzado mientras se subía
    json.dump(e, open(os.path.join(RAIZ, 'data', f'catalogo_piloto_{k}.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    subprocess.run([sys.executable, '-I', PILOTO, 'resumen', c])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = ap.add_subparsers(dest='cmd', required=True)
    p = s.add_parser('preparar'); p.add_argument('carpeta'); p.add_argument('feed_url'); p.add_argument('--concesion', required=True); p.set_defaults(f=preparar)
    p = s.add_parser('listar'); p.add_argument('carpeta'); p.add_argument('n', type=int); p.add_argument('estado', nargs='?', default='pendiente')
    p.add_argument('--parte', default='0/1', help='k/m: solo los pendientes de la parte k de m (operadores en paralelo)')
    p.add_argument('--fondo', choices=['madera', 'concesion'], help='solo los coches que van con ese fondo')
    p.set_defaults(f=lambda a: print(json.dumps(listar_(cargar(a.carpeta), a.n, a.estado, a.parte, a.fondo), ensure_ascii=False, indent=0)))
    p = s.add_parser('fondo'); p.add_argument('nombre', choices=['madera', 'concesion'])
    p.set_defaults(f=lambda a: print(json.dumps(FONDOS[a.nombre], ensure_ascii=False, indent=1)))
    p = s.add_parser('anotar'); p.add_argument('carpeta'); p.add_argument('campo', choices=list(SIGUIENTE))
    def anotar(a):
        m = json.load(sys.stdin)
        with bloqueo(a.carpeta):
            e = cargar(a.carpeta)
            for v, i in m.items(): x = e['coches'][v]; x.setdefault('magnific', {})[a.campo] = i; x['estado'] = SIGUIENTE[a.campo]
            guardar(a.carpeta, e)
        print(f'{len(m)} anotados como {SIGUIENTE[a.campo]}')
    p.set_defaults(f=anotar)
    p = s.add_parser('rechazar', help='deja un coche con su foto original (marcador «Recién llegado», foto parcial, generación mala)')
    p.add_argument('carpeta'); p.add_argument('vehiculo'); p.add_argument('nota')
    def rechazar(a):
        with bloqueo(a.carpeta):
            e = cargar(a.carpeta)
            x = e['coches'][a.vehiculo]; x['estado'] = 'rechazada'; x['nota'] = f'{a.nota} ({datetime.date.today().isoformat()})'
            guardar(a.carpeta, e)
        print(f'{a.vehiculo} rechazado: {a.nota}')
    p.set_defaults(f=rechazar)
    p = s.add_parser('cerrar'); p.add_argument('carpeta'); p.add_argument('base_url')
    p.add_argument('--fondo', choices=['madera', 'concesion'], help='fuerza el fondo de esta tanda (si no, el que le toca al coche)')
    p.set_defaults(f=cerrar)
    p = s.add_parser('publicar'); p.add_argument('carpeta'); p.add_argument('base_url'); p.add_argument('--concesion', required=True); p.set_defaults(f=publicar)
    a = ap.parse_args(); a.f(a)


if __name__ == '__main__':
    main()
