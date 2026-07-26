<div align="center">

# ghswitch

### Tu identidad de GitHub, visible y correcta en cada repositorio.

Una interfaz de terminal para administrar varias cuentas de GitHub, cambiar la
cuenta activa y mantener sincronizada la identidad Git local del proyecto en el
que estás trabajando.

[![Version](https://img.shields.io/badge/version-0.1.0-89b4fa?style=flat-square)](#)
[![Python](https://img.shields.io/badge/Python-%E2%89%A53.10-89dceb?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Textual](https://img.shields.io/badge/Textual-8%2B-cba6f7?style=flat-square)](https://textual.textualize.io/)
[![Platforms](https://img.shields.io/badge/Windows%20%7C%20macOS%20%7C%20Linux-a6e3a1?style=flat-square)](#compatibilidad)
[![License](https://img.shields.io/badge/license-MIT-f9e2af?style=flat-square)](#licencia)

</div>

![Command Center de ghswitch](screenshots/ghswitch-command-center.png)

`ghswitch` reúne en una sola vista la cuenta activa de GitHub CLI, las cuentas
disponibles, el repositorio actual, la rama, la ruta de trabajo y la identidad
que se usará en los próximos commits.

> [!IMPORTANT]
> `ghswitch` está en etapa alpha (`v0.1.0`). La interfaz y los comandos pueden
> evolucionar antes de la primera versión estable.

## Por qué existe

Trabajar con una cuenta personal, otra de trabajo y cuentas de clientes suele
crear dos fuentes de verdad distintas:

- **Autenticación:** qué cuenta usa GitHub CLI para hablar con GitHub.
- **Autoría:** qué `user.name` y `user.email` registra Git en los commits.

`ghswitch` hace ambas visibles y las coordina al cambiar de cuenta. Si lo
ejecutas dentro de un repositorio, actualiza la identidad Git **solo para ese
repositorio**; si lo ejecutas fuera de uno, cambia únicamente la cuenta activa
de GitHub CLI.

```mermaid
flowchart LR
    A["Seleccionas una cuenta"] --> B["gh auth switch"]
    B --> C["GitHub CLI usa la cuenta elegida"]
    A --> D{"¿Estás dentro de un repositorio?"}
    D -- "Sí" --> E["Actualiza user.name y user.email locales"]
    D -- "No" --> F["No modifica la configuración Git"]
```

## Capacidades

| | Capacidad | Qué resuelve |
|---|---|---|
| `◉` | Cambio de cuenta | Activa cualquiera de las sesiones registradas en `gh`. |
| `⌁` | Contexto del repositorio | Muestra repositorio, rama y ruta de trabajo actuales. |
| `✦` | Identidad Git local | Sincroniza nombre y correo sin tocar la configuración global. |
| `◎` | Perfil y permisos | Presenta estado, perfil público y scopes de cada cuenta. |
| `↔` | Diseño adaptable | Divide los paneles en pantallas amplias y los apila en ventanas compactas. |
| `⌨` | Teclado y mouse | Permite navegar, seleccionar y ejecutar acciones de ambas formas. |

## Requisitos

- [GitHub CLI](https://cli.github.com/) (`gh`) instalado y disponible en `PATH`.
- [Git](https://git-scm.com/) para detectar repositorios y configurar su identidad.
- [uv](https://docs.astral.sh/uv/) para instalar `ghswitch` como herramienta aislada.
- Una terminal moderna con color Unicode; Windows Terminal, iTerm2, Kitty y
  terminales Linux recientes son buenas opciones.

`uv` puede proporcionar automáticamente una versión compatible de Python, por
lo que no necesitas administrarla por separado.

### Instalar los requisitos

<details open>
<summary><strong>Windows · PowerShell</strong></summary>

```powershell
winget install --id GitHub.cli --source winget
winget install --id Git.Git --source winget
winget install --id=astral-sh.uv -e
```

Cierra por completo la ventana de terminal y abre una nueva para que los cambios
de `PATH` entren en vigor.

</details>

<details>
<summary><strong>macOS · Homebrew</strong></summary>

```bash
brew install gh git uv
```

</details>

<details>
<summary><strong>Linux</strong></summary>

Instala `gh` siguiendo la
[guía oficial para Linux](https://github.com/cli/cli/blob/trunk/docs/install_linux.md)
y después instala `uv`:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

</details>

## Instalación

Por ahora, `ghswitch` se instala desde el código fuente:

```bash
git clone https://github.com/bernyabreu42/ghswitch.git
cd ghswitch
uv tool install .
```

Si `uv` informa que su directorio de ejecutables no está en `PATH`, ejecuta:

```bash
uv tool update-shell
```

Abre una terminal nueva y verifica la instalación:

```bash
ghswitch --version
```

La salida esperada es:

```text
ghswitch 0.1.0
```

## Primer uso

### 1. Conecta tus cuentas

GitHub CLI conserva las credenciales de forma segura en el almacén de
credenciales del sistema. Ejecuta el inicio de sesión una vez por cada cuenta:

```bash
gh auth login --hostname github.com --web
```

Comprueba las sesiones registradas:

```bash
gh auth status
```

También puedes agregar una cuenta desde la propia interfaz con
**`+ Add account`** o la tecla **`n`**.

### 2. Abre el proyecto correcto

Ejecuta `ghswitch` desde el directorio en el que vas a trabajar:

```bash
cd ruta/al/proyecto
ghswitch
```

En la cabecera verás:

```text
Active Account:  @usuario  on  github.com
Repository:      organización/proyecto  ·  branch main
Path:            ruta/al/proyecto
```

Fuera de un repositorio, `ghswitch` sigue permitiendo administrar cuentas, pero
indica que no se detectó un repositorio y no modifica ninguna identidad Git.

### 3. Cambia de cuenta

1. Selecciona una cuenta inactiva con `↑` / `↓`, `j` / `k` o el mouse.
2. Presiona `Enter` o haz clic sobre la fila.
3. Revisa el repositorio y la identidad actuales en la confirmación.
4. Presiona `Enter` otra vez para aplicar el cambio; `Esc` cancela.

Al confirmar, `ghswitch`:

1. ejecuta `gh auth switch` para activar la cuenta;
2. obtiene el nombre público de su perfil;
3. configura `user.name` y `user.email` con alcance `--local` si hay un
   repositorio detectado;
4. recarga la interfaz para mostrar el estado final.

Si el perfil no publica un correo, usa
`usuario@users.noreply.github.com`.

## Interfaz

### Command Center

La vista amplia mantiene las cuentas y el perfil seleccionado visibles al mismo
tiempo. `● active` identifica la cuenta que usa GitHub CLI y `○ ready` indica
una sesión válida disponible para cambiar.

### Modo compacto

![Modo compacto de ghswitch](screenshots/ghswitch-compact.png)

Por debajo de 100 columnas, el panel de perfil se apila debajo de la lista. Entre
100 y 139 columnas, la distribución se ajusta para conservar legibilidad; desde
140 columnas se presenta la vista dividida completa.

### Estados de cuenta

| Estado | Significado |
|---|---|
| `● active` | Sesión válida y actualmente activa en GitHub CLI. |
| `○ ready` | Sesión válida disponible para seleccionar. |
| `✕ invalid` | Token inválido, expirado o no utilizable por `gh`. |

## Atajos

| Acción | Teclas |
|---|---|
| Mover la selección | `↑` / `↓` o `k` / `j` |
| Ir al inicio / final | `g` / `G` o `Home` / `End` |
| Cambiar a la cuenta seleccionada | `Enter` |
| Agregar otra cuenta | `n` |
| Recargar cuentas, perfiles y repositorio | `r` o `R` |
| Abrir / cerrar ayuda | `?` |
| Salir | `q` o `Ctrl` + `C` |
| Cancelar una confirmación | `Esc` |

Los controles de la cabecera —`+ Add account`, `r Refresh` y `? Help`— también
aceptan clic.

## Comandos

```text
ghswitch [OPTIONS]

Options:
  --version  Muestra la versión y termina.
  --check    Imprime cuentas y contexto sin abrir la TUI.
  --help     Muestra la ayuda de la CLI.
```

Ejemplos:

```bash
# Diagnóstico rápido, útil en scripts
ghswitch --check
```

## Qué cambia —y qué no—

| Operación | Alcance |
|---|---|
| Cuenta activa de `gh` | Host seleccionado, normalmente `github.com`. |
| `git config user.name` | Solo el repositorio detectado (`--local`). |
| `git config user.email` | Solo el repositorio detectado (`--local`). |
| Configuración Git global | **No se modifica.** |
| Remotos, ramas y archivos | **No se modifican.** |
| Tokens | Los administra GitHub CLI; `ghswitch` no los guarda. |

> [!NOTE]
> La cuenta autenticada y el autor de un commit son conceptos distintos.
> `ghswitch` los sincroniza al confirmar un cambio dentro de un repositorio,
> pero no reescribe commits existentes.

## Solución de problemas

<details>
<summary><strong><code>ghswitch</code> no se reconoce como comando</strong></summary>

Actualiza el `PATH` administrado por `uv`:

```bash
uv tool update-shell
```

Cierra la ventana completa de terminal, abre una nueva y comprueba:

```powershell
uv tool dir --bin
Get-Command ghswitch
ghswitch --version
```

</details>

<details>
<summary><strong><code>gh</code> no se encuentra</strong></summary>

En Windows:

```powershell
winget install --id GitHub.cli --source winget
```

Después de instalarlo, cierra la ventana de terminal —no solo la pestaña— y
verifica:

```bash
gh --version
```

</details>

<details>
<summary><strong>No aparece ninguna cuenta</strong></summary>

Inicia sesión y vuelve a cargar la interfaz:

```bash
gh auth login --hostname github.com --web
gh auth status
```

Dentro de `ghswitch`, presiona `r`.

</details>

<details>
<summary><strong>Una cuenta aparece como <code>invalid</code></strong></summary>

Revisa el diagnóstico de GitHub CLI:

```bash
gh auth status
```

Después vuelve a autenticar la cuenta:

```bash
gh auth login --hostname github.com --web
```

</details>

<details>
<summary><strong>El repositorio no se detecta</strong></summary>

Confirma que la terminal está dentro del proyecto:

```bash
git rev-parse --show-toplevel
```

No es obligatorio tener un remoto `origin`; un repositorio Git local también se
detecta. Si ejecutas `ghswitch` desde otra ruta, mostrará correctamente que no
hay contexto de repositorio.

</details>

<details>
<summary><strong>Git bloquea el repositorio por propiedad dudosa</strong></summary>

Git puede rechazar un directorio cuyo propietario no coincide con el usuario
actual. Si conoces y confías en ese proyecto, autorízalo explícitamente:

```bash
git config --global --add safe.directory "C:/ruta/al/proyecto"
```

No agregues rutas desconocidas ni uses un comodín global.

</details>

<details>
<summary><strong>La aplicación se cerró inesperadamente</strong></summary>

`ghswitch` restaura la terminal y escribe el traceback en:

```text
~/.ghswitch-crash.log
```

Incluye ese archivo, la salida de `ghswitch --check` y la versión obtenida con
`ghswitch --version` al reportar el problema. No publiques tokens ni
credenciales.

</details>

## Seguridad

- Las credenciales siguen bajo el control de GitHub CLI y el almacén seguro del
  sistema operativo.
- `ghswitch` consulta cuentas con `gh auth status` y perfiles públicos con
  `gh api`.
- Nunca imprime ni persiste el valor de los tokens.
- La identidad Git se escribe únicamente en `.git/config` del repositorio
  confirmado.
- El cambio requiere confirmación explícita y puede cancelarse con `Esc`.

Consulta la
[documentación oficial de `gh auth login`](https://cli.github.com/manual/gh_auth_login)
para conocer cómo GitHub CLI almacena y utiliza las credenciales.

## Desarrollo

```bash
git clone https://github.com/bernyabreu42/ghswitch.git
cd ghswitch

uv sync --extra dev
uv run ghswitch
```

Validación local:

```bash
uv run pytest
uv run ruff check .
```

La hoja de ruta para distribuir ejecutables autónomos, instaladores y paquetes
sin requerir Python ni `uv` está en [DISTRIBUTION.md](DISTRIBUTION.md).

Estructura principal:

```text
src/ghswitch/
├── cli.py          # Entry point, diagnóstico y recuperación de terminal
├── gh.py           # Integración segura con GitHub CLI
├── git.py          # Detección de repositorio e identidad Git local
└── tui/
    └── app.py      # Command Center construido con Textual

tests/              # Pruebas de CLI, GitHub, Git y TUI
screenshots/        # Capturas y utilidades de documentación
```

## Compatibilidad

El paquete declara soporte para Windows, macOS y Linux con Python 3.10 o
superior. La experiencia principal se ha validado en Windows Terminal.

## Licencia

Distribuido bajo licencia MIT.

---

<div align="center">

**Cambia de cuenta con intención. Haz commits con la identidad correcta.**

[Volver arriba](#ghswitch)

</div>
