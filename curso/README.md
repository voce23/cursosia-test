# El curso, video por video

Este repositorio es el proyecto del curso **«Proyectos con Claude Code»** (Parte 2: *Creando una plataforma de cursos online con Django 6*). El código de la plataforma está en la raíz del repositorio; esta carpeta, `curso/`, reúne **el material de cada video desde el video 1**, para que puedas seguir el curso completo desde aquí.

## Cómo está organizado
- **`guias/`:** la guía de cada video, escrita como tutorial para principiantes absolutos (qué es cada cosa, paso a paso, errores y práctica).
- **`comandos/`:** los comandos y archivos de cada video, en texto simple, para copiar y pegar.
- **`practicas/`:** los archivos de las prácticas de los videos 10, 11, 15, 16 y 17 (los demás videos no crean archivos de práctica).
- **El código de la plataforma:** empieza en el **video 12** (entorno virtual y dependencias). Cada video de código deja una **etiqueta de Git** `video-NN` para abrir el proyecto tal como quedó en esa clase (por ejemplo, `git checkout video-19`).

Los videos 1 a 11 son de preparación y conceptos (qué es Claude Code, instalación, VS Code, seguridad, Git, cómo funciona la web, HTML, Python): no cambian el código del proyecto. El video 14 (sesiones, `/clear` y `/compact`) tampoco.

## Índice
| Video | Tema | Guía | Comandos | Práctica | Código del proyecto |
|---|---|---|---|---|---|
| 1 | Qué es Claude Code (y qué no es) | [guía](guias/01.md) | [comandos](comandos/01.txt) | — | sin código del proyecto |
| 2 | Planes, costos y límites (sin cosas ocultas) | [guía](guias/02.md) | [comandos](comandos/02.txt) | — | sin código del proyecto |
| 3 | Instalar Claude Code en Debian desde cero | [guía](guias/03.md) | [comandos](comandos/03.txt) | — | sin código del proyecto |
| 4 | VS Code y la terminal a fondo | [guía](guias/04.md) | [comandos](comandos/04.txt) | — | sin código del proyecto |
| 5 | Tu primera sesión con Claude Code | [guía](guias/05.md) | [comandos](comandos/05.txt) | — | sin código del proyecto |
| 6 | Claude Code dentro de VS Code | [guía](guias/06.md) | [comandos](comandos/06.txt) | — | sin código del proyecto |
| 7 | Seguridad desde el día uno | [guía](guias/07.md) | [comandos](comandos/07.txt) | — | sin código del proyecto |
| 8 | Guardar tu trabajo en GitHub (tu copia de seguridad) | [guía](guias/08.md) | [comandos](comandos/08.txt) | — | sin código del proyecto |
| 9 | Cómo funciona una página web (navegador, servidor y base de datos) | [guía](guias/09.md) | [comandos](comandos/09.txt) | — | sin código del proyecto |
| 10 | HTML y CSS leídos con Claude (cambia tu primera página) | [guía](guias/10.md) | [comandos](comandos/10.txt) | [10-mi-pagina](practicas/10-mi-pagina/) | sin código del proyecto |
| 11 | Python sin miedo (variables, funciones y archivos) | [guía](guias/11.md) | [comandos](comandos/11.txt) | [11-mi-python](practicas/11-mi-python/) | sin código del proyecto |
| 12 | Preparar tu computadora (Python, entornos virtuales y pip) | [guía](guias/12.md) | [comandos](comandos/12.txt) | — | `video-12` |
| 13 | PostgreSQL en tu computadora (instalarlo, activarlo y crear tu primera base de datos) | [guía](guias/13.md) | [comandos](comandos/13.txt) | — | `video-13` |
| 14 | Cómo funciona una sesión (contexto, `/clear` y `/compact`) | [guía](guias/14.md) | [comandos](comandos/14.txt) | — | sin cambios de código |
| 15 | `CLAUDE.md`, la memoria del proyecto | [guía](guias/15.md) | [comandos](comandos/15.txt) | [15-mi-proyecto](practicas/15-mi-proyecto/) | `video-15` |
| 16 | Plan mode, primero pensar y después tocar | [guía](guias/16.md) | [comandos](comandos/16.txt) | [16-calculadora](practicas/16-calculadora/) | `video-16` |
| 17 | El proyecto, una plataforma de cursos (requisitos y plan) | [guía](guias/17.md) | [comandos](comandos/17.txt) | [17-mi-plataforma](practicas/17-mi-plataforma/) | `video-17` |
| 18 | Crear el proyecto con Django 6 | [guía](guias/18.md) | [comandos](comandos/18.txt) | — | `video-18` |
| 19 | Tu primera página (URLs, vistas y plantillas) | [guía](guias/19.md) | [comandos](comandos/19.txt) | — | `video-19` |
| 20 | Archivos estáticos y plantilla base (todas las páginas con el mismo diseño) | [guía](guias/20.md) | [comandos](comandos/20.txt) | — | `video-20` |
| 21 | Verificar siempre (correr, probar y revisar lo que hizo Claude) | [guía](guias/21.md) | [comandos](comandos/21.txt) | — | `video-21` |
| 22 | Modelos y migraciones (la base de datos con PostgreSQL: tu primera tabla) | [guía](guias/22.md) | [comandos](comandos/22.txt) | — | `video-22` |
| 23 | El panel de administración de Django (ya viene hecho) | [guía](guias/23.md) | [comandos](comandos/23.txt) | — | `video-23` |
| 24 | Deshacer: Git como red de seguridad (equivocarte a propósito y volver atrás) | [guía](guias/24.md) | [comandos](comandos/24.txt) | — | `video-24` |
| 25 | Formularios y validación (recibir datos con seguridad) | [guía](guias/25.md) | [comandos](comandos/25.txt) | — | `video-25` |
| 26 | Cuentas (registro, inicio de sesión y salida, con seguridad) | [guía](guias/26.md) | [comandos](comandos/26.txt) | — | `video-26` |
| 27 | Cursos, módulos y lecciones (el modelo de datos) | [guía](guias/27.md) | [comandos](comandos/27.txt) | — | `video-27` |
| 28 | Pruebas con pytest, a fondo | [guía](guias/28.md) | [comandos](comandos/28.txt) | — | `video-28` |
| 29 | Cuando Claude se equivoca (pedir de nuevo, rebobinar y empezar limpio) | [guía](guias/29.md) | [comandos](comandos/29.txt) | — | `video-29` |
| 30 | El catálogo de cursos | [guía](guias/30.md) | [comandos](comandos/30.txt) | — | `video-30` |
| 31 | La página de una lección (video y contenido escrito) | [guía](guias/31.md) | [comandos](comandos/31.txt) | — | `video-31` |
| 32 | Dónde guardar los videos (YouTube, tu servidor o un servicio de video) | [guía](guias/32.md) | [comandos](comandos/32.txt) | — | `video-32` |
| 33 | Guardar archivos (la guía en PDF y EPUB, subida desde el panel) | [guía](guias/33.md) | [comandos](comandos/33.txt) | — | `video-33` |

## Cómo seguirlo
1. Mira el video, y abre su guía y su archivo de comandos.
2. Copia los comandos de uno en uno (`Ctrl + Shift + V` pega en la terminal).
3. Para ver el código del proyecto en cualquier momento de la historia: `git tag` lista las etiquetas y `git checkout video-NN` abre una (`git checkout main` vuelve al final).
4. Cómo preparar y ejecutar el proyecto: mira el `README.md` de la raíz.

*Es un material independiente, no oficial de Anthropic.*
