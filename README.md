# Ruinas: Distrito 7

Shooter táctico de extracción en primera persona que corre en el navegador. El juego se hizo con **Claude** (Anthropic); solo el modelo del personaje se creó con **GPT Astra 6.3**. Entras en una ciudad en ruinas, registras cajas y cuerpos, te enfrentas a bots y a otros jugadores, y sales por la zona de extracción con lo que puedas cargar. Cada kilo cuenta: el peso afecta a la inercia, la resistencia y la velocidad.

## Cómo se juega

- **Objetivo:** llegar a la extracción del noreste (humo verde) y aguantar 8 segundos dentro del círculo. Si mueres, pierdes todo lo que llevabas.
- **Botín:** las cajas y los cuerpos se registran manteniendo F. Se abre una ventana con su contenido junto a tu mochila.
- **Peso:** a partir de 30 kg vas con sobrepeso; por encima de 55 kg no puedes correr.
- **Blindaje:** el casco y el chaleco reducen el daño y se desgastan con cada impacto.
- **Multijugador:** hasta 5 jugadores en la misma partida, entre ellos y contra los bots (PvP + PvE).

### Controles

| Tecla | Acción |
| --- | --- |
| WASD | Moverse |
| Shift | Correr (gasta resistencia) |
| Rueda | Velocidad de paso (6 niveles) |
| C | Agacharse |
| Espacio | Saltar; frente a un muro bajo (0,45–1,4 m), saltarlo |
| Q / E | Asomarse |
| Clic derecho | Apuntar con la mira telescópica (tocar o mantener) |
| Clic izquierdo | Disparar |
| R | Recargar |
| T | Revisar cargador |
| B | Modo de fuego (automático / semiautomático) |
| F | Registrar (mantener) / abrir |
| H | Botiquín |
| Tab o I | Inventario y equipo |
| M | Mapa |
| O | Distancia y dirección de la extracción |
| G | Soltar el objeto más pesado |
| Esc | Pausa |

En el inventario: **clic** mueve un objeto al otro lado o lo equipa, **arrastrar** lo coloca en la casilla que elijas, **R** lo gira mientras lo arrastras y **clic derecho** lo suelta al suelo.

## Cómo está hecho

Todo el juego está en un solo `index.html` con JavaScript sin compilar, sobre **Three.js r128**. Toda la ciudad (calles, edificios, casas transitables, plaza, metro, montañas y árboles) se modela y texturiza en Blender con un script de Python y se carga como glTF (`assets/*.glb`). El juego solo genera con Canvas 2D las texturas de efectos (humo, fuego, cráteres, cielo).

### Archivos

| Archivo | Contenido |
| --- | --- |
| `index.html` | El juego completo: escena, lógica, interfaz y red. |
| `assets/jorge.glb` | Modelo de los personajes (Jorge) en glTF 2.0: cuerpo, cara con gestos, pelo, brazos para la primera persona, fusil, sangre, esqueleto de 33 huesos, cámara subjetiva y 9 clips (Idle, Hold, Walk, Run, HeavyWalk, Jump, Vault, Death y HighVault). |
| `assets/city.glb` | La ciudad completa hecha en Blender (geometría y texturas, comprimida con Draco). |
| `assets/city.js` | Datos de juego de la ciudad, generados con ella: cajas de colisión, casas, cajas de botín, árboles, cráteres, charcos, cables y fuegos. |
| `assets/metro.glb`, `arboles.glb`, `montanas.glb` | Vagones del metro, árboles (palmas, guayacanes, cipreses) y montañas del valle. |
| `tools/blender_city.py`, `tools/ciudad_gen.py` | Scripts de Blender que generan y exportan todo lo anterior (ver abajo). |

Bibliotecas desde CDN: Three.js, `GLTFLoader`, `DRACOLoader` y `SkeletonUtils` (ejemplos de Three.js 0.128), PeerJS 1.5 y las fuentes Barlow y Barlow Condensed.

### Gráficos

- **Dos escenas:** se dibuja el mundo y, encima, el arma con las manos en una escena aparte con su propia cámara e iluminación. El arma se recoge si hay una pared delante para que no la atraviese.
- **Ciudad de Blender:** las piezas estáticas salen de Blender agrupadas por material en una sola malla cada una, para dibujarlas con pocas llamadas. Las texturas (ladrillo a la vista, fachadas con ventanas de aluminio y losas por piso, locales con cortinas metálicas y vitrinas, revoques de colores, asfalto, andenes, adoquín, lámina) se pintan con numpy dentro de Blender; los letreros de los locales y de la estación son texto en 3D.
- **Iluminación:** luz de atardecer con sombras dinámicas que siguen al jugador, luz de relleno, reflejos de entorno para el metal y los charcos, y partículas para humo, fuego, polvo y sangre.

### La ciudad

Se genera en Blender con una semilla fija (`tools/ciudad_gen.py`), así que todos los jugadores ven la misma. Las calles tienen anchos distintos y un bulevar central, y la ciudad se reparte en barrios:

- **Residencial:** casas de dos plantas en las que se puede entrar, con patio y muros bajos.
- **Comercial:** edificios con locales en la planta baja.
- **Bloques:** edificios de paneles con balcones.
- **Ruinas:** edificios derrumbados, cráteres y fuego.
- **Industrial:** naves de chapa, contenedores y vallas.
- **Plaza:** monumento, bancos y barricadas.
- **Centro (inspirado en el Parque Berrío de Medellín):** plaza de palmeras con estatua ecuestre, chazas con sombrilla y jardineras; al otro lado del bulevar, un palacio gótico de rombos blancos y negros con cúpula y una fila de cipreses; una iglesia colonial de dos torres al sur del parque y una torre aguja blanca al norte. Los edificios del centro son altos y de ladrillo naranja.
- **Metro elevado:** un viaducto recorre el bulevar norte-sur sobre pilares en la mediana, con la estación Parque Berrío junto a la plaza. Dos trenes de tres vagones circulan, frenan y esperan en la estación.
- **Alrededores:** edificios de fondo y las montañas del valle de Aburrá con las comunas subiendo por las laderas, bajo un cielo de día.

Los árboles se colocan al final de la generación, cuando ya existen todas las colisiones: un árbol solo se planta si su tronco no toca ninguna caja y su copa no atraviesa fachadas, farolas altas ni el viaducto; si no cabe, se prueba a desplazarlo o hacerlo más pequeño, y si aun así no cabe, no se planta. Los modelos de Blender solo se dibujan: sus cajas de colisión están en el código con las mismas medidas, así que la partida es idéntica aunque un modelo tarde en cargar (si no carga, se dibuja un sustituto sencillo).

Las casas transitables tienen paredes de 30 cm con cara exterior e interior, puertas y ventanas con marco, escalera de 15 peldaños, forjado con hueco y barandilla, tabique con puerta y balcón.

### Física y colisiones

- **Colisiones:** cajas alineadas con los ejes en una rejilla espacial de 8 m. El jugador es un cilindro que se separa de cada caja por el punto más cercano y sube escalones de hasta 45 cm.
- **Movimiento por subpasos:** el desplazamiento se divide en pasos de 10 cm para no atravesar paredes delgadas aunque baje la tasa de fotogramas.
- **Disparos:** rayos contra las cajas de colisión y contra las zonas de impacto de cada personaje (cuerpo y cabeza). El daño depende de la zona y del blindaje.

### Personajes y animación

- Todos los personajes son Jorge (`assets/jorge.glb`), con un `AnimationMixer` por personaje. Los clips se eligen y aceleran según la velocidad para que los pies no patinen:
  - **Idle** en reposo y **Hold** (fusil en alto) cuando apunta; **Walk** y **Run** según la velocidad.
  - **HeavyWalk**: jugadores con sobrepeso y bots malheridos.
  - **Jump** al saltar. La física hace el salto y se descuenta la subida de la pelvis del clip para no saltar dos veces.
  - **Vault** (muros de 0,45–0,95 m) y **HighVault** (hasta 1,4 m, con apoyo de manos y el fusil oculto): al pulsar Espacio frente a un muro con sitio encima y al otro lado. El avance sigue la curva de distancia del clip, estirada para que el centro del muro y el aterrizaje caigan donde están, y la altura se adapta al muro real.
  - **Death**: cae de espaldas, queda tendido con la sangre del modelo y el cuerpo se registra donde queda el torso.
- Las acciones que el modelo no trae se crean por código, girando huesos sobre las animaciones: inclinar el torso hacia el objetivo, retroceso al disparar, recarga y registrar agachado.
- El arma es el fusil del propio modelo (hueso `Utileria`): las manos lo sujetan en todos los clips.
- **Primera persona:** dos copias del modelo con el mismo clip. Los brazos (mangas, manos, reloj y fusil) se dibujan en la escena del arma, colocados respecto a la cámara subjetiva del modelo (hueso `Pecho`), como en su visor; encima se suman el balanceo, el retroceso, la carrera, la recarga y el botiquín. Al apuntar, el fusil alinea su mira con el centro y se pasa a la vista de la mira con más aumento. El cuerpo (sin cabeza ni brazos) camina, corre y se agacha con el jugador, y proyecta su sombra.
- Al saltar un muro, la cámara sigue a la del modelo (sube con él y mira hacia el muro); al morir, cae con el cuerpo y termina mirando al cielo, sin atravesar paredes.
- Los jugadores remotos publican además su sobrepeso y cada acción (salto, muro, muro alto) para que los demás la vean.

### Bots

Cada bot pasa por varios estados: patrullar entre cruces, buscar donde oyó o vio algo, y combatir. Ven con conos de visión y rayos que comprueban si hay obstáculos, y les cuesta más detectarte si vas agachado o quieto. En combate disparan ráfagas con precisión variable, se mueven de lado y recargan al vaciar el cargador. Cuando patrullan, a veces registran cajas y cuerpos, y lo que registran tiene menos botín para ti.

### Inventario

La mochila es una cuadrícula de 6×6 casillas y cada objeto ocupa su tamaño. La munición y los botiquines son objetos más: recargar y curarse los gasta. Lo que sueltas queda en un saco en el suelo que puedes volver a abrir.

### Multijugador

Usa **PeerJS** (WebRTC), con conexiones directas entre navegadores en estrella:

- Quien crea la sala es el **anfitrión**: recibe el estado de cada jugador y lo reenvía a los demás, unas 15 veces por segundo.
- **Estado de cada jugador:** posición, giro, mirada, agachado, salud, disparos e impactos.
- **Bots:** el anfitrión es el único que los simula. Publica su posición y estado, y los demás jugadores los reflejan con interpolación.
- **Impactos:** quien dispara decide si acertó y lo envía en una lista numerada. El destinatario aplica cada impacto una sola vez, con su blindaje. Los impactos a bots los aplica el anfitrión y luego reparte la baja.
- **Unirse:** se entra con un código de sala de 5 letras o con un enlace `?sala=CÓDIGO`. La sala admite 5 jugadores como máximo.

**Limitaciones:**
- Si el anfitrión sale, la partida termina para los demás.
- El botín no se sincroniza entre jugadores.
- Como cada jugador decide sus propios aciertos, está pensado para jugar entre amigos.

### Sonido

Todo el audio se sintetiza con la Web Audio API, a partir de ruido filtrado y osciladores:

- disparos con eco según la distancia
- pasos y crujido de equipo según el peso
- recarga, impactos, respiración al cansarse
- viento de ambiente y tiroteos lejanos

Los sonidos se colocan a izquierda o derecha según de dónde vienen.

## Ejecutarlo en local

Los modelos (`assets/*.glb`) se cargan por HTTP, así que hay que servir la carpeta por HTTP; abriendo `index.html` directamente desde el disco no carga.

```bash
python3 -m http.server 8000
```

Luego abre `http://localhost:8000` en un navegador con WebGL.

## Créditos

- **Juego:** diseño, código, ciudad, texturas, arma en primera persona, animaciones por código, bots, inventario, multijugador y sonido hechos con **Claude** (Anthropic).
- **Modelo del personaje** (`assets/jorge.glb`: malla, esqueleto, cámara subjetiva y sus 9 clips): creado con **GPT Astra 6.3**.

## Modelos de Blender

`tools/blender_city.py` (modelos singulares, metro, árboles y montañas) y `tools/ciudad_gen.py` (la ciudad completa) construyen todo con Python dentro de Blender (5.x) y lo exportan a `assets/`. Se ejecuta desde la línea de comandos:

```
blender City.blend --python tools/blender_city.py
```

o desde el MCP de Blender (`execute_code`), enviando `ciudad_gen.py` seguido de `blender_city.py` y definiendo antes `OUT_DIR` con la ruta de `assets`.

La geometría va a `city.glb` y todo lo que el juego necesita para jugar (colisiones, casas, cajas de botín, árboles ya comprobados, cráteres, cables, fuegos) a `city.js`, generados juntos, así que nunca se desfasan. El trazado de calles (`SX`, `SZ`, `BLV`) y las medidas del metro están repetidos en `ciudad_gen.py` y en `index.html` porque los bots patrullan por los cruces: si cambias uno, cambia el otro.

Para probar en local hace falta un servidor (los `.glb` no se cargan desde `file://`), por ejemplo `python -m http.server`.
