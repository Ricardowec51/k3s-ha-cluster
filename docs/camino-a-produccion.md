# Camino a producción

Este cluster es un **ambiente de desarrollo y arquitectura de referencia**.
Corre en hardware doméstico y casi sin uso real.
El objetivo es que la arquitectura y la forma de implementarla sean las
que después se llevarán a un ambiente de **producción**.

Este documento lista qué se mantiene igual y qué hay que cambiar en ese paso.
Mantenerlo al día cada vez que se tome una decisión "de laboratorio".

Creado el 2026-11-23.

---

## 1. Lo que se lleva tal cual (patrones validados)

| Pieza | Qué está probado | Dónde |
|---|---|---|
| K3s HA | 3 masters con etcd (tolera perder 1), VIP de API con kube-vip, workers en hosts físicos distintos | `README.md` |
| Balanceo | MetalLB con pool de IPs propio | `README.md` |
| PostgreSQL | CloudNativePG, 3 instancias (1 primario + 2 réplicas) en 3 hosts, failover automático probado (2026-11-23) | `emprendedores-ltda/k8s/postgres-cnpg-cluster.yaml` |
| Mantenimiento | Rotación de hosts sin corte (`monthly-maintenance.sh prepare/restore`) | `mantenimiento-proxmox.md` |
| Respaldos | Varias capas, **verificadas** y con **aviso por correo**: dump diario de la BD, snapshots ZFS de PVCs, PBS semanal de VMs | `README.md` § Backups |
| Certificados | cert-manager con renovación automática | `README.md` |
| Arranque tras corte | Orden de encendido y dependencias documentadas | `energia-y-arranque.md` |

> Lección aprendida (jun→nov 2026): los respaldos de PBS fallaron 5 meses sin que nadie lo notara.
> En producción, **todo respaldo tiene restauración probada y alerta si falla o si no corre**.

---

## 2. Lo que hay que cambiar

### 2.1 Almacenamiento y respaldos — crítico
- [ ] **Hoy un solo TrueNAS** guarda los PVCs, el datastore de PBS y discos de VMs. Es un punto único de falla.
  Para producción hay dos opciones:
  - almacenamiento replicado (Ceph/Longhorn, o dos NAS con replicación);
  - o, como mínimo, PVCs sobre almacenamiento que no comparta equipo con los respaldos.
- [ ] **Respaldos fuera del equipo y fuera del sitio** (regla 3-2-1). Hoy los respaldos de PBS viven en el mismo TrueNAS.
  Para laboratorio está pendiente copiarlos al Synology DS1621+.
  En producción hace falta una copia fuera del sitio: nube o un PBS remoto con sync.
- [ ] **Restauración probada de forma periódica**, no solo `verify`: restaurar una VM y la BD en un entorno aparte.
- [ ] **Respaldo continuo de la BD** (WAL + base backup con barman/plugin de CNPG hacia object storage, con PITR).
  Hoy solo hay un dump diario.

### 2.2 Base de datos
- [ ] **Replicación síncrona**: al menos 1 réplica síncrona (`minSyncReplicas: 1`, `maxSyncReplicas: 1`), para no perder escrituras en un failover.
  Hoy es asíncrona.
- [ ] Usar `.spec.enablePDB` en lugar de la ventana de mantenimiento antigua.
  CNPG lo advierte al aplicar.
- [ ] Recursos (requests/limits) y parámetros de Postgres dimensionados según la carga real.

### 2.3 Configuración como código (GitOps)
- [ ] **Hoy hay cambios aplicados a mano** con `kubectl patch` o `helm --set` que no están en Git:
  - Rancher: hostname, IP y startupProbe;
  - Prometheus: `retentionSize` y PVC de 30 Gi;
  - anotaciones de MetalLB y otros.
  En producción **todo vive en Git** y se aplica desde ahí con Argo CD o Flux.
  El cluster debe poder reconstruirse desde cero con el repo.
- [ ] Values de Helm versionados para cada chart (Rancher, kube-prometheus-stack, CNPG, MetalLB, cert-manager, democratic-csi).
- [ ] Infraestructura de VMs reproducible (Terraform/OpenTofu o Ansible) en vez de crear VMs a mano.

### 2.4 Secretos
- [ ] Hoy hay Secrets de Kubernetes sin cifrar, y algunas contraseñas quedaron anotadas en texto plano.
  En producción:
  - Secrets cifrados en Git (SOPS o Sealed Secrets) o un gestor externo (Vault o External Secrets);
  - rotación de credenciales.
- [ ] La contraseña de aplicación de Gmail se comparte entre TrueNAS, Proxmox y PBS.
  En producción, usar un relay SMTP propio o una credencial por servicio.

### 2.5 Red, DNS y TLS
- [ ] Hoy los nombres son `*.sslip.io` con certificados internos.
  En producción: dominio propio, DNS real, certificados públicos (Let's Encrypt vía cert-manager) e Ingress con TLS.
- [ ] Separar redes: gestión (Proxmox/IPMI), almacenamiento (iSCSI/NFS), servicios y usuarios (VLANs).
  Hoy casi todo está en 192.168.1.0/24.
- [ ] Reglas de acceso: NetworkPolicies en el cluster y firewall entre redes.

### 2.6 Hardware y energía
- [ ] Hoy son mini-PCs y desktops: Minisforum MS-01, Dell con i5 serie T.
  Tienen límites térmicos (el DELL Gen 13 llega a 77–82 °C) y no tienen IPMI ni gestión remota.
  En producción: servidores con gestión fuera de banda (iDRAC/iLO/IPMI), fuentes y discos redundantes y monitoreo de hardware.
- [ ] UPS con apagado ordenado automático (NUT) y arranque automático confiable.
  Hoy el WOL no siempre despierta los hosts.
- [ ] Proxmox: **HA no está configurado**. Si un host se cae, sus VMs no se mueven solas.
  En producción hay que decidirlo: HA de Proxmox con almacenamiento compartido, o confiar solo en el HA de K3s, con workers sin estado.

### 2.7 Observabilidad y alertas
- [ ] Grafana es sin estado y tiene 2 réplicas, cada una con su propia SQLite.
  Hay que darle una BD persistente y dashboards como código.
- [ ] Prometheus: definir retención y almacenamiento según requisitos y llevarlo a Helm (ver 2.3).
- [x] Alertmanager con un destino real: **correo a ricardowec@gmail.com por Gmail SMTP** (2026-11-25), `configs/monitoring/alertmanager-correo.yaml` (AlertmanagerConfig + `spec.alertmanagerConfiguration`, fuera de Helm a propósito; Secret `monitoring/alertmanager-gmail`). Probado con una alerta manual. Watchdog e `info` no avisan.
- [ ] Versionar los values de `monitoring`: hoy Helm dice Prometheus 20Gi pero el PVC real es 30Gi + retentionSize (parches fuera de Helm) → no hacer `helm upgrade monitoring` sin reconciliar antes.
- [ ] Logs centralizados (Loki o similar) y monitoreo externo de los servicios públicos.

### 2.8 Seguridad y operación
- [ ] Usuarios y roles: no usar `root@pam` ni el admin por defecto en el día a día; RBAC en K3s y Rancher.
- [ ] Actualizaciones con ambiente de pruebas: probar primero en desarrollo (este cluster) y luego en producción.
- [ ] Runbooks de incidentes y de restauración: ampliar `energia-y-arranque.md` y `mantenimiento-proxmox.md`.
- [ ] Requisitos del negocio: definir RPO/RTO (cuánto dato y cuánto tiempo se puede perder).
  De eso depende el resto del diseño.

---

## 3. Decisiones de laboratorio tomadas a propósito

Están bien para desarrollo. Hay que revisarlas antes de pasar a producción.

| Fecha | Decisión | Por qué en desarrollo | En producción |
|---|---|---|---|
| 2026-11-22 | Turbo desactivado y governor `powersave` en DELL/DELL1 | Temperatura | Hardware con refrigeración adecuada |
| 2026-11-23 | DELL (Gen 13) vacío en standby; todo en DELL1 (Gen 11) | DELL calienta | Capacidad N+1 real |
| 2026-11-23 | Disco de worker-02 en ZFS local de msa (antes NFS) | Evitar el iowait de NFS; los workers no guardan estado | Igual: workers sin estado, disco local |
| 2026-11-23 | Postgres 3 instancias, replicación asíncrona | Carga casi nula | Al menos 1 réplica síncrona (2.2) |
| 2026-11-23 | BIOS AC Recovery = "Last power state" | Así se configuran todas las máquinas | Revisar junto con UPS/NUT (2.6) |

## Exposición a internet (2026-11-25)
- [x] Paneles de administración cerrados a internet: lista de acceso de NPM **"Solo LAN + Tailscale"** (192.168.1.0/24 + 100.64.0.0/10) en 14 hosts (Proxmox, TrueNAS, NPM, Rancher, Portainer, Grafana, Prometheus, Longhorn, Uptime, dashboard, contactos, FactuScan). nuc10, nuc13 y pxmx desactivados. Script: `scripts/npm_acceso.py` (`--revertir` para deshacer). Verificado desde 6 países con check-host.net: 403; sitios públicos 200.
- Antes del cierre, los logs de NPM mostraban escaneos reales (p. ej. 20.204.65.71 contra prom, 20.28.214.139 contra el Proxmox de DELL).
- [x] 2026-11-26: re-verificado con check-host.net, 4 nodos por host. Los 14 paneles dan 403, nuc10 no responde, y rwagnerit.com, emprendedores.ec (+www) y erp dan 200.
  Corregidos backends muertos en NPM: msn2 apuntaba a .91 y ahora a .86; rancher apuntaba a .29 y ahora a .32. p102 (Portainer, .102) ya no existe.
- ⚠️ rancher, longhorn, uptime y dashboard están **proxied en Cloudflare** (nube naranja). NPM ve IPs de Cloudflare, así que la lista de acceso los bloquea para todos, incluso desde la LAN y Tailscale.
  Se arregla con el DNS dividido (ver abajo) o pasándolos a "solo DNS".
- [ ] Acceso remoto por Tailscale. El subnet router real es **RPI55**: apple-tv lleva 74 días offline, hay que borrarlo.
  Propuesta:
  - Segundo subnet router en TrueNAS, para tener failover.
  - DNS dividido en Tailscale: `rwagnerit.com` → 192.168.1.254.
  - Registros locales en el UDM para los paneles → 192.168.1.5.
  - Quitar el "search domain" `1.1.1.1`, que está mal puesto en la consola de Tailscale.
- [x] UDM (2026-11-26): 13 registros DNS locales de los paneles → 192.168.1.5 (`docs/red-unifi.md` §6.6).
  NPM: uptime de .30 a .33; longhorn desactivado, porque ya no está instalado.
  Falta que Ricardo configure en la consola de Tailscale: el DNS dividido, quitar el search domain `1.1.1.1` y borrar apple-tv.
- [x] Alertas de frescura de TODOS los respaldos (2026-11-26): Pushgateway + reglas. Ver `docs/respaldos-alertas.md`.
- [x] Cloudflare (2026-11-26). Token de API en el llavero, servicio `cloudflare-rwagnerit`.
  - SSL de la zona: de Flexible a **Full (strict)**.
  - **rwagnerit.com y www con proxy**.
  - El resto de subdominios pasaron de CNAME al apex a registros A, solo DNS, con la misma IP. Los 4 paneles que tenían proxy ya funcionan desde la LAN.
  - Respaldo de la zona: `configs/cloudflare/` (local, fuera de git).
- [ ] Pendientes:
  - Borrar del DNS público los paneles, cuando existan los registros locales del UDM.
  - NPM: aceptar la IP real detrás de Cloudflare.
  - ha.rwagnerit.com da 400 vía NPM: falta `trusted_proxies: 192.168.1.5` en HA, porque NPM cambió de .155 a .5.
- [ ] Siguientes: redundancia de NPM (SPOF); arranque tras cortes (hay solar + batería + UPS: falta la señal de apagado ordenado y la BIOS en "encender al volver la luz"); aplicar Tailscale también internamente.
