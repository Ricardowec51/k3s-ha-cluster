# Alertas de respaldos atrasados

Desde el 2026-11-26. Llegan por correo a ricardowec@gmail.com, con asunto `[K3s FIRING] RespaldoAtrasado`.
Usan Alertmanager, configurado en `configs/monitoring/alertmanager-correo.yaml`. Mientras una alerta siga activa, el correo se repite cada 12 h. Cuando se resuelve llega un correo `RESOLVED`.

## Cómo funciona

Cada respaldo, al terminar **bien**, deja la hora de su último éxito en un **Pushgateway** del cluster (`monitoring/pushgateway`, 192.168.1.66:9091):

```
respaldo_ultimo_ok_timestamp_seconds{respaldo, objetivo, frecuencia}
```

Prometheus la lee cada minuto. Si la hora envejece más que el umbral, salta la alerta.
Por eso también avisa cuando el respaldo **ni siquiera arrancó**: cron roto, máquina apagada, script borrado.

| respaldo | quién reporta | qué | umbral |
|---|---|---|---|
| `pbs` | cron horario en la VM PBS (`/etc/cron.d/pbs-frescura` → `/usr/local/bin/pbs-frescura.sh`, fuente `scripts/respaldos/pbs-frescura.sh`) | snapshot terminado más nuevo de cada VM/CT del datastore `backups` | 8 días (job semanal, domingos) |
| `ds218` | `/mnt/pool_1/scripts/k8s-offsite-backup.sh` en TrueNAS, al final si salió OK | copia externa diaria 03:30 | 26 h |
| `ds1621` | el mismo script con `ds1621.conf` | copia externa semanal (domingos 05:00) | 8 días |
| `snapshots-zfs` | el mismo script, al arrancar | `auto-daily-*` más nuevo de k8s-iscsi, k8s-nfs y forgejo | 26 h |
| `forgejo-mirrors` | CronJob `backups/forgejo-mirrors-frescura` (cada hora, :17) | `mirror_updated` de cada uno de los 38 mirrors | 26 h |
| ERP_EC | kube-state-metrics (`erp-ec/erp-ec-backup`, reglas en el chart del ERP) | CronJob diario | 26 h |
| contactos + factuscan_db | kube-state-metrics (`contactos/postgres-backup-daily`) | CronJob diario | 26 h |

Las reglas están en `configs/monitoring/respaldos/reglas.yaml`:
- `RespaldoAtrasado`
- `RespaldoSinReporte`: una fuente sin ningún dato.
- `PushgatewayCaido`
- `RespaldoK3sAtrasado`

## Seguridad del Pushgateway
No tiene autenticación. Por eso tiene una NetworkPolicy que solo deja escribir a TrueNAS (.100), PBS (.230) y al namespace `backups`. Prometheus, desde `monitoring`, lo lee.
El servicio usa `externalTrafficPolicy: Local` para que se vea la IP real de origen. Desde el Mac **no** responde, y es a propósito.
Persistencia en un PVC de 1Gi (`truenas-iscsi`): si el pod se reinicia, no se pierden los últimos éxitos.

## Qué hacer cuando llega una alerta
- **pbs**: `ssh -i ~/.ssh/id_ed25519_cluster root@192.168.1.230 'proxmox-backup-manager task list | head'`. En PVE (DELL1) mirar el job `backup-dc62e6ef-2f0e`. Ver la memoria/incidente de jun→nov 2026: el datastore sin `.chunks`.
- **ds218 / ds1621**: mirar `/mnt/pool_1/scripts/logs/k8s-offsite-*.log` en TrueNAS. La causa típica es que el NAS no despertó por WOL. El script también manda su propio correo "ERROR backup K3s -> …".
- **snapshots-zfs**: en TrueNAS, Data Protection → Periodic Snapshot Tasks (ids 2, 4, 6).
- **forgejo-mirrors**: abrir http://192.168.1.100:30142. Si el token de GitHub venció, ver la memoria de Forgejo (hay que recrear los mirrors).
- **RespaldoSinReporte**, tras reinstalar algo: volver a correr la fuente a mano. PBS: `/usr/local/bin/pbs-frescura.sh`. Forgejo: `kubectl -n backups create job --from=cronjob/forgejo-mirrors-frescura manual-1`.

## Probar que el correo llega
Hay que empujar a mano un éxito viejo, por ejemplo desde TrueNAS:
```
echo -e '# TYPE respaldo_ultimo_ok_timestamp_seconds gauge\nrespaldo_ultimo_ok_timestamp_seconds{respaldo="prueba",objetivo="x",frecuencia="diaria"} 1' \
  | curl -X PUT --data-binary @- http://192.168.1.66:9091/metrics/job/prueba
```
El correo llega a los ~11 min.
Después hay que borrar la prueba: `curl -X DELETE http://192.168.1.66:9091/metrics/job/prueba` (desde TrueNAS).

## Cambios fuera del repo (no versionados)
- TrueNAS: `k8s-offsite-backup.sh`. Tiene un respaldo previo, `k8s-offsite-backup.sh.bak-20261126`. Se agregaron `push_ok`, el reporte de snapshots al inicio y el reporte del NAS tras `TERMINADO OK`.
- PBS: `/usr/local/bin/pbs-frescura.sh` + `/etc/cron.d/pbs-frescura`.

## Certificados de NPM (2026-11-26)
El CronJob `monitoring/certificados-npm` está en `configs/monitoring/respaldos/certificados.yaml` y corre cada hora, a los :41.
Se conecta a NPM (192.168.1.5:443) con el nombre de cada dominio y verifica el certificado igual que un navegador. Después empuja `npm_cert_expiry_timestamp_seconds{dominio}`. Si el certificado no es válido, empuja 0.
No usa credenciales de NPM.

Alertas:
- **CertificadoPorVencer**: quedan menos de 14 días, o el certificado no es válido. NPM renueva unos 30 días antes, así que si llega a 14 algo falló.
- **CertificadosSinChequeo**: el chequeo lleva más de 3 h sin correr.

Si llega CertificadoPorVencer:
1. Abrir NPM → SSL Certificates → el certificado → "Renew Now" y leer el error.
2. Revisar que `http://<dominio>/.well-known/acme-challenge/x` responda **404** desde fuera (check-host.net). Con 403 o timeout, Let's Encrypt no puede validar.

Al agregar o quitar un proxy host en NPM, actualizar `DOMINIOS` en el ConfigMap.
