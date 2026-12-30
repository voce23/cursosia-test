"""Los textos legales de PARTIDA (docs/LEGAL.md): cinco páginas borrador que la migración `0011` crea sin publicar.

NO son consejo legal ni están revisadas por un abogado. Cada hueco que solo el dueño puede llenar dice «[COMPLETAR: …]»: el panel no deja
publicar una página que todavía tenga uno. Lo que SÍ dicen del sitio (qué datos guarda, qué cookies pone, cómo se paga) se comprobó contra el
código y el navegador el 29-dic-2026; si el sitio cambia, hay que actualizar el texto.
"""
import re

MARCA = re.compile(r"\[\s*COMPLETAR\b", re.IGNORECASE)

AVISO = "[COMPLETAR: este texto es un borrador de partida. Hazlo revisar por un abogado de tu país, ajústalo a tu caso y borra esta línea antes de publicar.]"


def por_completar(texto):
    """Cuántas partes de este texto siguen sin llenar."""
    return len(MARCA.findall(texto or ""))


TERMINOS = f"""{AVISO}

Estos términos explican cómo se usa este sitio de cursos en línea. Al crear una cuenta aceptas lo que sigue.

1. Quiénes somos
El sitio lo administra [COMPLETAR: nombre o razón social del titular] (NIT: [COMPLETAR: número, si corresponde]), con dirección en [COMPLETAR: dirección]. Para cualquier consulta escribe a [COMPLETAR: correo de contacto].

2. Qué ofrecemos
Cursos en línea con lecciones en video, texto y guías para descargar (en PDF y EPUB). Algunos cursos son gratis y otros son de pago.

3. Tu cuenta
Para ver las lecciones y descargar las guías necesitas una cuenta y estar inscrito en el curso. Los datos que nos des deben ser verdaderos. La cuenta es personal: no la compartas ni la vendas. Cuida tu contraseña. Podemos suspender una cuenta que incumpla estos términos.

4. Cursos de pago y cómo se paga
El precio de cada curso se muestra en su página. Se paga por fuera del sitio, con el código QR o por transferencia, y después subes la foto o el PDF de tu comprobante. Una persona del equipo lo revisa. El acceso al curso se activa cuando aprobamos el pago; hasta entonces no tienes acceso. El monto es el que se te mostró cuando hiciste el pedido. Si no podemos aprobar un comprobante, te decimos el motivo y puedes subir otro.

5. Reembolsos
Las devoluciones se explican en la política de reembolsos.

6. Contenido y propiedad intelectual
Las lecciones, los textos, las guías y los demás materiales son de [COMPLETAR: nombre del titular o de los autores] o se usan con permiso. Tu acceso es personal y es para que aprendas: no puedes copiar, repartir, publicar ni revender las lecciones ni las guías.

7. Uso correcto del sitio
No intentes entrar a cuentas ajenas, saltarte la seguridad del sitio ni usarlo para dañar a otras personas o al servicio.

8. Lo que no prometemos
Los cursos son educativos: no garantizamos un resultado específico (un empleo, unos ingresos, una nota). El sitio puede tener interrupciones o mantenimiento. [COMPLETAR: un abogado debe revisar hasta dónde puedes limitar tu responsabilidad según la ley que se aplique.]

9. Cambios
Podemos cambiar estos términos. Si el cambio es importante, lo avisaremos en el sitio o por correo. Seguir usando el sitio después del aviso significa que lo aceptas.

10. Ley aplicable
Estos términos se rigen por las leyes de [COMPLETAR: país] y los conflictos se resuelven ante los tribunales de [COMPLETAR: ciudad y país]. Esto no quita los derechos que la ley te da como consumidor.
"""

PRIVACIDAD = f"""{AVISO}

Esta política explica qué datos tuyos guarda este sitio, para qué y qué puedes hacer con ellos. Quien los administra es [COMPLETAR: nombre o razón social del titular]; escribe a [COMPLETAR: correo de contacto] para cualquier consulta.

1. Qué datos guardamos
- Tu cuenta: nombre de usuario, correo y tu contraseña (la guardamos cifrada: nadie puede leerla), y la fecha en que aceptaste los términos.
- Tu avance: en qué cursos estás inscrito y qué lecciones marcaste como completadas.
- Tus pagos: los pedidos que haces (curso, monto, estado y fechas) y el comprobante que subes (una foto o un PDF), que puede mostrar datos de tu cuenta bancaria.
- Los mensajes que nos escribes desde la página de contacto (tu nombre, tu correo y el mensaje).
- Los correos que te enviamos desde el sitio (avisos de tus pagos): guardamos el destinatario, el asunto y el texto. El correo para cambiar tu contraseña no se guarda.
- Datos técnicos del servidor: como en cualquier sitio web, el servidor registra la dirección IP, la fecha y la dirección que se pidió, y los errores que ocurren.
- Intentos para frenar abusos: cada contraseña equivocada al entrar, cada pedido de recuperar la contraseña, cada cuenta que se crea y cada mensaje de contacto se anotan con qué se intentó, la dirección IP y la hora, y con una huella que no se puede leer (no el texto) del usuario o del correo escrito. Se borran solos a las 24 horas y sirven para frenar a quien prueba contraseñas a la fuerza o manda correo basura.

2. Para qué los usamos
Para darte acceso a tus cursos, guardar tu avance, revisar y aprobar tus pagos, responderte, avisarte de lo que pasa con tus pedidos y mantener el sitio seguro. No los usamos para publicidad ni los vendemos.

3. Quién los ve
Los ve el equipo que administra el sitio. Los comprobantes de pago solo los ven quien los subió y el dueño del sitio. Los instructores no ven los pagos ni los comprobantes de sus alumnos.

4. Con quién los compartimos
Solo con los servicios que hacen falta para que el sitio funcione: [COMPLETAR: el proveedor de correo que uses (Gmail, SendGrid, Amazon SES…) y el servicio de alojamiento o de protección del sitio, por ejemplo Cloudflare]. Los videos de las lecciones se muestran con YouTube (en modo de privacidad mejorada), que tiene su propia política.

5. Cuánto tiempo los guardamos
Guardamos tus datos mientras tengas tu cuenta. Los registros de pagos pueden tener que conservarse más tiempo por obligaciones contables o tributarias: [COMPLETAR: el plazo que te corresponda].

6. Tus derechos
Puedes pedirnos que te digamos qué datos tuyos guardamos, que los corrijamos o que los eliminemos. Escribe a [COMPLETAR: correo de contacto]. Si tienes pedidos de pago, esos registros pueden quedar guardados aunque se borre tu cuenta, por lo que se explicó antes.

7. Cómo los protegemos
Tu contraseña se guarda cifrada, el sitio usa una conexión segura (HTTPS), los archivos que subes no se pueden abrir desde una dirección pública y el panel de administración está restringido al equipo. Ningún sitio es invulnerable: si hubiera un problema que te afecte, te avisaremos.

8. Menores de edad
[COMPLETAR: la edad mínima para tener una cuenta y qué pasa con los menores, según tu país.]

9. Cambios
Si cambiamos esta política, publicaremos la nueva versión aquí y, si el cambio es importante, te lo avisaremos.
"""

COOKIES = f"""{AVISO}

Una cookie es un archivo pequeño que el sitio guarda en tu navegador. Este sitio usa solo las que necesita para funcionar:

1. Cookie de sesión (sessionid)
Sirve para que el sitio sepa que ya iniciaste sesión mientras navegas. Se borra al salir de tu cuenta y vence sola a las 2 semanas.

2. Cookie de seguridad de los formularios (csrftoken)
Protege los formularios (entrar, pagar, contactar) contra envíos falsos hechos desde otros sitios. Dura hasta 52 semanas.

Las dos son necesarias para que el sitio funcione y no sirven para seguirte ni para publicidad. No usamos cookies de publicidad ni de análisis de visitas.

3. Videos de YouTube
Los videos de las lecciones se muestran con YouTube en modo de privacidad mejorada (youtube-nocookie.com). YouTube puede guardar sus propios datos cuando reproduces un video; mira su política. [COMPLETAR: comprueba en tu navegador qué guarda YouTube al reproducir un video de tu curso y ajusta este párrafo.]

Puedes borrar o bloquear las cookies desde tu navegador, pero entonces no podrás iniciar sesión.
"""

REEMBOLSOS = f"""{AVISO}

Esta política explica cuándo y cómo puedes pedir que te devolvamos lo que pagaste por un curso.

1. Cuándo puedes pedirlo
[COMPLETAR: en qué casos devuelves el dinero y en qué plazo, por ejemplo «dentro de [COMPLETAR: plazo en días] días de aprobado el pago, si todavía no viste más de [COMPLETAR: porcentaje o número] lecciones». Decide qué ofreces y revísalo con un abogado: la ley de consumidores de tu país puede darte obligaciones mínimas.]

2. Cómo pedirlo
Escribe a [COMPLETAR: correo de contacto] desde el correo de tu cuenta, con el código de tu pedido (por ejemplo PED-000123) y el motivo.

3. Cómo te devolvemos el dinero
[COMPLETAR: por qué medio devuelves el dinero (la misma cuenta desde donde pagaste, por ejemplo) y en cuántos días hábiles.]

4. Qué pasa con tu acceso
Cuando aprobamos una devolución, quitamos tu inscripción en el curso y ya no podrás ver sus lecciones ni descargar sus guías. [COMPLETAR: qué pasa con las guías que ya descargaste.]

5. Si no te dimos acceso
Si pagaste y no pudimos darte acceso al curso por un problema nuestro, te devolvemos el monto completo.
"""

AVISO_LEGAL = f"""{AVISO}

Este sitio pertenece a [COMPLETAR: nombre o razón social del titular].

Número de identificación tributaria (NIT): [COMPLETAR: número, si corresponde].
Dirección: [COMPLETAR: dirección].
Correo de contacto: [COMPLETAR: correo].
Teléfono o WhatsApp: [COMPLETAR: número, si lo quieres publicar].

Quien tenga una duda sobre el sitio, sus cursos o el uso de sus datos puede escribir a ese correo. En las páginas de términos y condiciones, política de privacidad, política de cookies y política de reembolsos están las reglas del sitio.
"""

# (dirección corta, título, texto). El orden es el del pie de página (que ordena por título).
PAGINAS = [
    ("terminos", "Términos y condiciones", TERMINOS),
    ("privacidad", "Política de privacidad", PRIVACIDAD),
    ("cookies", "Política de cookies", COOKIES),
    ("reembolsos", "Política de reembolsos", REEMBOLSOS),
    ("aviso-legal", "Aviso legal", AVISO_LEGAL),
]
