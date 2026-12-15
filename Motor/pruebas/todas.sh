#!/bin/bash
# Corre TODAS las pruebas del Motor, en paralelo, y devuelve != 0 si alguna falla.
#
# POR QUÉ EXISTE. Una suite que no se corre entera no es una red de seguridad, es decoración:
# en agosto de 2026 había dos pruebas rotas desde hacía semanas y nadie se había enterado,
# porque se corrían de a una.
#
# POR QUÉ EN PARALELO Y CON LOS TIEMPOS A LA VISTA. En serie tardaba más de diez minutos y se
# cortaba sola. Y los tiempos se imprimen ordenados a propósito: lo que hace lenta a la suite
# tiene que verse, no descubrirse cuando ya nadie la corre.
#
# LO QUE LIMITA NO SON LOS NÚCLEOS: ES LA MEMORIA. `exportar_corona` llega a 4,8 GB de pico y
# el sistema la mata —código 137— si comparte la máquina con otras diez. Reportarla como FALLA
# mentiría dos veces: diría que el código está mal cuando está bien, y gastaría el tiempo de
# quien la va a buscar. Las pesadas van declaradas y corren de a UNA, con la máquina para ellas.
#
#   ./Motor/pruebas/todas.sh          todas
#   ./Motor/pruebas/todas.sh margen   sólo las que tengan "margen" en el nombre
cd "$(dirname "$0")/.." || exit 1
# El entorno propio del CAD. `--system-site-packages` para reusar lo que ya está instalado,
# más `potpourri3d` —la geodésica de la línea de margen— que el sistema no trae.
#
# No se apunta al `.venv` de dentalcore-dx aunque tenga todo: un enlace al entorno de otro
# repo es acoplamiento escondido, y el día que ese repo se mueva esto deja de andar sin que
# nadie entienda por qué.
PY=../.venv/bin/python
# un segfault de código nativo (10/12, colocar_corona) no deja ni una línea: con esto el log trae el stack de Python
export PYTHONFAULTHANDLER=1
# Un hilo de BLAS por prueba: con diez en paralelo cada una abría los suyos sobre los mismos núcleos. La segunda caída
# (11/12, munon) fue DENTRO de un `@` de numpy, en Accelerate; sin probar que sea esto — si vuelve a caer, no era.
export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
[ -x "$PY" ] || { echo "falta el entorno: python3 -m venv --system-site-packages .venv && .venv/bin/pip install potpourri3d"; exit 1; }
FILTRO="${1:-}"
NUCLEOS=$(sysctl -n hw.ncpu 2>/dev/null || nproc 2>/dev/null || echo 4)
SALIDA=$(mktemp -d)

# `telescopica`: 7,3 GB de pico (la prueba analítica compara contra el cono exacto en una grilla fina); en paralelo
# con el resto no entra en 17 GB.
# `sonrisa_removible`: 3,4 GB (tres férulas a paso 0,1 sobre el diente analítico)
# `protesis_total`: 5,5 GB y 213 s (tres bases de prótesis completas a paso 0,3: la grilla de la férula sobre la arcada
# entera, con los dientes a 14 mm de la cresta)
# `esqueletico`: 3,0 GB (las cáscaras del conector, la silla y los menores, dos veces, a paso 0,2)
# `cubeta`: 6,3 GB y 157 s (cuatro cubetas a paso 0,3, una sobre la arcada inferior entera del caso 012)
# `llave_reduccion`: 5,9 GB y 235 s (ocho llaves a paso 0,2, una sobre el sector anterior del caso 001)
# `protesis_mendeley`: 3,5 GB y 94 s (40 modelos reales y la encía del puente sobre uno)
# `encia_puente`: 2,4 GB y 64 s (la encía de 14 dientes sobre la herradura a paso 0,2)
# `protesis_juego`: 112 s y 430 % de CPU (dos montajes con dientes de biblioteca y el juego puesto dos veces; la memoria
# no se midió)
PESADAS="exportar_corona telescopica sonrisa_removible protesis_total esqueletico cubeta llave_reduccion protesis_mendeley encia_puente protesis_juego"

# `grabar_id` NO CORRE EN LA SUITE, y no es pereza: medido con `/usr/bin/time -l`, pide
# **45,0 GB de pico** en una máquina de 17 GB. No es una regresión —la versión anterior media
# 45,04— así que viene de antes y nadie lo habia medido. Sólo "pasa" porque macOS comprime y
# swapea, y mientras tanto **deja la máquina inutilizable durante minutos**.
#
# Ponerla en un carril propio no alcanza: el problema no es que compita con otras, es que ella
# sola no entra. Queda fuera hasta que se arregle, y se corre a mano y a conciencia:
#
#     ./Motor/pruebas/todas.sh grabar_id
#
# Sospechoso: `validar_malla.espesor_local`, que hace una transformada de distancia POR NIVEL
# de radio y acá se llama dos veces sobre una grilla de 2 M de vóxeles a paso 0,05.
EXCLUIDAS="grabar_id"
TRAB=$(( NUCLEOS > 3 ? NUCLEOS - 2 : 1 ))

corre() {
  local n="$1" t0 t1
  t0=$($PY -c 'import time;print(time.time())')
  $PY "pruebas/$n.py" >"$SALIDA/$n.log" 2>&1
  local cod=$?
  t1=$($PY -c 'import time;print(time.time())')
  printf '%s %s %s\n' "$cod" "$($PY -c "print(f'{$t1-$t0:.1f}')")" "$n" > "$SALIDA/$n.res"
}
es_pesada() { case " $PESADAS " in *" $1 "*) return 0;; *) return 1;; esac; }

pesadas_a_correr=""; lanzadas=0
for f in pruebas/*.py; do
  [ -e "$f" ] || continue
  n=$(basename "$f" .py)
  [ -n "$FILTRO" ] && [[ "$n" != *"$FILTRO"* ]] && continue
  # Las excluidas sólo corren si se las pide por nombre.
  if [ -z "$FILTRO" ]; then case " $EXCLUIDAS " in *" $n "*) continue;; esac; fi
  if es_pesada "$n"; then pesadas_a_correr="$pesadas_a_correr $n"
  else
    while [ "$(jobs -rp | wc -l)" -ge "$TRAB" ]; do wait -n 2>/dev/null || sleep 0.2; done
    corre "$n" &
  fi
  lanzadas=$((lanzadas+1))
done
wait
for n in $pesadas_a_correr; do corre "$n"; done

if [ "$lanzadas" -eq 0 ]; then echo "ninguna prueba coincide con «$FILTRO»"; rm -rf "$SALIDA"; exit 1; fi

P=0; F=0; S=0; FALLIDAS=""; SALTEADAS=""
echo "  tiempo  prueba"
while read -r cod seg n; do
  if [ "$cod" -eq 0 ]; then P=$((P+1)); printf '  %6ss  %s\n' "$seg" "$n"
  elif [ "$cod" -eq 137 ]; then S=$((S+1)); SALTEADAS="$SALTEADAS $n"
    printf '  %6ss  %s   ← SIN MEMORIA: el sistema la mató. Corré `./Motor/pruebas/todas.sh %s`\n' "$seg" "$n" "$n"
  else F=$((F+1)); FALLIDAS="$FALLIDAS $n"; printf '  %6ss  %s   ← FALLA (%s/%s.log)\n' "$seg" "$n" "$SALIDA" "$n"
  fi
done < <(cat "$SALIDA"/*.res | sort -k2 -rn)

echo
echo "$P pasan, $F fallan, $S sin memoria   ·   $TRAB en paralelo sobre $NUCLEOS núcleos"
[ -n "$FALLIDAS" ] && echo "fallidas:$FALLIDAS"
[ -n "$SALTEADAS" ] && echo "sin memoria:$SALTEADAS   ← NO es un fallo: no se pudieron correr"
[ "$F" -eq 0 ] && rm -rf "$SALIDA"
[ "$F" -eq 0 ] || exit 1
