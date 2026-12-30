# Catálogo de QUADIS · imágenes corporativas para los anuncios de catálogo

Nota de traspaso del 26-11-2026, actualizada el 17-12-2026: desde el 17-12 el catálogo tiene **su propio repositorio** (`Smartbrand-analytics/quadis-catalogo`), separado del Ads Builder y de la Mesa (`quadis-social-ads`). **En una sesión del catálogo se lee esto y la última entrada de `BITACORA.md`.**

## Qué es
Meta enseña en los anuncios de catálogo la foto principal de cada coche (`image[0].url` del feed). Cada concesión
fotografía a su manera. Objetivo (petición de Marc, 12-11): cada día, coger el feed de QUADIS, sustituir la foto principal
por una imagen homogénea (el mismo coche en un plató corporativo, 1:1) y servir a Meta ese feed tratado en una URL fija.
No se tocan `vehicle_id` ni la estructura de columnas, y la URL no puede fallar cuando Meta lee.

## Dónde estamos
- **1-12: carga inicial del catálogo completo terminada.** Un solo CSV de todo QUADIS (3.010 coches de 23 concesiones el
  1-12, nuevos y KM0 incluidos), publicado en Bunny y comprobado en el CDN: es el que se servirá a Meta. Autolica queda
  integrado en el total: sus 888 imágenes del piloto se reutilizan tal cual (siguen en su carpeta de Bunny).
- Carga inicial (30-11 y 1-12): 2.107 coches nuevos con imagen a partir de 1.796 generaciones (el resto comparte foto con
  otro coche), 2 repeticiones y ≈258.500 créditos (incluye ≈12.000 de generaciones duplicadas por un fallo del reparto entre
  operadores, ya corregido). Saldo de Magnific al terminar: 97.821 (no da para un mes de altas: hay que ampliar).
- Sin imagen: 403705 (Aston Martin DBX, la foto da 403 en el servidor de Quadis), dos coches cuya «foto» es el marcador
  gris «Recién llegado, fotos próximamente» (524531 BMW iX, 522438 Defender) y 529372 (308 con foto de primer plano del
  frontal, sale deformado), marcados `rechazada` con nota; cuando Quadis suba la foto real, el feed los devuelve a
  pendiente y se generan solos.
- Primera actualización diaria del catálogo completo hecha a mano el 1-12 (22 altas, 3 cambios de foto, 57 bajas; saldo
  de Magnific 95.064).
- Revisión de `revision.html` (ya no es tarea pendiente desde el 18-12). Dudas que apuntaron los operadores: Land Rover muy grandes
  (489707, 523671), coches bajos y anchos con la sala sin focos (513124, 522304, 522714, 524723), Qashqai gris verdoso que
  sale gris plata (524795, 524809), BMW X1 528471 de foto oscura, T-Roc 528465 descentrado, MG4 525044 en picado. Los
  carteles de concesionario que ya traía la foto («Approved», «Seminuevos certificados»…) se aceptan como la matrícula QUADIS.
- **Tarea programada diaria** a las 10:41 (Madrid), ya con el texto del catálogo completo (cambiada el 1-12 con permiso de
  Josu): descarga el feed de quadis.es, aplica altas, bajas, cambios de foto y precios, revisa las fotos nuevas en hoja de
  contactos (marcadores y fotos parciales → `lote.py rechazar`), genera, publica, apunta en la bitácora y avisa si el saldo
  de Magnific baja de 30.000. Con más de 120 coches delega en operadores Sonnet por mitades.
- Cómo se hizo la carga: operadores (agentes de apoyo) en paralelo, uno por mitad de los pendientes (`listar --parte 0/2`
  y `1/2`), 12 trabajos de Magnific cada uno; a partir del 1-12 con Sonnet (misma calidad, Magnific hace la imagen;
  cada operador cierra entre 40 y 200 coches antes de quedarse sin contexto). `publicar` se puede ejecutar con operadores
  en marcha (bloqueo de archivo).
- **4-12: nomenclatura de Mercedes-Benz** (criterio del cliente). `piloto.py` (`nomenclatura_mb`, dentro de
  `escribir_csv`) corrige en el CSV las filas de Mercedes-Benz, Mercedes-Benz Industriales y AMG: sin la marca delante del
  modelo y con el año al final («GLA 250 4MATIC 2026», no «2026 Mercedes-Benz GLA GLA 250 4Matic»); «Clase» solo con modelos de una letra
  («Clase A», pero «GLA», «GT»); AMG como «Mercedes-AMG GLE Coupé 53 Hybrid 4MATIC+»; «4MATIC», «200d» y «Paquete
  Night». La versión se conserva entera (solo se quita la marca y el modelo repetido). En la descripción, «el GLE Coupé de
  Mercedes-Benz». No toca imagen ni precio ni otras marcas. Se aplica cada día al publicar. Decidido por Josu el 4-12: letra
  del motor separada y año al final del título (solo en Mercedes). **22-12: la letra del motor va pegada a la cifra («200d», «350de», «250e»)**, por indicación de la agencia de marca de Mercedes (Josu); del 4-12 al 21-12 iba separada.
- Piloto Autolica (20-11 → 30-11): 888 coches. **Meta (catálogo de Mercedes/Autolica) sigue leyendo su CSV**
  (`…/piloto/autolica/meta-vehiculos-autolica.csv`): Marc vio el 7-12 títulos sin corregir y un SL vendido. Desde el 10-12
  `publicar` lo regenera cada día desde el feed de mercedesocasion.com (sus enlaces) con nuestras imágenes, los nombres de
  Mercedes y el precio del día (886 coches el 10-12). Copia del congelado: `meta-vehiculos-autolica_congelado_2026-11-30.csv`
  en la misma carpeta. Lo que lea Meta para el resto de marcas no lo sabemos: preguntar a quien gestione los catálogos.

## Dónde está cada cosa
| Qué | Dónde |
|---|---|
| Repositorio | `Smartbrand-analytics/quadis-catalogo`, rama `main` (hasta el 17-12 era la rama `catalogo-muestra` de `quadis-social-ads`, que se conserva congelada unos días) |
| Scripts | `scripts/catalogo/lote.py` (preparar · listar · anotar · cerrar · publicar), `piloto.py` (filtrar, descargar, CSV, revisión), `componer.py` (compositor sin IA de la muestra del 18-11). `--concesion todas` = todo el feed |
| Estado del catálogo completo | `data/catalogo_piloto_quadis.json` (por coche: ids de Magnific, URL de Bunny, huella de la foto). Carpeta de trabajo `/home/user/trabajo_catalogo/diario_quadis`; si no existe, `lote.py preparar` la crea desde aquí |
| Estado del piloto Autolica | `data/catalogo_piloto_autolica.json` (congelado el 30-11) |
| Incidencias aceptadas | `data/catalogo_piloto_autolica_incidencias.csv` (32 imágenes sin matrícula; decisión de Josu: se quedan así) |
| Feed de todo QUADIS | `https://www.quadis.es/meta-vehiculos.csv` (Meta lo lee a las 16:04; se regenera por la mañana) |
| Feed del piloto | `https://www.mercedesocasion.com/meta-vehiculos.csv` (grupo Autolica): solo para regenerar el CSV de Autolica en `publicar` (enlaces a mercedesocasion.com); nunca para `preparar` |
| Publicado en Bunny (catálogo completo) | `https://smartbrand-validacion-html.b-cdn.net/Quadis%20Social%20Ads%20Catalogo/quadis/`: `meta-vehiculos-quadis.csv` (**el que leerá Meta**), `revision.html` y `<vehicle_id>.jpg` de los coches nuevos; las imágenes de Autolica siguen en `…/piloto/autolica/<vehicle_id>.jpg` |
| Magnific | Cuenta de ai@sb.digital, plan Pro (desde el 28-12). Carpeta «Catálogo QUADIS» `6e678a2f-09a1-4427-bc52-e58b3667fa58`; fondo de referencia «madera D» `dtYCffaXSL` (subido el 28-12 desde Bunny, `muestra/ia_calido/madera_D.jpg`, 2048 px; probado con el 531169, correcto). Del 17-12 al 27-12, cuenta ai.design: carpeta `7f4e6113-86a0-4be1-866c-f3a1f1d99f1d`, madera `u5XJ5i2QLD`. En la cuenta antigua (exlab): carpeta `e537cfbf-7fb5-4051-aca6-32167f17d287`, madera `N2Hlfqk6D9`, piloto «Piloto Autolica» `0026da5f-103d-4728-b83e-fa3b122822f9`, fondo de concesión `1lh85s2r4r` (no visibles desde la cuenta nueva) |
| Muestra del 18-11 (fondos y niveles) | `…/Quadis%20Social%20Ads%20Catalogo/muestra/muestra.html` |

## Cómo se hace un coche
1. `creations_upload_image` con la URL de la foto original → `images_remove_background` (3 créditos).
2. `images_generate`, 1:1, `resolution` 2k, con dos referencias: el recorte y `dtYCffaXSL`. Nivel «calidad extra» (135 créditos, 2048 px). El
   prompt exacto está en la tarea programada, y se copia sin cambios.
3. Revisar con `creations_read`: fondo intacto, el mismo coche y uno solo. Si sale un segundo coche, se repite una vez
   añadiendo «Show only this single car: no other vehicles anywhere in the scene.».
4. `lote.py cerrar` (JPG, sube a Bunny) y, al final del día, `lote.py publicar` (CSV y revisión, purga y comprobación del CDN).

Las llamadas a Magnific se hacen hoy con el conector de Magnific de Claude (plan Plus). Por eso el día a día lo hace una
sesión de Claude y no n8n.

## Costes (medidos)
- **138 créditos por coche** (135 generación + 3 recorte). Repeticiones: 1 de cada ~950. Las fotos idénticas se reutilizan.
- Piloto hasta el 25-11: ≈131.000 créditos (≈126.800 producción + ≈4.400 pruebas).
- **Ampliación a todo QUADIS**: 2.118 coches nuevos ≈ 292.000 créditos (≈300.000 con repeticiones), unos 155 € a
  precio Pro. Diario estimado: 17–34 altas + ~4 cambios de foto ≈ 120.000 créditos/mes (83.000–161.000), unos 62 €/mes.
- **Decidido el 26-11 (Josu): la carga completa va al nivel máximo, 135 créditos por coche (138 con el recorte).** Queda
  descartado el nivel de 65 créditos (Nano Banana 2.1 a 2K; habría sido ≈144.000 la carga y ≈59.000 al mes).
- Al hacer la carga completa se descarga el feed del día y se publica el CSV con el precio de todos los coches
  actualizado (`custom_label_1`), no solo los de imagen nueva.
- Saldo de Magnific el 25-11: 363.738 créditos (plan Plus); el 1-12, tras la carga inicial: 97.821. Carga inicial real:
  ≈258.500 créditos por 1.796 generaciones (≈144 por generación con duplicados y repeticiones).

## Claude: qué consume
- Este trabajo va con la **suscripción**: los límites son por ventanas de 5 horas y semanales, compartidos con Marc, Nacho y Enric.
- Hasta el 26-11 la tarea diaria corría dentro del hilo del builder (≈890.000 tokens de contexto): ≈9 $/día a
  precio de API. En un hilo propio se estima 1–1,5 $/día.
- Si el proceso pasa a n8n, Claude solo se usaría para un control de calidad opcional (Haiku 5.5, por API): menos
  de 1 $ la carga inicial y céntimos al día.

## Decisión abierta: cómo escalar a 3.000 coches
1. **Magnific Business (API) + n8n**. n8n lo hace todo solo: feed, comparación, Magnific por API, Bunny y CSV. La API de
   Magnific (`api.magnific.com`, cabecera `x-magnific-api-key`) solo está en los planes Business y Enterprise según su
   documentación. Por confirmar con Magnific: precio, si los créditos se comparten con el plan y si la API tiene Nano Banana
   2.1 con imagen de referencia y el recorte. En n8n haría falta la credencial «Magnific API».
2. **Seguir en Plus con un sistema mixto**. n8n hace lo mecánico y una sesión corta de Claude genera cada día solo las altas
   con el conector. La carga inicial de 2.118 coches se reparte en varias sesiones.

Recomendación del 26-11: empezar por la 2 y pasar a la 1 si Marc aprueba Business. Lo de n8n sirve para las dos.
Antes de la carga inicial: el nivel ya está decidido (135). Falta el cupo de créditos: con el saldo del 25-11 (363.738)
la carga dejaría ~70.000, que no cubre el mes siguiente (≈120.000).

## Tareas (18-12, Josu)
Desde el 18-12 el catálogo tiene **solo dos tareas** (en Monday «Herramientas IA | Tareas»). Los dos catálogos (todo QUADIS
y Mercedes/Autolica) ya están conectados en Meta.
1. **Tarea diaria** (activa): actualizar los dos CSV cada día. Ver `TAREA_DIARIA.md`.
2. **Fondo distinto para los que no son Mercedes**: pendiente del ok de finanzas para el gasto de créditos. Con el ok: subir
   el fondo L a la cuenta nueva de Magnific (sigue en la antigua), encender el interruptor y cambiar la tarea diaria.
   Historia de la elección del fondo, abajo.

### Historia del fondo propio para QUADIS
**Fondo propio para QUADIS (14-12).** El cliente pide que Autolica y QUADIS no compartan concesionario: la madera
  (`N2Hlfqk6D9`) se queda en Autolica. Propuestas, probadas con Tiguan, Ibiza y Formentor (`muestra/fondos_quadis_2026-12-14.jpg`):
  A estudio blanco con línea amarilla (`1lhBNi4r4r`) · B showroom grafito (`vQTzLUFa47`) · C hormigón y cristal
  (`0e97fq1TfW`) · D plaza exterior (`s7EmZV4l8e`). Josu las descarta: tiene que seguir siendo un concesionario por dentro,
  con materiales nobles y cálidos como la madera. Segunda ronda, probada con MG3 rojo, Sportage gris oscuro y Qashqai azul
  (`muestra/fondos_quadis_2026-12-14_b.jpg`): E nogal y travertino (`nVOgShdYQD`) · F piedra caliza y roble
  (`s7Emhzhl8e`) · G mediterráneo, vigas, barro y olivos (`p8R491Zehw`) · H pabellón de madera con lucernario
  (`vQTznyDa47`). Tercera ronda, siguiendo una referencia del cliente (anuncio de Nissan Juke: showroom de noche, madera
  oscura, luz cálida y el coche sobre una plataforma circular iluminada), probada con Tiguan blanco, MG3, Sportage y
  Qashqai (`muestra/fondos_quadis_2026-12-14_c.jpg`): I nogal con líneas de luz y plataforma (`jUftr6iLD0`) · J roble
  ahumado y mármol oscuro con plataforma (`aFVYhlyfSh`). Para la producción, el prompt añade «standing on top of the
  round display platform». Josu: no se parece; tiene que parecer una concesión, no una exhibición (y olvidar las
  referencias de madera). Cuarta ronda, generada con la referencia del cliente como imagen de ambiente
  (`muestra/referencia_cliente_2026-12-14.jpg`) y probada con Tiguan, MG3 y Sportage
  (`muestra/fondos_quadis_2026-12-14_d.jpg`): K zona de venta con mesas y oficinas acristaladas (`9ZxKR40NYZ`) ·
  L recepción, zona de espera y cristalera al anochecer (`hu0nuE9vqL`). Variantes sin probar: `jUfmSx5LD0` (K),
  `CqD0qq5EEy` (L). El prompt de producción cambia: «on the floor in the foreground of the exact car dealership…»,
  describe ese fondo y añade «Show only this single car». Josu: sin sillas ni mesas. Versiones sin muebles, probadas
  con Tiguan y MG3 (`muestra/fondos_quadis_2026-12-14_e.jpg`): K exposición y oficinas acristaladas vacías
  (`xSatZaljfW`; variante `4Rr5prC9Aa`) · L entrada con cristalera al anochecer (`fHMcUXoCDY`; variante `1lh83uvr4r`).
  En el prompt de producción, «no furniture». Josu: menos brillo, más natural. Versiones con suelo mate y luz de tarde,
  probadas con Tiguan y MG3 (`muestra/fondos_quadis_2026-12-14_f.jpg`): K (`CqD0cSDEEy`; variante `nVOUSvoYQD`) ·
  L (`mEczGSchJQ`; variante `SyFCfTRUb8`). El prompt de producción pide «matte grey floor tiles, soft natural late
  afternoon light… soft natural shadow and no strong reflections… natural, understated photograph, not glossy».
  Josu: «pasar la pulidora» para que el coche se refleje algo. Punto intermedio con suelo satinado, probado con Tiguan y
  MG3 (`muestra/fondos_quadis_2026-12-14_g.jpg`): **K satinado (`6AL1PNfiJO`; variante `EbpTvEJuuO`) · L satinado
  (`1lh85s2r4r`; variante `gOQfLOOSXO`)**. El prompt de producción pide «lightly polished satin grey floor tiles… a soft,
  slightly blurred reflection of the car on the satin floor, subtle and natural, not a mirror».
  **Decisión (Josu, 14-12): fondo de QUADIS = L satinado (`1lh85s2r4r`)**; Autolica sigue con la madera (`N2Hlfqk6D9`).
  **Regla (Josu, 14-12):** madera para Autolica y para todo Mercedes-Benz/smart, también en el CSV de QUADIS (son los que
  coinciden con el CSV de Autolica; incluye los 3 Mercedes de Auto95, British y Munich y los FUSO de Autolica); fondo de
  concesión para el resto (≈2.109 coches hoy). En código: `data/fondos_catalogo.json` (referencia y prompt de cada fondo,
  interruptor `concesion_activo`), `lote.py fondo <nombre>`, `lote.py listar … --fondo <nombre>`; `cerrar` apunta el fondo
  de cada coche y las fotos repetidas solo se copian entre coches del mismo fondo. Interruptor apagado: todo sigue con
  madera. Rehacer los ≈2.109 coches ya hechos costaría ≈285.000 créditos (reusando recortes): pendiente del ok de finanzas.
  Hasta entonces la tarea diaria sigue con la madera.
  **28-12: fondo rehecho en la cuenta nueva (`vQeKNSla47`) y primer lote de 100 coches que no son Mercedes publicado con él** (`lote.py cerrar … --fondo concesion`, imagen en `quadis/<id>_concesion.jpg`). **29-12: interruptor encendido (Josu)**: los coches nuevos o con foto nueva que no son Mercedes salen ya con el fondo de concesión; Mercedes/smart/Autolica con madera. La tarea diaria genera en dos pasadas (`listar --fondo madera` y `--fondo concesion`). Los hechos con madera se pasan por lotes: 29-12 y 30-12, todos pasados: 1.974 coches con fondo de concesión. Con madera solo quedan Mercedes/smart/Autolica y 2 coches (525044, foto parcial; 530301, foto 403). La luz cálida del fondo tiende a calentar grises y blanquear azules muy claros: revisar el color y repetir con el color escrito en el prompt.

## Reglas
- Meta no se toca desde aquí. Nada del feed ni del catálogo actuales de Quadis: el piloto va en paralelo.
- Secretos fuera del repositorio. Bunny va con los secretos de red del entorno (cabecera `AccessKey`); los scripts no piden variable.
- Commits como `git -c user.name="Josu Tellaeche"`. Una línea por día en `BITACORA.md` («· Josu»).
- Castellano en todo y explicaciones en llano para Josu.

## Lecciones que conviene no olvidar
- Magnific a veces responde 403 o «Could not verify folder access». Se repite sin cargo. Si se escribe mal un parámetro
  32 veces, la herramienta se bloquea media hora.
- Las fotos repetidas se detectan por contenido, no por el nombre del archivo.
- La IA a veces escribe «QUADIS» en la matrícula o la borra. Se acepta.
- Las fotos con dos coches (exposición, renders) dan un segundo coche: se resuelve con «solo este coche».
- La URL de resultado de `creations_wait` puede caducar o dar 404 al descargar (30-11, un caso de 28). La buena es la
  `previewUrl` de `creations_read` sin `&w=1024&preview=1`; con ella `cerrar` funciona a la primera.
- El control de permisos de la sesión rechaza a veces al azar alguna llamada a Magnific (subidas). Se repite y pasa.
- Bunny tarda en replicar las sobrescrituras. `publicar` borra, sube, purga y comprueba lo que sirve el CDN.
- Algunas «fotos» del feed son el marcador gris «Recién llegado, fotos próximamente»: Magnific genera un coche con funda.
  Antes de subir una tanda, mirar las fotos en una hoja de contactos y dejar esos coches en `rechazada` con nota.
- Con varios operadores a la vez, `listar --parte k/m` reparte por `vehicle_id` en todos los estados (el 1-12 solo
  repartía los pendientes y dos operadores remataron los mismos coches: ≈12.000 créditos de más).
- El feed del catálogo completo es `www.quadis.es/meta-vehiculos.csv`; el de `mercedesocasion.com` es solo Autolica (912
  coches). Si se usa por error, `preparar` da de baja 2.000 coches: restaurar `piloto.json` desde `data/` y repetir.
- Los límites de gasto de la suscripción de Claude (ventana de 5 h) paran a los operadores a medias; el estado guarda cada
  paso y se retoma con `listar <estado> --parte`. Sonnet para los operadores gasta mucho menos y la calidad es la misma.
- Dominios que necesita el entorno: `www.quadis.es`, `www.mercedesocasion.com` y `pikaso.cdnpk.net` (descargas de Magnific),
  además de Bunny.
