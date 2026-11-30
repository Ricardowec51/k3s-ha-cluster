# Guía rápida de Rancher para el cluster K3s

**Dirección:** https://192.168.1.32.sslip.io — usuario `rwagner`
**Versión:** Rancher 2.13.2. La interfaz está solo en inglés.

Al entrar aparece la lista de clusters. Hay uno solo, **`local`**: haz clic en su
nombre y a la izquierda verás el menú del cluster.

> **Filtro de namespace (arriba, al centro):** por defecto muestra "Only User Namespaces".
> Elige uno (por ejemplo `erp-ec`) para ver solo lo de esa aplicación.

## Dónde está cada aplicación

| Aplicación | Namespace |
|---|---|
| ERP (Odoo) + su Postgres | `erp-ec` |
| Sitio, blog y admin de EMPRENDEDORES.LTD + Postgres + pgAdmin | `contactos` |
| factuscan | `factuscan` |
| Sitio rwagnerit.com | `rwagnerit-web` |
| CMS de Publicaciones | `publicaciones-cms` |
| Homepage | `homepage` |
| Grafana, Prometheus, Pushgateway | `monitoring` |
| Uptime Kuma | `monitoring-tools` |
| Registry de imágenes (.64:5000) | `registry` |
| Respaldos programados | `backups` |

## Tareas de todos los días

| Quiero… | Dónde | Cómo |
|---|---|---|
| Ver si todo está bien | **Cluster → Dashboard** | Arriba: nodos y recursos. Abajo: "Events" con avisos recientes |
| Ver los nodos | **Cluster → Nodes** | Estado `Active` = bien. Se ve CPU y memoria de cada uno |
| **Reiniciar una aplicación** | **Workloads → Deployments** | Menú **⋮** de la fila → **Redeploy**. Levanta pods nuevos y apaga los viejos sin corte (si tiene 1 réplica, el corte es de segundos) |
| Ver los **logs** | **Workloads → Pods** | Menú **⋮** del pod → **View Logs** |
| Entrar a la consola de un pod | **Workloads → Pods** | Menú **⋮** → **Execute Shell** |
| Escalar (más o menos copias) | **Workloads → Deployments** → clic en el nombre | Botones **−** / **+** junto a "Scale" |
| Correr un respaldo ya | **Workloads → CronJobs** (namespace `backups` o `erp-ec`) | Menú **⋮** → **Run Now** |
| Ver por qué un pod no arranca | **Workloads → Pods** → clic en el pod | Pestaña **Events** (ej. `ImagePullBackOff`, `Multi-Attach`) |
| Ver IPs de los servicios | **Service Discovery → Services** | Columna "Target" / IP externa (192.168.1.31–70) |
| Ver discos (volúmenes) | **Storage → PersistentVolumeClaims** | Todos deben estar `Bound` |
| Usar kubectl sin la Mac | Ícono **>_** arriba a la derecha | "Kubectl Shell" en el navegador |
| Ver métricas y gráficos | **Monitoring** en el menú, o Grafana http://192.168.1.58 | — |

## ⚠️ Lo que NO conviene hacer desde Rancher

- **Postgres (`postgres-contactos-*`, `postgres-erp-ec-*`):** no borrar sus pods, PVCs
  ni escalarlos. Los maneja el operador CloudNativePG; para cambiar el primario se usa
  el script de mantenimiento (o pedírmelo).
- **Drenar nodos (Cordon / Drain) para mantenimiento de Proxmox:** usar
  `scripts/utils/monthly-maintenance.sh prepare/restore` (ver `mantenimiento-proxmox.md`):
  revisa etcd, Postgres y el quórum antes de dejarte reiniciar. Drenar a mano desde Rancher
  no hace esos chequeos.
- **Desplegar una versión nueva del ERP:** siempre con `./deploy.sh` del repo del ERP, no
  cambiando la imagen en "Edit Config". "Redeploy" (reiniciar la misma versión) sí está bien.
- **Apps → actualizar Rancher, monitoring o democratic-csi:** no. Esas actualizaciones se
  planifican aparte (Rancher tiene ajustes hechos a mano en Helm).
- **Namespaces `cattle-*`, `kube-system`, `democratic-csi`, `metallb-system`:** no tocar.
  Son el propio Rancher, el almacenamiento y las IPs de los servicios.
- **Fleet / Continuous Delivery:** está instalado pero no se usa.

## Si algo se ve mal

1. **Cluster → Dashboard → Events**: casi siempre dice la causa.
2. Pod en `ImagePullBackOff` con imagen `192.168.1.64:5000/...`: revisar que el pod del
   `registry` esté `Running`; después, en el pod con problemas, **⋮ → Delete** (se recrea solo).
3. Pod en `Init:0/1` con evento `Multi-Attach` justo después de mover pods: esperar ~10 min,
   se resuelve solo.
4. Si no está claro, pedirle a Claude Code: "revisa el cluster K3s".
