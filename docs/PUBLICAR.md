# Publicar una versión y volver atrás (etapa 53)

## Publicar: `./publicar.sh`
Antes de publicar, el trabajo ya debe estar **guardado** (`git commit`), con su **etiqueta** y **subido a GitHub** (`git push origin main --tags`). `publicar.sh` no hace nada de eso: solo comprueba que esté hecho y lo lleva al servidor.

```
./publicar.sh <servidor> <dominio> [referencia] [sitio]
./publicar.sh servidor-casa lms.yase.my                # publica main (el sitio se llama cursosia)
./publicar.sh servidor-casa lms.yase.my video-51       # publica una etiqueta
```
Con el entorno activo (`source .venv/bin/activate`) y la base local encendida (la verificación la usa). Hace cinco pasos **y se detiene en el primero que falle**:

| Paso | Qué comprueba o hace | Si falla |
|---|---|---|
| 1 | El árbol de trabajo está limpio (nada sin guardar, ni archivos nuevos) | Muestra qué falta guardar. No toca nada |
| 2 | La referencia está en GitHub y es lo que vas a publicar: la rama igual a `origin` y la que tienes puesta; la etiqueta subida, igual allá y acá, y estás parado en ella | Dice qué subir o a qué rama cambiarte. No toca nada |
| 3 | `./verificar.sh` termina bien (revisión de Django, migraciones, secretos y pruebas) | No se toca el servidor |
| 4 | En el servidor: `sudo -n sitio actualizar <sitio> <referencia>` (copia de seguridad, código, migraciones, reinicio) | Dice cómo volver |
| 5 | El recorrido de ensayo `comprobar_sitio.py` contra el servidor, por un túnel de ssh que se cierra solo | **Sale con error** y dice cómo volver |

Variables para casos raros: `PUBLICAR_SSH_OPCIONES` (opciones extra de ssh, por ejemplo `-p 2222 -i llave`), `PUBLICAR_VERIFICAR` y `PUBLICAR_ENSAYO` (reemplazan la verificación y el ensayo; sirven para las pruebas).

**Ojo con el `sudo`:** el paso 4 usa `sudo -n` (sin pedir contraseña). Si tu servidor solo permite sin contraseña `sitio actualizar cursosia main`, publicar **otra referencia** (una etiqueta) pedirá contraseña y fallará con «a password is required». No lo comprobé en tu servidor (no puedo leer su `sudoers`): si pasa, hay que ampliar ese permiso a `sitio actualizar cursosia *` (decisión tuya).

## Volver atrás: `sudo sitio volver <sitio> [--con-base]`
Cada `sitio actualizar` que **cambia el código** guarda en la configuración del sitio la **versión anterior** (su commit) y **la copia de seguridad que se hizo justo antes**. Con eso se vuelve:

```
ssh -t servidor-casa 'sudo sitio volver cursosia'                           # el código anterior; la base se queda
echo cursosia | ssh servidor-casa 'sudo sitio volver cursosia --con-base'   # además, la base de ANTES de actualizar
```
### Sin `--con-base` (lo normal)
1. Hace una **copia de seguridad nueva** (por si te arrepientes).
2. **Deshace las migraciones** que el código anterior no conoce, usando el código **nuevo** (que es el que sabe deshacerlas): `Undo Create model Intento`… **Se pierden los datos de lo que esas migraciones crearon** (por ejemplo, las filas de intentos de la etapa 50), **no los demás** (usuarios, cursos, pedidos).
3. Pone el código anterior, reinstala dependencias, recoge los estáticos, reinicia y comprueba que el sitio responde.
4. **Fija** el sitio en esa versión: un `sitio actualizar cursosia` sin etiqueta **no** lo mueve por sorpresa. Para ir a otra versión: `sudo sitio actualizar cursosia <etiqueta|main>`.

Si una migración **no se puede deshacer** (por ejemplo, una operación `RunPython` sin vuelta), el comando **se detiene con un error, deja el sitio como estaba (con el código nuevo)** y dice que uses `--con-base`.

### Con `--con-base` (cuando una migración es irreversible o la base quedó mal)
Restaura **la base de datos tal como estaba antes de actualizar**. **Se pierde todo lo que entró después de esa copia** (cuentas, pedidos, avance, mensajes): por eso pide **escribir el nombre del sitio** para confirmar (con `echo cursosia | …` se confirma desde un guion). Antes hace otra copia, y los archivos subidos (`media/`) **no se tocan**.

### Dos veces seguidas
`volver` **intercambia**: después de volver, la «versión anterior» pasa a ser la que se dejó, así que un segundo `volver` **avanza** otra vez (y aplica las migraciones que faltan).

## Qué se probó (30-dic-2026, máquina virtual Debian 13 limpia, nginx y gunicorn reales)
**Con el LMS real, de la etapa 48 a la 50 y de vuelta** (la migración `cuentas.0003` crea la tabla de intentos):
- `actualizar` guardó `REF_ANTERIOR` (el commit de la 48) y la copia previa.
- `volver`: deshizo `cuentas.0003` (la tabla desapareció), el código quedó en la 48, el sitio respondió 200, y **los usuarios y cursos siguieron ahí**.
- Un segundo `volver` fue hacia adelante: código de la 50 y la migración **volvió a aplicarse**.

**Con una migración irreversible de prueba** (un repositorio local con una migración `RunPython` sin vuelta; un usuario creado antes y otro después de actualizar):
1. `volver` **falló** con `IrreversibleError` y un mensaje con la opción `--con-base`; **el código, los 2 usuarios, la migración y la web quedaron igual**.
2. `volver --con-base` con una confirmación equivocada: «no se confirmó: no se cambió nada».
3. `volver --con-base` confirmando el nombre: código anterior, **1 usuario** (el de después se perdió, como avisa), **migración sin aplicar**, web 200.

Los mensajes de error se comprobaron: sitio que no existe, opción desconocida, sin versión anterior guardada, ya estás en la anterior, la versión ya no está en el repositorio del servidor, y la copia que no existe.

**`publicar.sh` de punta a punta** contra esa máquina (ssh y túnel reales, publicando `video-50`): los cinco pasos, **49 bien, 0 avisos, 0 fallas** y «PUBLICADO»; el túnel quedó cerrado. Sus pruebas automáticas (`tests/test_publicar.py`, 40) usan un `ssh` falso y un «origin» temporal, y **28 mutaciones del guion se detectaron todas** tras reforzar 3 pruebas.

### Defecto que apareció al probar
Las copias se nombraban con el minuto, así que **la copia de antes de actualizar se pisaba con la de `volver`** si todo pasaba en el mismo minuto, y `--con-base` «restauraba» el estado actual. Ahora los nombres llevan segundos y **no se pisa nunca una copia** (`docs/SERVIDOR.md`).

## Límites
- `volver` solo existe para sitios **Django**.
- **`sitio actualizar <etiqueta-vieja>` no deshace migraciones**: baja el código viejo y migra hacia adelante. Para volver, usa `volver`.
- La copia de antes de actualizar **se borra a los 14 días**: pasado ese tiempo, `--con-base` ya no puede (lo dice).
- **No hay publicación sin corte:** al reiniciar el servicio puede haber unos segundos sin respuesta. No lo medí.
- Un cambio de código que **no** toca la base (solo plantillas, por ejemplo) no necesita `--con-base`: basta `volver`.
