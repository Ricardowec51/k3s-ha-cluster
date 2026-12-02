# k3s-ha-cluster — CLAUDE.md

Infraestructura del cluster K3s de EMPRENDEDORES.LTD: instalador HA (kube-vip + MetalLB + Ansible),
configs, scripts de operación y runbooks. Es **desarrollo / arquitectura de referencia** para un futuro
prod, pero sirve apps reales expuestas a internet (ERP_EC, CMS, rwagnerit.com): no romper nada a la ligera.

## Antes de trabajar
- **Operar el cluster** (salud, apps, Postgres, respaldos, alertas, despliegues): usa la skill `k3s`.
  Ahí están las reglas, el inventario (`references/inventario.md`) y los problemas conocidos.
  No dupliques esa información en este repo.
- kubectl siempre con el contexto `k3s-produccion`.
- Panorama general del repo: @README.md

## Mapa del repo
| Ruta | Qué hay |
|---|---|
| `k3s_installer_complete.sh`, `hosts.ini`, `provisioning/proxmox/` | Instalación de nodos y del cluster |
| `scripts/utils/` | Operación: `health-check.sh`, `backup-cluster.sh`, `monthly-maintenance.sh`, `k3s-energia.sh` |
| `scripts/respaldos/` | Vigilancia de respaldos (PBS) |
| `configs/` | Manifiestos aplicados a mano (monitoring, contactos) |
| `docs/` | Runbooks (ver abajo) |
| `backups-pve/`, `configs/cloudflare/` | **Ignorados en git**: pueden tener datos sensibles. Nunca comitearlos |

## Runbooks (`docs/`)
- `camino-a-produccion.md` — checklist hacia prod. **Todo atajo de laboratorio se anota aquí.**
- `energia-y-arranque.md` — cortes de luz / tormentas (con `~/bin/k3s-energia`).
- `mantenimiento-proxmox.md` — rotación de hosts (skill `proxmox-mantenimiento`).
- `respaldos-alertas.md` — CNPG, PBS, snapshots ZFS, Pushgateway, Alertmanager.
- `red-unifi.md` — WiFi/UniFi (skill `red-unifi`).
- `rancher-guia.md` — Rancher en https://192.168.1.32.sslip.io.

## Reglas del repo
- Diagnosticar es libre; cambiar el cluster pide OK por cada acción (detalle en la skill `k3s`).
- **Nada de `helm upgrade monitoring`** sin reconciliar antes los values parcheados a mano.
- Si un manifiesto se aplica a mano, guárdalo en `configs/` y anótalo en `camino-a-produccion.md`.
- Secretos: nunca en archivos del repo, commits ni chats. Antes de comitear: `git diff` completo + permisos 600.
- Commit/push solo cuando Ricardo lo pida.
- Si cambia un hecho estable (IP, nodo, versión), actualiza README.md y el inventario de la skill `k3s`.

## Trampas conocidas
- `hosts.ini` puede quedar desfasado del cluster real: verifica con `kubectl get nodes -o wide`.
- ERP_EC **no** se despliega desde aquí: solo con `/Volumes/Externo/erp-ec/deploy.sh`.
