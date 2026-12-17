# Catálogo corporativo de QUADIS · imágenes homogéneas para los anuncios de catálogo de Meta

Proyecto interno de Smartbrand (sb). Criterio: Marc (paid) y Enric (fondo corporativo). Desarrollo: Josu. Cliente: Quadis.

## Qué es
Cada día, coger el feed de vehículos de QUADIS (unos 3.000 coches), sustituir la foto principal por el mismo coche en el plató corporativo (Magnific, 1:1) y publicar en Bunny dos CSV: el de todo QUADIS y el de Mercedes/Autolica (el que ya lee Meta). Lo hace la tarea programada «Catálogo QUADIS · catálogo completo: actualización diaria» a las 10:41 (Madrid). Todo el detalle: `docs/CATALOGO.md`.

## Al empezar una sesión
1. Leer `docs/CATALOGO.md` y la última entrada de `docs/BITACORA.md`. La tarea diaria trabaja directamente en `main`; una sesión de desarrollo trabaja en una rama y la junta a `main` al cerrar.
2. Quien escribe suele ser Josu.
3. Al terminar: actualizar `docs/CATALOGO.md` si cambia el estado, la bitácora, el ítem de Monday «Catálogo corporativo (imágenes de catálogo Meta) // QUADIS» (Portfolio 18402480506, ítem 13819515849) si cambia algún módulo, commit y push.

## Reglas
- **Meta no se toca.** Los CSV se publican en Bunny; quién los conecta en Meta lo decide Marc.
- No se tocan `vehicle_id` ni la estructura de columnas del feed. La URL publicada no puede fallar a la hora en que Meta lee (16:04).
- El estado del catálogo es `data/catalogo_piloto_quadis.json` (por coche: ids de Magnific, URL en Bunny, huella de la foto). Se commitea cada día con la bitácora. La carpeta de trabajo de la tarea se reconstruye desde ese JSON si no existe.
- El coche no se inventa: mismo coche, su color y forma, un solo coche, plató intacto. Lo que no cumple se repite una vez y después se rechaza con motivo.
- Créditos de Magnific: avisar si el saldo baja de 30.000.
- Secretos: nunca en el repo. Bunny como secretos de red (`storage.bunnycdn.com`, `api.bunny.net`); Magnific por conector.
- Idioma de todo: castellano.

## Estructura
- `scripts/catalogo/` `lote.py` (preparar · listar · anotar · cerrar · publicar · rechazar), `piloto.py` (filtrar, descargar, CSV, revisión, nomenclatura Mercedes), `componer.py` (compositor sin IA de la muestra del 18-11) · `data/` estado del catálogo, piloto de Autolica congelado, incidencias, fondos · `docs/` `CATALOGO.md` (estado y cómo funciona), `BITACORA.md` (una línea por día), `TAREA_DIARIA.md` (prompt de la tarea programada).
