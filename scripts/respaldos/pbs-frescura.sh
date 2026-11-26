#!/bin/bash
# Frescura de PBS → Pushgateway (2026-11-26). Corre en la VM PBS (192.168.1.230), cada hora.
#   Instalar:  scp scripts/respaldos/pbs-frescura.sh root@192.168.1.230:/usr/local/bin/
#              echo '23 * * * * root /usr/local/bin/pbs-frescura.sh' > /etc/cron.d/pbs-frescura   (en PBS)
# Por cada VM/CT del datastore toma el snapshot más nuevo TERMINADO (tiene index.json.blob) y empuja su hora.
# Solo reporta lo que tuvo respaldo en los últimos 35 días: una VM sacada del job deja de avisar después de eso.
set -uo pipefail
DS=/mnt/pbs-datastore
PUSH=http://192.168.1.66:9091/metrics/job/pbs
LIMITE=$(( $(date +%s) - 35*86400 ))

out="# TYPE respaldo_ultimo_ok_timestamp_seconds gauge"$'\n'
for dir in "$DS"/vm/* "$DS"/ct/*; do
    [ -d "$dir" ] || continue
    ultimo=$(ls -1 "$dir" | grep -E '^[0-9]{4}-' | sort | while read -r s; do
                 [ -f "$dir/$s/index.json.blob" ] && echo "$s"; done | tail -1)
    [ -n "$ultimo" ] || continue
    ts=$(date -d "$ultimo" +%s) || continue
    [ "$ts" -ge "$LIMITE" ] || continue
    out+="respaldo_ultimo_ok_timestamp_seconds{respaldo=\"pbs\",objetivo=\"$(basename "$(dirname "$dir")")/$(basename "$dir")\",frecuencia=\"semanal\"} $ts"$'\n'
done
# PUT reemplaza el grupo completo
printf '%s' "$out" | curl -sf -m 20 -X PUT --data-binary @- "$PUSH" || { echo "pbs-frescura: no pude empujar a $PUSH" >&2; exit 1; }
