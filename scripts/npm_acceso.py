#!/usr/bin/env python3
"""Cierra los paneles de administración publicados en Nginx Proxy Manager (2026-11-25).

    python3 scripts/npm_acceso.py            # aplica (idempotente)
    python3 scripts/npm_acceso.py --revertir # quita la lista de acceso y reactiva los hosts desactivados

- Lista de acceso "Solo LAN + Tailscale": permite 192.168.1.0/24 y 100.64.0.0/10 (Tailscale), niega el resto.
  Desde internet esos paneles responden 403. En casa siguen funcionando; por Tailscale, entrar por la IP de LAN
  (el subnet router publica 192.168.1.0/24) o por el nombre si se resuelve a la IP interna.
- Hosts de máquinas que ya no existen: desactivados (no borrados).
- Credenciales de NPM: llavero de macOS, servicio "npm-rwagnerit" (creado con `security add-generic-password`).
"""
import json, subprocess, sys, urllib.request

API = "http://192.168.1.5:81/api"
LISTA = "Solo LAN + Tailscale"
RESTRINGIR = ["dell.rwagnerit.com", "msa.rwagnerit.com", "msn2.rwagnerit.com", "tnas.rwagnerit.com",
              "rpm.rwagnerit.com", "rancher.rwagnerit.com", "p102.rwagnerit.com", "graf.rwagnerit.com",
              "prom.rwagnerit.com", "longhorn.rwagnerit.com", "uptime.rwagnerit.com", "dashboard.rwagnerit.com",
              "contactos.rwagnerit.com", "srimail.rwagnerit.com"]
DESACTIVAR = ["nuc10.rwagnerit.com", "nuc13.rwagnerit.com", "pxmx.rwagnerit.com",
              "longhorn.rwagnerit.com"]  # longhorn: desinstalado del cluster (2026-11-26)
# Siguen públicos a propósito: rwagnerit.com, erp/www/api.emprendedores.ec, emprendedores.ec,
# n8n (webhooks + conector de Claude), ha (Home Assistant), hand (MCP de Claude).


def llavero(*args):
    return subprocess.check_output(["security", "find-generic-password", "-s", "npm-rwagnerit", *args], text=True)


def req(method, path, token=None, body=None):
    r = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                               headers={"Content-Type": "application/json", **({"Authorization": "Bearer " + token} if token else {})})
    with urllib.request.urlopen(r, timeout=120) as resp:
        return json.load(resp)


def main():
    usuario = [l.split('"')[3] for l in llavero().splitlines() if '"acct"' in l][0]
    token = req("POST", "/tokens", body={"identity": usuario, "secret": llavero("-w").strip()})["token"]
    hosts = {h["domain_names"][0]: h for h in req("GET", "/nginx/proxy-hosts", token)}
    revertir = "--revertir" in sys.argv

    listas = {l["name"]: l for l in req("GET", "/nginx/access-lists", token)}
    if not revertir and LISTA not in listas:
        listas[LISTA] = req("POST", "/nginx/access-lists", token, {
            "name": LISTA, "satisfy_any": False, "pass_auth": False, "items": [],
            "clients": [{"address": "192.168.1.0/24", "directive": "allow"},
                        {"address": "100.64.0.0/10", "directive": "allow"},
                        {"address": "all", "directive": "deny"}]})
        print(f"✅ Lista de acceso creada: {LISTA} (id {listas[LISTA]['id']})")
    lid = 0 if revertir else listas[LISTA]["id"]

    for d in RESTRINGIR:
        h = hosts.get(d)
        if not h:
            print(f"⚠️  {d}: no existe"); continue
        if h["access_list_id"] != lid:
            req("PUT", f"/nginx/proxy-hosts/{h['id']}", token, {"access_list_id": lid})
        print(f"{'↩️ ' if revertir else '🔒'} {d}: lista_acceso={lid}")
    for d in DESACTIVAR:
        h = hosts.get(d)
        if not h:
            continue
        accion = "enable" if revertir else "disable"
        if bool(h["enabled"]) == revertir:
            continue
        req("POST", f"/nginx/proxy-hosts/{h['id']}/{accion}", token, {})
        print(f"{'↩️ ' if revertir else '⏸️ '} {d}: {'reactivado' if revertir else 'desactivado'}")


if __name__ == "__main__":
    main()
