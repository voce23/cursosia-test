#!/usr/bin/env bash
# Publicar una versión en el servidor, paso a paso, y PARAR en el primer problema (etapa 53; docs/PUBLICAR.md).
#
# Uso, con el entorno activo, desde la carpeta lms:
#   ./publicar.sh <servidor> <dominio> [referencia] [sitio]
#     <servidor>    como lo escribirías en «ssh» (un alias o usuario@dirección)
#     <dominio>     el dominio del sitio en el servidor (por ejemplo lms.yase.my): el recorrido de ensayo lo pide con ese nombre
#     [referencia]  la rama o la etiqueta a publicar (por defecto main)
#     [sitio]       el nombre del sitio en el servidor (por defecto cursosia)
#   Variables (para pruebas o casos raros): PUBLICAR_SSH_OPCIONES, PUBLICAR_VERIFICAR, PUBLICAR_ENSAYO.
#
# Qué hace, en este orden (si un paso falla, no sigue):
#   1. El árbol de trabajo está limpio (nada sin guardar).
#   2. La referencia ya está en GitHub, y es lo que vas a publicar (la rama al día con origin; la etiqueta, subida).
#   3. ./verificar.sh termina bien (revisión de Django, migraciones, secretos y pruebas).
#   4. En el servidor: «sudo -n sitio actualizar» (copia de seguridad, código, migraciones y reinicio).
#   5. El recorrido de ensayo (comprobar_sitio.py) contra el servidor, por un túnel de ssh: cero fallas.
#   Si el paso 5 encuentra fallas, dice cómo volver: «sudo sitio volver <sitio>».
set -euo pipefail

paso() { printf '\n== %s\n' "$1"; }
falla() { printf '\nNO SE PUBLICÓ (o quedó a medias): %s\n' "$1" >&2; exit 1; }

SERVIDOR="${1:-}"; DOMINIO="${2:-}"; REF="${3:-main}"; SITIO="${4:-cursosia}"
[ -n "$SERVIDOR" ] && [ -n "$DOMINIO" ] || { sed -n '2,/^set -e/p' "$0" | sed '$d' | sed 's/^# \{0,1\}//'; exit 1; }
[[ "$SITIO" =~ ^[a-z][a-z0-9]{1,19}$ ]] || falla "el nombre del sitio no es válido (minúsculas y números, de 2 a 20, empezando con letra): $SITIO"
[[ "$REF" =~ ^[A-Za-z0-9._/-]+$ ]] || falla "la referencia tiene caracteres raros: $REF"
[[ "$DOMINIO" =~ ^[A-Za-z0-9.-]+$ ]] || falla "el dominio tiene caracteres raros: $DOMINIO"
# shellcheck disable=SC2206
SSH_OPCIONES=(${PUBLICAR_SSH_OPCIONES:-})
VERIFICAR="${PUBLICAR_VERIFICAR:-./verificar.sh}"
ENSAYO="${PUBLICAR_ENSAYO:-python comprobar_sitio.py}"
cd "$(dirname "$0")"

paso "1 de 5: el árbol de trabajo está limpio"
[ -z "$(git status --porcelain)" ] || { git status --short; falla "hay cambios sin guardar: guarda con git commit (o descártalos) antes de publicar."; }

paso "2 de 5: «$REF» ya está en GitHub"
git fetch -q origin || falla "no pude hablar con GitHub (git fetch)."  # sin --tags: git se niega a traer una etiqueta que difiere de la local, y eso se revisa abajo con ls-remote
if git show-ref -q --verify "refs/tags/$REF"; then
  [ "$(git ls-remote --tags origin "refs/tags/$REF" | wc -l)" -gt 0 ] || falla "la etiqueta $REF existe aquí pero NO está en GitHub: git push origin $REF"
  [ "$(git ls-remote --tags origin "refs/tags/$REF" | cut -f1)" = "$(git rev-parse "refs/tags/$REF")" ] || falla "la etiqueta $REF apunta a cosas distintas aquí y en GitHub."
  echo "etiqueta $REF → $(git log --oneline -1 "refs/tags/$REF")"
elif git show-ref -q --verify "refs/remotes/origin/$REF"; then
  [ "$(git rev-parse "$REF" 2> /dev/null || true)" = "$(git rev-parse "refs/remotes/origin/$REF")" ] || falla "tu rama $REF y la de GitHub no son iguales: git push (o git pull) antes de publicar."
  [ "$(git rev-parse --abbrev-ref HEAD)" = "$REF" ] || falla "estás en otra rama ($(git rev-parse --abbrev-ref HEAD)): cámbiate a $REF para verificar lo mismo que vas a publicar."
  echo "rama $REF → $(git log --oneline -1 "$REF")"
else
  falla "no encuentro «$REF» como etiqueta ni como rama de GitHub."
fi
if git show-ref -q --verify "refs/tags/$REF"; then
  [ "$(git rev-parse HEAD)" = "$(git rev-parse "refs/tags/$REF^{commit}")" ] || falla "estás parado en otro lugar que la etiqueta $REF: git checkout $REF, para verificar lo mismo que vas a publicar."
fi

paso "3 de 5: verificar (la rutina de siempre)"
$VERIFICAR || falla "la verificación falló: arréglalo y vuelve a intentar. No se tocó el servidor."

paso "4 de 5: actualizar el servidor ($SERVIDOR, sitio $SITIO, $REF)"
ssh "${SSH_OPCIONES[@]}" "$SERVIDOR" "sudo -n sitio actualizar $SITIO $REF" || falla "la actualización del servidor falló (la salida está arriba). La copia de seguridad se hizo antes. Revisa el sitio; para volver: ssh -t $SERVIDOR 'sudo sitio volver $SITIO'"

paso "5 de 5: recorrido de ensayo contra el servidor"
PUERTO=$((20000 + RANDOM % 20000))
ssh "${SSH_OPCIONES[@]}" -f -N -L "127.0.0.1:$PUERTO:127.0.0.1:80" -o ExitOnForwardFailure=yes "$SERVIDOR" || falla "no pude abrir el túnel ssh para el ensayo."
PIDTUNEL="$(ss -ltnp 2> /dev/null | grep "127.0.0.1:$PUERTO " | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2 || true)"
cerrar_tunel() { [ -z "${PIDTUNEL:-}" ] || kill "$PIDTUNEL" 2> /dev/null || true; }
trap cerrar_tunel EXIT
if $ENSAYO "http://127.0.0.1:$PUERTO" --host "$DOMINIO" --https; then
  printf '\nPUBLICADO: %s está en %s (%s) y el recorrido de ensayo no encontró fallas.\n' "$SITIO" "$REF" "$DOMINIO"
else
  falla "el recorrido de ensayo encontró fallas (arriba). El sitio YA está actualizado. Para volver a la versión anterior: ssh -t $SERVIDOR 'sudo sitio volver $SITIO'"
fi
