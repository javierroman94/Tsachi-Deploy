# TSÁCHI Deploy

Experimental Linux deployment utility for externally obtained server binaries. Supply an independently verified SHA-256 digest. Releases are stored separately from world data. No automatic external mod downloads.

**Compatibility:** use `TSACHI_ROOT`. The legacy `NOVA_ROOT` name is still accepted when `TSACHI_ROOT` is not set. The linked Alpha release predates rebranding.

Usage: python3 deploy.py install VERSION HTTPS_URL SHA256
Switch to an installed version: python3 deploy.py activate VERSION
Rollback: python3 deploy.py rollback

### Prepare an update without activation

```sh
python3 deploy.py install VERSION HTTPS_URL SHA256 --stage-only
python3 bundle.py VERSION LOCAL_TAR_GZ SHA256 --stage-only
python3 deploy.py status
# Stop all engine processes, check the staged version, then:
python3 deploy.py activate VERSION
```

The optional flag verifies and stages files without changing either activation pointer. Without it, existing installation behavior still activates immediately, so stop the engine first. Activation and rollback reject missing/non-executable binaries, external release symlinks and unexpected server aliases. A broken current binary does not prevent rollback to a valid previous binary. The install root must be controlled by the operator. This does not rehash staged files during activation, verify engine compatibility, or make the two activation pointers crash-transactional; it does not roll back worlds.

Set TSACHI_ROOT to an absolute writable installation directory. Stop the server before activation or rollback. This prototype rolls back binaries only, not world data. Verify upstream licenses before redistribution. Pterodactyl/Calagopus templates require real-panel validation.

## Complete engine bundles
Use `python3 bundle.py VERSION LOCAL_TAR_GZ SHA256` with an independently verified archive containing an executable `horizon-server` at its root (current development code also recognizes a single `horizon-server-linux-x86_64` wrapper directory). The installer rejects links, special files, unsafe paths and oversized archives. It stages before activation and supports the existing rollback command. Stop all engine processes before activation; world data is not rolled back. The official Horizon v0.2.97 download and digest were verified, but its executable smoke test remains unsuccessful; full compatibility is not established. Do not redistribute Minecraft assets. The `server` alias is not a configured Horizon startup command; use the documented Horizon adapter with explicit world directory.

## Ecosistema TSÁCHI

Proyecto independiente de Javier Román, Ecuador. No es una actualización oficial de NOVA PX.

| Repositorio | Función | Estado |
|---|---|---|
| [TSÁCHI Launcher](https://github.com/javierroman94/Tsachi-Launcher) | Launcher, núcleo Rust, perfiles y mods | Desarrollo |
| [TSÁCHI Client](https://github.com/javierroman94/Tsachi-Client) | Cliente Fabric, HUD y módulos | Base heredada; migración |
| [TSÁCHI Server](https://github.com/javierroman94/Tsachi-Server) | Administración local de motores, métricas y respaldos | Alpha experimental |
| [TSÁCHI Deploy](https://github.com/javierroman94/Tsachi-Deploy) | Instalación, integridad y rollback de binarios | Alpha experimental |

TSÁCHI Core API, Bridge, servicios independientes y red multijugador son objetivos de desarrollo, no servicios de producción confirmados. Horizon es un motor externo cuya compatibilidad completa aún debe validarse. Las versiones publicadas anteriormente mantienen su nombre e historial. Consulta [la política de migración](docs/IDENTITY-MIGRATION.md).

## Descargas Alpha históricas

[v0.1.0-alpha](https://github.com/javierroman94/Tsachi-Deploy/releases/tag/v0.1.0-alpha): imagen Docker y SHA256SUMS. El soporte de carpeta contenedora se añadió después de este lanzamiento. Consulta las [pruebas de integración](https://github.com/javierroman94/Tsachi-Deploy/actions) y [guía de paneles](docs/panels.md). GHCR sigue pendiente; descarga mediante GitHub Releases.
