"""Comprueba que Python puede hablar con PostgreSQL (video 13).

Lee los datos de conexión del archivo .env (que no se sube a Git) y muestra
quién eres, en qué base estás y la versión de PostgreSQL.
"""
from pathlib import Path

import psycopg


def leer_env(ruta=".env"):
    datos = {}
    for linea in Path(ruta).read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if linea and not linea.startswith("#") and "=" in linea:
            nombre, valor = linea.split("=", 1)
            datos[nombre.strip()] = valor.strip()
    return datos


env = leer_env()
with psycopg.connect(
    dbname=env["DB_NAME"],
    user=env["DB_USER"],
    password=env["DB_PASSWORD"],
    host=env["DB_HOST"],
    port=env["DB_PORT"],
) as conexion:
    fila = conexion.execute("select current_user, current_database(), version()").fetchone()
    print("Usuario:", fila[0])
    print("Base de datos:", fila[1])
    print("Versión:", fila[2].split(",")[0])
