# Ruinas: Distrito 7

Shooter táctico de extracción en primera persona que corre en el navegador. El juego se hizo con **Claude** (Anthropic); solo el modelo del personaje se creó con **GPT Astra 6.3**. Entras de noche en una ciudad en ruinas, registras cajas y cuerpos, te enfrentas a bots y a otros jugadores, y sales por la zona de extracción con lo que puedas cargar. Cada kilo cuenta: el peso afecta a la inercia, la resistencia y la velocidad.

## Cómo se juega

- **Objetivo:** llegar a la extracción del noreste (humo verde) y aguantar 8 segundos dentro del círculo. Si mueres, pierdes todo lo que llevabas.
- **Botín:** las cajas y los cuerpos se registran manteniendo F. Se abre una ventana con su contenido junto a tu mochila.
- **Peso:** a partir de 30 kg vas con sobrepeso; por encima de 55 kg no puedes correr.
- **Blindaje:** el casco y el chaleco reducen el daño y se desgastan con cada impacto.
- **Explorar:** se puede entrar en la iglesia, en los vestíbulos de las torres y edificios altos y, en ascensor, en su último piso, con vistas a toda la ciudad. Al acercarse a una puerta o a un ascensor aparece el aviso «F — …».
- **Multijugador:** hasta 5 jugadores en la misma partida, entre ellos y contra los bots (PvP + PvE).
- **Personaje y arma:** en el menú (y en la pausa) eliges personaje (Jorge o Parche) y arma: el fusil moderno con mira holográfica, el fusil de Jorge con mira telescópica o el fusil clásico de madera del primer juego. La elección se guarda en el navegador y los demás jugadores te ven con ella.
- **Metro:** desde el bulevar, una escalera sube a cada andén de la estación Parque Berrío. Cuando el tren para, abre las puertas del lado del andén; si subes, te lleva hasta el final de la línea y vuelve a la estación.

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
| F | Registrar (mantener) / abrir; abrir y cerrar puertas, llamar al ascensor y elegir piso (dentro de la cabina) |
| H | Botiquín |
| Tab o I | Inventario y equipo |
| M | Mapa |
| O | Distancia y dirección de la extracción |
| G | Soltar el objeto más pesado |
| Esc | Pausa |

En el menú, **Gráficos** elige la calidad (Baja, Media, Alta o Ultra); se guarda en el navegador y se aplica al recargar.

En el inventario: **clic** mueve un objeto al otro lado o lo equipa, **arrastrar** lo coloca en la casilla que elijas, **R** lo gira mientras lo arrastras y **clic derecho** lo suelta al suelo.

## Cómo está hecho

Todo el juego está en un solo `index.html` con JavaScript sin compilar, sobre **Three.js r128**. Toda la ciudad (calles, edificios, casas transitables, plaza, metro, montañas y árboles) se modela y texturiza en Blender con un script de Python y se carga como glTF (`assets/*.glb`). El juego solo genera con Canvas 2D las texturas de efectos (humo, fuego, cráteres, halos) y el mapa de luz de las farolas.

### Archivos

| Archivo | Contenido |
| --- | --- |
| `index.html` | El juego completo: escena, lógica, interfaz y red. |
| `assets/jorge.glb` | Modelo de los personajes (Jorge) en glTF 2.0: cuerpo, cara con gestos, pelo, brazos para la primera persona, fusil, sangre, esqueleto de 33 huesos, cámara subjetiva y 9 clips (Idle, Hold, Walk, Run, HeavyWalk, Jump, Vault, Death y HighVault). |
| `assets/parche.glb` | Segundo personaje (Parche, V7): mismo esqueleto de 33 huesos y los mismos 9 clips que Jorge, con su propia malla, ropa y cara. La mitad de los enemigos lo usa. |
| `assets/city.glb` | La ciudad completa hecha en Blender: geometría en trozos de 65 m con su nivel de detalle, texturas con mapas de normales y máscaras de luz de ventanas (comprimida con Draco). |
| `assets/city.js` | Datos de juego de la ciudad, generados con ella: cajas de colisión, casas, cajas de botín, árboles, cráteres, charcos, cables, fuegos y las ~500 luces de la ciudad (farolas, letreros, semáforos, balizas). |
| `assets/metro.glb`, `arboles.glb`, `montanas.glb` | Materiales de los vagones del metro (los vagones huecos, con interior y puertas, se arman en `index.html` con sus medidas), árboles (palmas, guayacanes, cipreses) y montañas del valle. |
| `assets/interiores.glb` | Interiores explorables (iglesia y 8 edificios con vestíbulo y último piso) con la luz de sus lámparas y la oclusión ambiental precalculadas por vértice. Se carga al acercarse. |
| `assets/vehiculos.glb` | Siete coches (sedán, hatchback, taxi, SUV, camioneta, deportivo y de lujo) en dos niveles de detalle. |
| `assets/fusil.glb` | Fusil de la vista en primera persona, con mira holográfica. |
| `tools/blender_city.py`, `tools/ciudad_gen.py`, `tools/interiores.py`, `tools/vehiculos.py`, `tools/fusil.py` | Scripts de Blender que generan y exportan todo lo anterior (ver abajo). |

Bibliotecas desde CDN: Three.js, `GLTFLoader`, `DRACOLoader`, `SkeletonUtils`, `EffectComposer` y `UnrealBloomPass` (ejemplos de Three.js 0.128), PeerJS 1.5 y las fuentes Barlow y Barlow Condensed.

### Gráficos

- **Dos escenas:** se dibuja el mundo y, encima, el arma con las manos en una escena aparte con su propia cámara e iluminación. El arma se recoge si hay una pared delante para que no la atraviese.
- **Ciudad de Blender:** las piezas estáticas salen de Blender en trozos de 65 m (un objeto por trozo con todos sus materiales), para que la cámara descarte los que no ve; las piezas pequeñas (barandas, rejas, escombros, jardineras) van en un objeto de detalle por trozo que se oculta a distancia (LOD). Las texturas PBR (ladrillo, fachadas con ventanas y losas por piso, muros cortina, paneles, locales con cortinas metálicas y vitrinas, revoques, teja de barro, piedra, asfalto, andenes, adoquín, lámina) se pintan con numpy dentro de Blender, cada una con su mapa de normales sacado de su relieve; los letreros son texto en 3D.
- **Noche:** cielo hecho con un shader (degradado con el resplandor anaranjado de la ciudad en el horizonte, estrellas que titilan, nubes que se mueven y luna), niebla del mismo tono, luna fría con sombras suaves y luces de los barrios en las montañas (miles de puntos en una sola llamada).
- **Luces de la ciudad:** unas 500 (farolas de sodio cálidas y LED frías, apliques de las casas, guirnaldas, letreros, vallas, semáforos y balizas de los edificios altos). Todas pintan un mapa de luz de 512 × 512 que ilumina el suelo y la parte baja de las fachadas; las más cercanas a la cámara (de 3 a 12 según la calidad) se convierten en luces reales con brillo especular, con un fundido para que no salten. Cada una tiene su halo y su reflejo alargado en el asfalto mojado. Los semáforos cambian de verde a ámbar y rojo por sentido, las balizas parpadean y algunas farolas de las ruinas fallan.
- **Ventanas:** las fachadas traen una máscara con el interior de cada ventana; el shader enciende cada ventana según su posición (unas cálidas, otras frías, alguna con el parpadeo de un televisor) y cambia algunas de vez en cuando. Las casas tienen ventanas iluminadas que solo se ven desde fuera.
- **Superficies:** el asfalto está mojado y tiene charcos según un ruido en coordenadas del mundo (menos rugosidad, color más oscuro y reflejos del entorno); los andenes solo húmedos. Todas las texturas varían de color a gran escala para que no se note la repetición y oscurecen la base de las paredes (oclusión aproximada). El vidrio y el metal reflejan un entorno nocturno con luces de colores, y el palacio, la iglesia y la torre tienen focos que los iluminan desde abajo.
- **Posproceso:** la escena se dibuja en HDR (media coma flotante, con MSAA en WebGL2), luego bloom moderado, tone mapping ACES, gradación (sombras frías, luces cálidas), viñeta y grano; sin MSAA se usa FXAA. En calidad Baja se dibuja directo, sin posproceso.
- **Calidad gráfica:** Baja, Media, Alta y Ultra cambian la resolución, el posproceso, el MSAA, el número de luces reales, el tamaño del mapa de sombras, la distancia del detalle y la de los reflejos.
- **Efectos:** reflejos de entorno para el metal y los charcos, y partículas para humo, fuego, polvo y sangre.

### La ciudad

Se genera en Blender con una semilla fija (`tools/ciudad_gen.py`), así que todos los jugadores ven la misma. Las calles tienen anchos distintos y un bulevar central, y la ciudad se reparte en barrios:

- **Residencial:** casas de dos plantas en las que se puede entrar, con antejardín (césped, setos, flores y sendero), muros bajos y, a veces, cochera. Cada casa tiene su cubierta (azotea con tanque, terraza con pérgola y bombillos, tejado a dos aguas o a cuatro aguas con teja de barro), zócalo de piedra, esquineras, cornisa, carpintería de color, aplique junto a la puerta, toldos y jardineras.
- **Comercial:** edificios con locales en la planta baja (letreros de caja de luz o de neón y vitrinas iluminadas), pilastras, cornisas, aires acondicionados, vallas luminosas en las azoteas, letreros verticales de neón y franjas de LED; y torres de oficinas de vidrio con retranqueo, aletas de aluminio, coronación iluminada y baliza.
- **Bloques:** edificios de paneles con balcones.
- **Ruinas:** edificios derrumbados, cráteres y fuego.
- **Industrial:** naves de chapa, contenedores y vallas.
- **Plaza:** monumento, bancos y barricadas.
- **Centro (inspirado en el Parque Berrío de Medellín):** plaza de palmeras con estatua ecuestre, chazas con sombrilla y jardineras; al otro lado del bulevar, un palacio gótico de rombos blancos y negros con cúpula y una fila de cipreses; una iglesia colonial de dos torres al sur del parque y una torre aguja blanca al norte. Los edificios del centro son altos y de ladrillo naranja.
- **Metro elevado:** un viaducto recorre el bulevar norte-sur sobre pilares en la mediana, con la estación Parque Berrío junto a la plaza. Dos trenes de tres vagones circulan, frenan y esperan en la estación.
- **Estación y escaleras:** el andén, su baranda de vidrio y sus columnas tienen colisión, y una baranda cierra el extremo norte. Cada andén tiene una escalera de 54 peldaños (17 cm × 30 cm) con descanso, zancas, pasamanos y columnas, que baja hacia el sur por la calzada del bulevar, con un tótem del metro al pie. Al construirlas, el juego comprueba cada caja contra las colisiones de la ciudad, así que no se meten en ninguna estructura. Los bots patrullan el bulevar por debajo del viaducto, sin cruzarse con ellas.
- **Trenes con pasajeros:** los vagones son huecos: paredes entre cuatro puertas por lado, ventanas, asientos, barras, luces y testeros. En la estación se abren las puertas del lado del andén (suena un aviso antes de cerrar) y sale un estribo que cubre el hueco hasta el andén. Dentro, las paredes y los testeros tienen colisión y el tren lleva al jugador. Con pasajeros, el tren va y viene entre la estación y el final de la ciudad.
- **Calles:** bordillos, sumideros, cebras con línea de detención, semáforos en los cruces con placas de los nombres de las calles, farolas de brazo curvo, papeleras e hidrantes, y paradas de bus con panel publicitario iluminado.
- **Alrededores:** un horizonte de torres y edificios fuera del mapa que sigue por el valle (más altos al norte y al sur) y sube por la falda de las montañas del valle de Aburrá, cubiertas de luces de los barrios.

La decoración nocturna usa su propio generador de azar, así que el trazado, las colisiones, las casas, las cajas de botín y los coches son los mismos que en la versión de día. Los árboles se colocan al final de la generación, cuando ya existen todas las colisiones: un árbol solo se planta si su tronco no toca ninguna caja y su copa no atraviesa fachadas, farolas altas ni el viaducto; si no cabe, se prueba a desplazarlo o hacerlo más pequeño, y si aun así no cabe, no se planta. Los modelos de Blender solo se dibujan: sus cajas de colisión están en el código con las mismas medidas, así que la partida es idéntica aunque un modelo tarde en cargar (si no carga, se dibuja un sustituto sencillo).

### Interiores, puertas y ascensores

Los genera `tools/interiores.py` dentro de la misma ciudad, con sus colisiones:

- **Iglesia:** fachada de 1,6 m con puerta de madera de dos hojas, luneto y rosetón; nave de tres calles con arcos de medio punto sobre columnas, bóveda de cañón con nervios dorados, suelo de mármol ajedrezado y alfombra roja, 28 bancas, coro con órgano, presbiterio con escalones, altar, retablo dorado, crucifijo, imágenes, velas, candelabros, lámpara del Santísimo, confesionario, pila bautismal, vía crucis y vitrales de colores que brillan por dentro y por fuera.
- **Torres y edificios altos (8: las cuatro torres de oficinas, la torre aguja y los tres bloques de apartamentos intactos de 7 o más pisos):** puerta de vidrio, vestíbulo (mármol, granito, parqué o ajedrezado según el edificio) con mostrador y letrero, sofás, alfombra, plantas, cuadros, columnas y lámparas colgantes; ascensor; y último piso acristalado de suelo a techo: sala de reuniones, apartamento o mirador (el de la torre aguja, a 66 m).
- **Ascensores:** botón de llamada e indicador de piso en cada parada, puertas de cabina y de piso animadas, cabina con espejo, pasamanos, botonera e indicador, sonidos de puertas, campanilla y motor. La cabina acelera y frena suavemente y lleva al jugador; tiene suelo, paredes y techo con colisión, y las puertas no se cierran sobre él.
- **Luz y sonido:** cada interior lleva la luz de sus lámparas y la oclusión ambiental precalculadas en Blender (rayos contra la geometría). Dentro solo se encienden las luces reales de ese interior, y cambia la acústica: reverberación larga y órgano en la iglesia, zumbido de climatización en los vestíbulos y viento en lo alto. La niebla se aclara al subir.
- **Rendimiento:** los interiores se cargan al acercarse y se dibujan completos solo de cerca; de lejos, cada uno es una sola malla con su luz ya horneada.

### Vehículos

Los hace `tools/vehiculos.py` por secciones: carrocería con esquinas redondeadas, caída lateral y pasos de rueda en arco; cabina en la que cada cara es vidrio o chapa según su sitio (parabrisas, ventanillas, pilares, techo); capó y maletero con sus juntas; puertas, manijas, espejos, parrilla, parachoques, placas, faros, pilotos e intermitentes; ruedas con neumático, llanta de radios y disco de freno; y el interior (asientos, tablero, volante). El juego los dibuja instanciados (una llamada por tipo y material), con pintura metalizada con barniz en colores distintos, vidrio reflectante, cromo, goma y sombra de contacto. Cerca usa el modelo completo y lejos uno de unos 2.000 triángulos. Los quemados llevan chapa calcinada y van sin vidrios ni neumáticos, y algunos coches abandonados tienen las luces de emergencia encendidas.

### Fusil

`tools/fusil.py` modela un fusil de combate moderno (6,8 mm), medido sobre el accesorio del modelo de Jorge para que las manos y la animación de apuntar encajen. Tiene receptor de aluminio con riel Picatinny y ventana de expulsión, guardamanos M-LOK, cañón libre, supresor, culata plegable con cantonera, empuñadura con estrías, cargador curvo de polímero y miras de respaldo plegadas. El polímero y el aluminio llevan desgaste. La mira holográfica es compacta y de perfil bajo, con capucha y dos ventanas de vidrio. Su retículo rojo (anillo, punto y marcas) se dibuja en la dirección del eje de la mira, así que, como en una real, se mantiene sobre el blanco aunque el ojo no esté centrado. Al apuntar, la cámara se acerca un poco, sin la lente de aumento de antes.

Las otras dos armas del menú son las anteriores: el fusil que trae el modelo de Jorge, con mira telescópica (al apuntar se ve por la lente, con más aumento), y el fusil clásico de madera hecho por código en el primer juego, con sus guantes y mangas de camuflaje.

Las casas transitables tienen paredes de 30 cm con cara exterior e interior, puertas y ventanas con marco, escalera de 15 peldaños, forjado con hueco y barandilla, tabique con puerta y balcón.

### Física y colisiones

- **Colisiones:** cajas alineadas con los ejes en una rejilla espacial de 8 m. El jugador es un cilindro que se separa de cada caja por el punto más cercano y sube escalones de hasta 45 cm.
- **Inercia según la carga:** la inercia crece de forma continua con el peso total, de 15 kg al máximo, y no solo a partir del sobrepeso. Con más carga se tarda más en arrancar, en frenar y en cambiar de sentido (A-D o adelante-atrás), y el sprint alcanza más tarde su velocidad. Al correr, el giro tiene un tope (unos 140°/s ligero y 120°/s cargado) y el movimiento de ratón que sobra se pierde. Asomarse también es más lento con peso. En el aire apenas se puede corregir la trayectoria y el aterrizaje frena. Con sobrepeso crítico no se puede correr y andar gasta resistencia. Medido a 60 fps:

  | | 20 kg | 42 kg (sobrepeso) | 62 kg (crítico) |
  | --- | --- | --- | --- |
  | Velocidad al andar / correr | 3,1 / 5,8 m/s | 2,6 / 4,3 m/s | 1,5 m/s (sin sprint) |
  | Arrancar (90 % al andar) | 0,43 s | 0,60 s | 0,57 s |
  | Frenar andando | 0,57 m | 0,68 m | 0,31 m |
  | Frenar desde el sprint | 2,3 m | 2,1 m | — |
  | Sprint hasta el 90 % | 0,80 s | 1,05 s | — |
  | Cambio A → D | 0,73 s | 1,08 s | 1,05 s |
  | Sprint hasta agotarse | 12 s | 8,5 s | — |
- **Movimiento por subpasos:** el desplazamiento se divide en pasos de 10 cm para no atravesar paredes delgadas aunque baje la tasa de fotogramas.
- **Disparos:** rayos contra las cajas de colisión y contra las zonas de impacto de cada personaje (cuerpo y cabeza). El daño depende de la zona y del blindaje.

### Personajes y animación

- El jugador elige su personaje: Jorge (`assets/jorge.glb`) o Parche (`assets/parche.glb`). Los enemigos alternan entre los dos, y cada jugador remoto aparece con el personaje y el arma que eligió. Las armas van en el hueso `Utileria` (el fusil clásico, escalado al largo de `fusil.glb`), y hay un `AnimationMixer` por personaje. El casco se ajusta a la cabeza de cada modelo. Si Parche no carga, esos enemigos usan a Jorge. Los clips se eligen y aceleran según la velocidad para que los pies no patinen:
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
- reverberación según el espacio (iglesia, vestíbulo, último piso o calle), puertas, ascensores y órgano
- muerte de cualquier personaje: un quejido (voz con formantes que cae de tono, más grave en Parche) y la caída del cuerpo y el equipo
- aviso de cierre de puertas del metro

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

o desde el MCP de Blender (`execute_code`), enviando `ciudad_gen.py` seguido de `blender_city.py` y definiendo antes `OUT_DIR` con la ruta de `assets`. `ciudad_gen.py` incluye `interiores.py` y exporta también `interiores.glb`. Los coches y el fusil se generan aparte:

```
blender --background --python tools/vehiculos.py
blender --background --python tools/fusil.py
```

Todo es geométrico o procedural: no se usan modelos ni texturas de terceros.

La geometría va a `city.glb` y todo lo que el juego necesita para jugar (colisiones, casas, cajas de botín, árboles ya comprobados, cráteres, cables, fuegos) a `city.js` (con las puertas, ascensores, interiores y coches), generados juntos, así que nunca se desfasan. El trazado de calles (`SX`, `SZ`, `BLV`) y las medidas del metro están repetidos en `ciudad_gen.py` y en `index.html` porque los bots patrullan por los cruces: si cambias uno, cambia el otro.

Para probar en local hace falta un servidor (los `.glb` no se cargan desde `file://`), por ejemplo `python -m http.server`.
