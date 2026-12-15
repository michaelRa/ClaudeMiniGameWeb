# Ruinas: Distrito 7

Shooter táctico de extracción en primera persona que corre en el navegador (Three.js r128). Multijugador sin cuentas para hasta 5 jugadores, con bots compartidos (PvP + PvE), mediante conexiones directas entre navegadores con PeerJS (WebRTC).

## Archivos

| Archivo | Qué es |
| --- | --- |
| `index.html` | El juego completo (HTML, CSS y JavaScript). |
| `jorge.json` | Modelo de los personajes en glTF con los datos incluidos (esqueleto y animaciones). |
| `.nojekyll` | Evita que GitHub Pages procese el sitio con Jekyll. |

Three.js, GLTFLoader, SkeletonUtils, PeerJS y las fuentes se cargan desde CDN, así que no hace falta instalar nada.

## Publicar en GitHub Pages

1. Sube estos archivos a la rama `main`, en la raíz del repositorio.
2. En GitHub, abre **Settings → Pages**.
3. En **Build and deployment**, elige **Source: Deploy from a branch**, rama `main`, carpeta `/ (root)`, y guarda.
4. Tras uno o dos minutos el juego estará en `https://michaelra.github.io/AstraMiniGameWeb/`.

Para probarlo en tu equipo, sirve la carpeta por HTTP (por ejemplo `python3 -m http.server`) y abre `http://localhost:8000`. Abriendo `index.html` con doble clic el modelo no carga.

## Jugar online

1. Uno de los jugadores escribe su nombre y pulsa **Crear partida online**. Aparece un código de 5 letras y el botón **Copiar enlace**.
2. Los demás abren el enlace (`…/AstraMiniGameWeb/?sala=CÓDIGO`) o escriben el código y pulsan **Unirse**.
3. Cada uno pulsa **Desplegar**. Caben hasta 5 jugadores. Cada uno aparece en una esquina distinta.

Quien crea la sala es el anfitrión: reenvía el estado de cada jugador a los demás y mueve los 11 bots. Si el anfitrión cierra el juego, la partida termina y los demás siguen solos contra los bots.

### Limitaciones

- **Conexión:** PeerJS usa su servidor público gratuito para que los navegadores se encuentren. En redes muy restrictivas (algunas móviles o de empresa) la conexión directa puede fallar.
- **Ancho de banda:** el anfitrión envía unas 15 actualizaciones por segundo a cada jugador. Con 5 jugadores, conviene que sea quien tenga mejor conexión.
- **Trampas:** cada jugador decide si acertó sus propios disparos. Es adecuado para jugar entre amigos, no para partidas públicas.
- **Botín y pausa:** el botín de cajas y cuerpos no se sincroniza. Si el anfitrión pausa el juego, los bots se congelan para todos.

## Controles

WASD moverse · Shift correr · Rueda velocidad de paso · C agacharse · Espacio saltar · Q/E asomarse · Clic derecho apuntar · Clic izquierdo disparar · R recargar · T revisar cargador · B modo de fuego · F registrar/abrir · H botiquín · Tab o I inventario · M mapa · O ver extracción · G soltar lo más pesado · Esc pausa
