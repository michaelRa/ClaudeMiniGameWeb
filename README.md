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
| Espacio | Saltar |
| Q / E | Asomarse |
| Clic derecho | Apuntar (tocar o mantener) |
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

Todo el juego está en un solo `index.html` con JavaScript sin compilar, sobre **Three.js r128**. No usa imágenes externas: todas las texturas se generan con Canvas 2D al cargar. El único recurso aparte es el modelo de los personajes.

### Archivos

| Archivo | Contenido |
| --- | --- |
| `index.html` | El juego completo: escena, lógica, interfaz y red. |
| `jorge.json` | Modelo de los personajes en glTF 2.0 con los datos incluidos: esqueleto de 33 huesos y clips de reposo, caminar y correr. |

Bibliotecas desde CDN: Three.js, `GLTFLoader` y `SkeletonUtils` (ejemplos de Three.js 0.128), PeerJS 1.5 y las fuentes Barlow y Barlow Condensed.

### Gráficos

- **Dos escenas:** se dibuja el mundo y, encima, el arma con las manos en una escena aparte con su propia cámara e iluminación. El arma se recoge si hay una pared delante para que no la atraviese.
- **Geometría fusionada:** las piezas estáticas de la ciudad se agrupan por material en una sola malla cada una, para dibujarlas con pocas llamadas.
- **Texturas procedurales con relieve:** fachadas de paneles, ladrillo y revoco, locales comerciales, chapa, madera y pavimento. A cada una se le calcula un mapa de normales a partir de un mapa de alturas.
- **Iluminación:** luz de atardecer con sombras dinámicas que siguen al jugador, luz de relleno, reflejos de entorno para el metal y los charcos, y partículas para humo, fuego, polvo y sangre.

### La ciudad

Se genera con una semilla fija, así que todos los jugadores ven la misma. Las calles tienen anchos distintos y un bulevar central, y la ciudad se reparte en barrios:

- **Residencial:** casas de dos plantas en las que se puede entrar, con patio y muros bajos.
- **Comercial:** edificios con locales en la planta baja.
- **Bloques:** edificios de paneles con balcones.
- **Ruinas:** edificios derrumbados, cráteres y fuego.
- **Industrial:** naves de chapa, contenedores y vallas.
- **Plaza:** monumento, bancos y barricadas.

Las casas transitables tienen paredes de 30 cm con cara exterior e interior, puertas y ventanas con marco, escalera de 15 peldaños, forjado con hueco y barandilla, tabique con puerta y balcón.

### Física y colisiones

- **Colisiones:** cajas alineadas con los ejes en una rejilla espacial de 8 m. El jugador es un cilindro que se separa de cada caja por el punto más cercano y sube escalones de hasta 45 cm.
- **Movimiento por subpasos:** el desplazamiento se divide en pasos de 10 cm para no atravesar paredes delgadas aunque baje la tasa de fotogramas.
- **Disparos:** rayos contra las cajas de colisión y contra las zonas de impacto de cada personaje (cuerpo y cabeza). El daño depende de la zona y del blindaje.

### Personajes y animación

- Los bots y los demás jugadores usan el modelo glTF con un `AnimationMixer` por personaje. Los clips se eligen y aceleran según la velocidad para que los pies no patinen.
- Las acciones que el modelo no trae se crean por código, girando huesos sobre las animaciones: apuntar (el torso se inclina hacia el objetivo), retroceso al disparar, recarga y registrar agachado.
- Cada personaje lleva en las manos el mismo fusil que se ve en primera persona, unido a un hueso del torso.
- En primera persona, el jugador tiene cuerpo: el mismo modelo sin cabeza ni brazos, que camina, corre y se agacha con él.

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

El modelo se carga con `fetch`, así que hay que servir la carpeta por HTTP; abriendo `index.html` directamente desde el disco no carga.

```bash
python3 -m http.server 8000
```

Luego abre `http://localhost:8000` en un navegador con WebGL.

## Créditos

- **Juego:** diseño, código, ciudad, texturas, arma en primera persona, animaciones por código, bots, inventario, multijugador y sonido hechos con **Claude** (Anthropic).
- **Modelo del personaje** (`jorge.json`: malla, esqueleto y clips de reposo, caminar y correr): creado con **GPT Astra 6.3**.
