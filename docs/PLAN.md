# Cursosia: requisitos y plan por etapas

Documento del video 17. Los requisitos responden las seis preguntas de un buen plan (por qué, quién, qué, cuándo, dónde, cómo). El plan por etapas salió de pedirle a Claude, en plan mode, que leyera `CLAUDE.md` y `README.md`; después se revisó a mano. Cada etapa termina con las pruebas en verde, un commit y la etiqueta `video-NN`.

## Requisitos

**Por qué.** Tener una plataforma de cursos propia, con cursos gratis y de pago, que el dueño administre solo, sin tocar código.

**Quién.** Visitantes (ven el catálogo), alumnos (se inscriben y siguen su progreso), instructores (crean y ordenan cursos) y el dueño (administra todo).

**Qué.**
- Catálogo público de cursos; cursos gratis y de pago.
- Cada lección con su video, su texto y guías descargables en PDF y EPUB.
- Cuentas, inscripción y progreso del alumno.
- Pago manual por QR o transferencia, con comprobante que el dueño aprueba.
- Panel del dueño que edita todo: cursos, usuarios y roles, pedidos y pagos, y el contenido de la web (inicio, páginas, menús, apariencia, preguntas frecuentes, testimonios, textos legales).
- Textos para el público en español de Latinoamérica.

**Cuándo.** Por etapas pequeñas, una por video. Primero todo en la computadora del dueño; la publicación en línea va al final.

**Dónde.** Local en `cursosia.test`. Después, un servidor propio con Debian (el proveedor se confirma antes de contratar).

**Cómo.** Python 3.12 o más, Django 6.0, PostgreSQL, plantillas de Django, pruebas con pytest, secretos solo en `.env`, un commit y una etiqueta por video.

## Antes de la etapa 18

El usuario de la base, `cursosia`, **no puede crear bases de datos** (comprobado el 26-dic-2026), y pytest necesita crear una base de prueba. Hay que darle el permiso, con la clave de `sudo` del dueño:

```
sudo -u postgres psql -c "ALTER ROLE cursosia CREATEDB;"
```

## Plan por etapas

**Base**

| Etapa | Qué se hace | Cómo se prueba |
|---|---|---|
| 17 | Guardar este plan en `docs/PLAN.md` | Leerlo |
| 18 | Crear el proyecto: ajustes desde `.env`, usuario propio, primera migración, pytest | `runserver` abre y `pytest` pasa |
| 19–20 | Página de inicio, plantilla base y archivos estáticos | Dos páginas con el mismo diseño |
| 21 | Rutina de verificación | Aplicarla a lo hecho |
| 22–23 | Ajustes del sitio y su registro en el panel | Cambiar un texto y verlo en el inicio |
| 24–25 | Deshacer con Git; formulario de contacto | Recuperar un error; envío válido e inválido |
| 26 | Registro e inicio de sesión | Crear una cuenta |
| 27–29 | Cursos, módulos y lecciones; más pruebas | Cargar un curso de prueba |

**Plataforma**

| Etapa | Qué se hace | Cómo se prueba |
|---|---|---|
| 30–31 | Catálogo y página de lección | Los borradores no se ven |
| 32–34 | PDF y EPUB privados con descarga protegida | Un anónimo no puede descargar |
| 35–36 | Instructor y panel del dueño con roles | Nadie edita cursos ajenos |
| 37–38 | Contenido y apariencia de la web desde el panel | Cambiar menú, logo y color |
| 39–40 | Inscripción, progreso, gratis y de pago | El curso de pago queda bloqueado |
| 41–43 | Diseño, SEO y velocidad, importar videos | Revisión en móvil; importar sin duplicar |
| 44 | Ensayo general con gunicorn y nginx | Funciona con `DEBUG=False` |

**Cobro y publicación**

| Etapa | Qué se hace | Cómo se prueba |
|---|---|---|
| 45–46 | QR o transferencia, comprobante y aprobación | Aprobar dos veces no duplica la inscripción |
| 47–48 | Correos y textos legales | Correos en la consola |
| 49–50 | Secretos y seguridad | `check --deploy` revisado |
| 51–53 | Servidor, instalador, publicar y volver atrás | Instalar en un servidor limpio |
| 54 | Copias de la base y de los archivos subidos | Restaurar de verdad |
| 55–58 | Publicación automática, monitoreo, costos y lanzamiento | Recorrido en el dominio real |

## Decisiones tomadas al revisar el plan
- **Usuario propio desde el principio** (etapa 18): se crea antes de la primera migración, porque cambiarlo después cuesta mucho.
- **Pruebas desde la etapa 18**, no desde la 28: `CLAUDE.md` pide probar antes de dar algo por terminado. La etapa 28 las amplía.
- **Videos de pago:** un video de YouTube no listado lo puede ver cualquiera que tenga el enlace. La plataforma protege la página, el PDF y el EPUB, pero no ese enlace.

## Supuestos (se pueden cambiar)
- Los cursos gratis también piden cuenta e inscripción para guardar el progreso; el catálogo es público.
- El dueño sube el PDF y el EPUB ya hechos; la plataforma no los genera.
- Además del dueño, existe el rol de instructor.

## Pendiente de decidir
Nombre comercial, moneda de cobro y proveedor del servidor (confirmar que sea un VPS con Debian y acceso root).
