#!/usr/bin/env bash
# Arranca Cursosia en tu computador para probarlo en el navegador (lo usa el icono del escritorio).
# Uso: ./arrancar.sh      Para detenerlo: Ctrl+C o cierra la ventana.

cd "$(dirname "$(readlink -f "$0")")" || exit 1
PUERTO=8000
DIRECCION="http://127.0.0.1:$PUERTO"

parar() { printf '\n%s\n' "$1"; read -r -p "Pulsa Enter para cerrar esta ventana. " _; exit 1; }

[ -f .venv/bin/activate ] || parar "No encuentro el entorno (.venv). Crea uno con: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"
# shellcheck disable=SC1091
source .venv/bin/activate

# Si ya está encendido, solo abre el navegador.
if curl -s -o /dev/null --max-time 2 "$DIRECCION/"; then
    echo "Cursosia ya estaba encendido. Abro el navegador."
    xdg-open "$DIRECCION/" > /dev/null 2>&1
    exit 0
fi

# PostgreSQL tiene que estar encendido (en esta laptop arranca solo con el sistema).
if ! pg_isready -q -h localhost -p 5432; then
    parar "PostgreSQL no responde. Enciéndelo con:  sudo systemctl start postgresql"
fi

echo "== Aplicando migraciones pendientes (si las hay)"
python manage.py migrate --noinput || parar "Falló migrate. Mira el mensaje de arriba."

# Abre el navegador cuando el servidor ya responda (no antes).
(
    for _ in $(seq 1 40); do
        curl -s -o /dev/null --max-time 1 "$DIRECCION/" && { xdg-open "$DIRECCION/" > /dev/null 2>&1; exit 0; }
        sleep 0.5
    done
) &

printf '\n== Cursosia en %s   (panel del dueño: %s/admin/)\n== Para detenerlo: Ctrl+C\n\n' "$DIRECCION" "$DIRECCION"
python manage.py runserver "127.0.0.1:$PUERTO"
parar "El servidor se detuvo."
