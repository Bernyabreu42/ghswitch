# Distribución autónoma de ghswitch

Esta guía documenta cómo convertir `ghswitch` en una herramienta que el usuario
pueda instalar sin Python ni `uv`.

> Estado: **planificado, no implementado**.
>
> `uv` seguirá siendo válido para desarrollar el proyecto, pero desaparecerá de
> las instrucciones de instalación para usuarios finales.

## Objetivo

La experiencia final debe ser:

```powershell
# Windows
winget install BernyAbreu.ghswitch
```

```bash
# macOS o Linux
brew install Bernyabreu42/tap/ghswitch
```

Mientras los paquetes pasan por los procesos de aprobación, se ofrecerán
instaladores directos:

```powershell
irm https://raw.githubusercontent.com/Bernyabreu42/ghswitch/main/install.ps1 | iex
```

```bash
curl -fsSL https://raw.githubusercontent.com/Bernyabreu42/ghswitch/main/install.sh | sh
```

## Decisiones técnicas

- **Empaquetador inicial:** PyInstaller en modo `onefile`.
- **Plataforma inicial:** Windows x64.
- **Distribución:** ejecutables adjuntos a GitHub Releases.
- **Automatización:** GitHub Actions con un runner nativo por sistema operativo.
- **Integridad:** archivo SHA-256 por cada binario publicado.
- **Dependencias externas:** GitHub CLI (`gh`) y Git.
- **Runtime interno:** Python, Textual y las demás dependencias se incluyen en
  el ejecutable.

PyInstaller no compila de forma cruzada. El ejecutable de Windows debe
construirse en Windows, el de macOS en macOS y el de Linux en Linux.

## Fase 1 — Preparar el ejecutable

### 1. Crear un entry point congelable

Agregar `src/ghswitch/__main__.py`:

```python
from ghswitch.cli import main


if __name__ == "__main__":
    main()
```

Esto también permitirá ejecutar:

```bash
python -m ghswitch
```

### 2. Agregar PyInstaller como dependencia de desarrollo

```bash
uv add --dev "pyinstaller>=6,<7"
```

PyInstaller nunca debe agregarse a las dependencias de ejecución del usuario.

### 3. Construir localmente en Windows

```powershell
uv run pyinstaller `
  --clean `
  --noconfirm `
  --onefile `
  --name ghswitch `
  --paths src `
  src/ghswitch/__main__.py
```

Resultado esperado:

```text
dist/
└── ghswitch.exe
```

### 4. Probar el binario

Ejecutar estas comprobaciones en una terminal nueva:

```powershell
.\dist\ghswitch.exe --version
.\dist\ghswitch.exe --check
.\dist\ghswitch.exe
```

Validar además:

- ejecución dentro y fuera de un repositorio;
- terminal amplia y compacta;
- cambio entre dos cuentas;
- actualización de `user.name` y `user.email` locales;
- restauración correcta de la terminal con `q` y `Ctrl+C`;
- mensaje claro cuando `gh` o Git no están instalados;
- funcionamiento en Windows Sandbox sin Python ni `uv`.

No publicar un binario que solo se haya probado en la máquina de desarrollo.

## Fase 2 — Automatizar los builds

### 1. Crear el workflow

Agregar `.github/workflows/release.yml`.

El workflow debe ejecutarse con etiquetas `v*` y usar una matriz:

| Runner | Artefacto |
|---|---|
| `windows-latest` | `ghswitch-windows-x64.exe` |
| `ubuntu-latest` | `ghswitch-linux-x64` |
| `macos-latest` | `ghswitch-macos-arm64` y, posteriormente, x64 |

Cada job debe:

1. descargar el commit etiquetado;
2. configurar Python y `uv`;
3. instalar las dependencias bloqueadas;
4. ejecutar `pytest`;
5. ejecutar `ruff check src tests`;
6. construir el binario;
7. probar `ghswitch --version`;
8. calcular SHA-256;
9. subir el binario y su checksum como artefactos.

### 2. Crear el release

Un job final debe descargar todos los artefactos y adjuntarlos a un GitHub
Release asociado a la etiqueta.

Convención recomendada:

```text
ghswitch-windows-x64.exe
ghswitch-windows-x64.exe.sha256
ghswitch-linux-x64
ghswitch-linux-x64.sha256
ghswitch-macos-arm64
ghswitch-macos-arm64.sha256
```

Los releases deben crearse primero como borradores. Publicarlos únicamente
después de descargar y probar cada artefacto.

## Fase 3 — Versionado y publicación

La versión aparece actualmente en dos lugares:

- `pyproject.toml`
- `src/ghswitch/__init__.py`

Antes de cada release:

1. actualizar ambas versiones;
2. ejecutar todas las pruebas;
3. actualizar el README y las notas de cambios;
4. crear un commit de release;
5. crear una etiqueta firmada o anotada;
6. subir el commit y la etiqueta.

Ejemplo:

```bash
git tag -a v0.2.0 -m "ghswitch v0.2.0"
git push origin main
git push origin v0.2.0
```

En el futuro conviene mantener una única fuente de versión para evitar
desincronizaciones.

## Fase 4 — Instalador de Windows

Crear `install.ps1` en la raíz pública del repositorio.

El script debe:

1. detectar la arquitectura;
2. consultar el release más reciente;
3. descargar el `.exe` y el `.sha256`;
4. validar el checksum antes de instalar;
5. instalar en:

   ```text
   %LOCALAPPDATA%\Programs\ghswitch\bin\ghswitch.exe
   ```

6. agregar esa carpeta al `PATH` del usuario de forma idempotente;
7. comprobar `gh --version` y `git --version`;
8. ejecutar `ghswitch --version`;
9. explicar que debe abrirse una terminal nueva si cambió el `PATH`.

Requisitos del instalador:

- no solicitar permisos de administrador;
- no imprimir tokens ni información de `gh auth`;
- no sobrescribir archivos ajenos;
- permitir seleccionar una versión específica;
- fallar si el checksum no coincide;
- incluir una opción de desinstalación.

Antes de recomendar `irm ... | iex`, documentar también cómo descargar e
inspeccionar el script manualmente.

## Fase 5 — Instalador de macOS y Linux

Crear `install.sh`.

El script debe:

1. detectar sistema operativo y arquitectura;
2. seleccionar el asset correcto del release;
3. descargar y validar SHA-256;
4. instalar en `${XDG_BIN_HOME:-$HOME/.local/bin}`;
5. aplicar permiso ejecutable;
6. informar si la carpeta no está en `PATH`;
7. comprobar `gh`, Git y `ghswitch --version`.

No usar `sudo` de forma automática.

## Fase 6 — Publicar en WinGet

Completar esta fase después de tener al menos un release estable y un asset
Windows con URL permanente.

1. Instalar el creador de manifiestos:

   ```powershell
   winget install Microsoft.WingetCreate
   ```

2. Crear un manifiesto con identificador:

   ```text
   BernyAbreu.ghswitch
   ```

3. Usar el ejecutable del GitHub Release como instalador portable.
4. Declarar GitHub CLI y Git como dependencias cuando el esquema lo permita.
5. Validar:

   ```powershell
   winget validate <ruta-al-manifiesto>
   ```

6. Probar la instalación en Windows Sandbox.
7. Enviar el manifiesto a `microsoft/winget-pkgs`.
8. Esperar la validación automática y revisión manual.

Una vez aprobado:

```powershell
winget install BernyAbreu.ghswitch
```

## Fase 7 — Homebrew

Crear un repositorio público `homebrew-tap` y una fórmula que:

- descargue el binario del release correspondiente;
- verifique SHA-256;
- instale `ghswitch` en el prefijo de Homebrew;
- declare `gh` y Git como dependencias;
- incluya una prueba `ghswitch --version`.

Instalación objetivo:

```bash
brew install Bernyabreu42/tap/ghswitch
```

## Firma y confianza

Los binarios sin firma pueden generar advertencias:

- Windows SmartScreen puede advertir sobre un `.exe` nuevo.
- macOS Gatekeeper puede bloquear binarios no firmados o no notarizados.

Para una distribución madura:

1. obtener un certificado de firma de código para Windows;
2. firmar antes de calcular los checksums;
3. usar Apple Developer ID para macOS;
4. notarizar los binarios de macOS;
5. generar attestations de compilación en GitHub Actions;
6. conservar logs y checksums de cada release.

Nunca almacenar certificados o llaves de firma en el repositorio. Deben vivir en
GitHub Actions Secrets o en un proveedor seguro.

## Actualizaciones

Inicialmente, las actualizaciones deben gestionarlas los instaladores:

```powershell
winget upgrade BernyAbreu.ghswitch
```

```bash
brew upgrade ghswitch
```

No implementar un auto-updater interno hasta que existan releases firmados y un
canal de actualización estable.

## Archivos que se agregarían

```text
.github/
└── workflows/
    ├── ci.yml
    └── release.yml

install.ps1
install.sh

src/ghswitch/
└── __main__.py
```

Opcionalmente:

```text
packaging/
├── ghswitch.spec
├── winget/
└── homebrew/
```

## Definición de terminado

- [ ] El usuario no necesita Python ni `uv`.
- [ ] El ejecutable funciona en un sistema limpio.
- [ ] Windows, macOS y Linux se construyen en runners nativos.
- [ ] Cada asset tiene checksum SHA-256.
- [ ] Las pruebas se ejecutan antes de construir.
- [ ] El release se crea desde una etiqueta versionada.
- [ ] Los instaladores son idempotentes.
- [ ] El `PATH` queda correctamente configurado.
- [ ] `gh` y Git se validan con mensajes accionables.
- [ ] Ningún token, certificado o llave privada entra en Git.
- [ ] El README documenta el método simple y conserva una sección para
      contribuidores.
- [ ] Existe un procedimiento probado de desinstalación y rollback.

## Orden recomendado

Para evitar trabajo prematuro:

1. estabilizar `v0.1.x`;
2. construir y probar Windows x64;
3. publicar un release manual;
4. crear `install.ps1`;
5. automatizar releases;
6. agregar Linux y macOS;
7. enviar a WinGet;
8. crear el tap de Homebrew;
9. evaluar firma de código.

Este orden entrega valor temprano sin comprometerse de inmediato con todas las
plataformas y canales de distribución.
