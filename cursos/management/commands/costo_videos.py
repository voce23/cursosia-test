from django.core.management.base import BaseCommand

from cursos import costos_video as c


class Command(BaseCommand):
    help = "Calcula cuánto costaría alojar los videos de un curso en cada opción."

    def add_arguments(self, parser):
        parser.add_argument("--minutos", type=float, required=True, help="minutos de video del curso (los que guardas)")
        parser.add_argument("--alumnos", type=int, required=True, help="alumnos que ven el curso en el mes")
        parser.add_argument("--minutos-por-alumno", type=float, required=True, help="minutos que ve cada alumno en el mes")
        parser.add_argument("--mbps", type=float, required=True, help="megabits por segundo de tu video (míralo con ffprobe)")
        parser.add_argument("--region", default="sudamerica", choices=sorted(c.BUNNY_ENTREGAR_POR_GB), help="dónde viven tus alumnos (para Bunny)")
        parser.add_argument("--copias", type=int, default=1, help="veces que se guarda cada video en Bunny (una por calidad)")
        parser.add_argument("--simultaneos", type=int, default=1, help="alumnos viendo a la vez (para el servidor propio)")

    def handle(self, *args, **o):
        vistos = c.minutos_vistos(o["alumnos"], o["minutos_por_alumno"])
        cf = c.costo_cloudflare(o["minutos"], vistos)
        bn = c.costo_bunny(o["minutos"], vistos, o["mbps"], o["region"], o["copias"])
        subida = c.subida_necesaria(o["simultaneos"], o["mbps"])
        w = self.stdout.write
        w(f"Precios publicados, consultados el {c.CONSULTADO} (compruébalos antes de decidir).")
        w(f"Minutos guardados: {o['minutos']:g}. Minutos vistos en el mes: {vistos:g}.")
        w(f"YouTube: sin costo en las páginas leídas, pero NO para cobrar el acceso: solo cursos gratis.")
        w(f"Cloudflare Stream: guardar ${cf.guardar:.2f} + entregar ${cf.entregar:.2f} = ${cf.total:.2f} al mes.")
        w(f"Bunny Stream ({o['region']}): guardar ${bn.guardar:.2f} + entregar ${bn.entregar:.2f} = ${bn.total:.2f} al mes (mínimo ${c.BUNNY_MINIMO_MENSUAL:.2f}).")
        w(f"Servidor propio: tu internet debe subir {subida:g} Mbps con {o['simultaneos']} alumno(s) viendo a la vez.")
