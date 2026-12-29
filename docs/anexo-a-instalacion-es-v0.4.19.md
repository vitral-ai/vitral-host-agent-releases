# Anexo A. Instalar Vitral Host 0.4.19 en DEV

> **Antiguo.** Este anexo es de la versión 0.4.19 y sus comandos ya no sirven. Usa los pasos del [README](../README.md).

**Vitral Host 0.4.19** firmado y colector de Sesiones **CSL 0.5.24**. Usa tu propia cuenta de **Vitral DEV**, el enlace web de DEV que te entregó el equipo y la misma cuenta local para instalar, usar y retirar Vitral. Abre un navegador en ese equipo para aprobar el acceso. La cuenta de Claude Code o Codex se configura aparte en la herramienta que vayas a usar.

Usa **CSL 0.5.24** en todos los equipos de la prueba. Si el ensayo usa una cuenta DEV nueva, inicia sesión con esa misma cuenta en cada equipo y usa en cada uno el usuario local nuevo asignado. Prepara Codex y Claude Code con sus propios inicios de sesión en ambos equipos antes de intentar reanudar.

[Publicación firmada de Vitral Host 0.4.19](https://github.com/vitral-ai/vitral-host-agent-releases/releases/tag/host-agent-publish-v0.4.19)

## Preparar Codex para Reanudar

Para **Reanudar** con Codex en este ensayo, usa **Codex CLI 0.172.0** en Linux y macOS y **0.171.0** en Windows. En Linux y macOS usa el paquete nativo oficial completo, que incluye `codex-package.json` y `bin/codex`. Instálalo antes de ejecutar el asistente para que este encuentre el ejecutable.

En Linux o macOS ejecuta este bloque con el usuario nuevo del ensayo. La ruta `$HOME/.local/bin` debe preceder a cualquier otra instalación de Codex en `PATH`.

```bash
(
  set -eu
  umask 022
  case "$(uname -s):$(uname -m)" in
    Linux:x86_64) target=x86_64-unknown-linux-musl; sha=63e3b00065ed7f62166d0522e17f663cb866a31d80d03e63365482ed34a1d991 ;;
    Linux:aarch64) target=aarch64-unknown-linux-musl; sha=faf17b8071927f33346a805dc8cb45de4e08c0d75cf0e5e68cecddca28b8861e ;;
    Darwin:arm64) target=aarch64-apple-darwin; sha=0970016d48209a09c4039139629ed79b4a31c5e3d864e792c043419d98fa6466 ;;
    Darwin:x86_64) target=x86_64-apple-darwin; sha=b5e94828f45171f13d81de2b96cae05c0b7e6a7f2f7d3c9d4e748be3d3906c02 ;;
    *) exit 1 ;;
  esac
  etapa=$(mktemp -d)
  trap 'rm -rf -- "$etapa"' EXIT
  archivo="$etapa/codex.tar.gz"
  curl -fsSLo "$archivo" "https://github.com/openai/codex/releases/download/rust-v0.172.0/codex-package-$target.tar.gz"
  if [ "$(uname -s)" = Darwin ]; then
    printf '%s  %s\n' "$sha" "$archivo" | shasum -a 256 -c
  else
    printf '%s  %s\n' "$sha" "$archivo" | sha256sum -c
  fi
  mkdir "$etapa/paquete"
  tar -xzf "$archivo" -C "$etapa/paquete"
  metadata=$(find "$etapa/paquete" -name codex-package.json -type f)
  test -f "$metadata"
  paquete=$(dirname "$metadata")
  test -x "$paquete/bin/codex"
  destino="$HOME/.local/share/vitral-codex/0.172.0-$target"
  mkdir -p "$HOME/.local/bin" "$(dirname "$destino")"
  test ! -e "$destino"
  test ! -e "$HOME/.local/bin/codex"
  test ! -L "$HOME/.local/bin/codex"
  mv "$paquete" "$destino"
  ln -s "$destino/bin/codex" "$HOME/.local/bin/codex"
)
export PATH="$HOME/.local/bin:$PATH"
codex --version
```

**Ubuntu y actualizaciones desde 0.4.18.** Para **Reanudar** en el mismo equipo o en otro con Codex instalado mediante npm, Vitral comprueba que solo tu usuario pueda escribir en el ejecutable nativo. Una instalación existente de npm con `umask 0002` puede dejarlo con permiso de escritura para el grupo. Si Vitral bloquea la reanudación por este motivo, el mensaje muestra el archivo exacto y el comando `chmod go-w -- 'ruta-exacta-que-muestra-Vitral'`. Usa ese comando para un archivo recién instalado y verificado que no se haya expuesto a otros usuarios. Si desconoces quién pudo modificar el archivo, reinstala un paquete oficial verificado en una ruta nueva después de ejecutar `umask 022`.

En Windows, usa el paquete npm oficial con la instalación de Node.js para tu usuario. Comprueba que `codex --version` imprime `codex-cli 0.171.0` antes de continuar.

```powershell
npm install -g @openai/codex@0.171.0
if ($LASTEXITCODE -ne 0) { throw 'Falló la instalación de Codex' }
codex --version
```

## 1. Instalación guiada

Usa esta opción para el ensayo de **Reanudar en otro equipo** en los tres sistemas. Descarga y comprueba el ejecutable firmado de Vitral Host, instala los componentes que necesita y ejecuta `vitral-host setup` para preparar el equipo y el colector de Sesiones. El instalador elige la versión de 64 bits adecuada para el procesador. El asistente distingue dos aprobaciones. Para el **colector**, abre en el mismo equipo el enlace que imprime la terminal si el navegador no se abre solo. Autoriza allí el acceso del colector. Este paso no usa un código. Para la **máquina**, abre la página de conexión que indique Vitral Host e introduce el código que aparece en la terminal. Usa tu cuenta DEV en las dos páginas. Si se acaba el tiempo de aprobación del colector, sigue el comando de reintento que muestra la terminal.

Cuando aparezca `Sessions to upload [new / last / all / folders] (new)`, pulsa **Enter** para enviar solo conversaciones nuevas. Haz la prueba con contenido que puedas compartir en DEV. Las conversaciones seleccionadas se suben con su contenido completo. Si eliges **all**, lee el aviso y confirma solo si revisaste que tus conversaciones anteriores no contienen contraseñas, claves ni otros datos que no debas subir.

### Linux

Necesitas una sesión de usuario con systemd, Bash, `curl`, `tar`, `sha256sum` y un navegador. Comprueba que `systemctl --user status` muestra el gestor de tu usuario.

### macOS

Necesitas un Mac Intel o Apple Silicon, una sesión gráfica iniciada, Terminal y un navegador. Usa Terminal en modo nativo. Los comandos de abajo usan Bash y las herramientas del sistema. El instalador prepara sus propias dependencias.

### Comandos para Linux y macOS

Copia el bloque completo. La carpeta de descarga mantiene juntos los archivos de la versión oficial del asistente.

```bash
(
  set -e
  mkdir -p "$HOME/vitral-dev-instalador"
  cd "$HOME/vitral-dev-instalador"
  tag=host-agent-publish-v0.4.19
  base="https://raw.githubusercontent.com/vitral-ai/vitral-host-agent-releases/$tag"
  for archivo in setup.sh install.sh setup-dependencies.tsv verify-setup-tree.py; do
    curl -fsSLo "$archivo" "$base/$archivo"
  done
  bash setup.sh --tag "$tag" \
    --api https://api-dev.vitralai.com \
    --registry https://session-registry-dev.vitralai.com/session-registry/v1 \
    --discovery-url https://api-dev.vitralai.com/native-auth/v1/.well-known/oauth-authorization-server \
    --client-id vitral-session-collector-dev
)
```

El asistente debe mostrar `Verified OK` y `Verified and installed` antes de usar el ejecutable. Si falla la verificación, detente. Después de las dos aprobaciones, comprueba lo siguiente.

```bash
host="$HOME/.local/share/vitral/guided-setup/host-agent-publish-v0.4.19/vitral-host"
"$host" version
"$host" status
"$host" doctor
```

### Windows 11

Necesitas Windows 11 x64 o ARM64, una sesión de escritorio iniciada, Windows PowerShell, `curl.exe`, `tar.exe` y un navegador. En un equipo ARM64 el comprobador de firma usa la compatibilidad x64 de Windows. Abre PowerShell con tu usuario habitual. El permiso para ejecutar el instalador se aplica solo a la ventana de PowerShell que se abre para ese comando.

```powershell
$tag = 'host-agent-publish-v0.4.19'
$base = "https://raw.githubusercontent.com/vitral-ai/vitral-host-agent-releases/$tag"
$carpeta = Join-Path $HOME 'vitral-dev-instalador'
New-Item -ItemType Directory -Path $carpeta -Force | Out-Null
Set-Location $carpeta
foreach ($archivo in 'setup.ps1','install.ps1','setup-dependencies.tsv','verify-setup-tree.py') {
    curl.exe -fsSLo $archivo "$base/$archivo"
    if ($LASTEXITCODE -ne 0) { throw "Falló la descarga de $archivo" }
}
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1 -Tag $tag `
    -Api 'https://api-dev.vitralai.com' `
    -Registry 'https://session-registry-dev.vitralai.com/session-registry/v1' `
    -DiscoveryUrl 'https://api-dev.vitralai.com/native-auth/v1/.well-known/oauth-authorization-server' `
    -ClientId 'vitral-session-collector-dev'
if ($LASTEXITCODE -ne 0) { throw 'La instalación no terminó' }
$hostExe = Join-Path $env:LOCALAPPDATA "Vitral\guided-setup\$tag\vitral-host.exe"
& $hostExe version
& $hostExe status
& $hostExe doctor
```

El asistente debe mostrar `Verified OK` y `Verified and installed`. Si falla la comprobación, detente.

### Cómo saber que funcionó

- `version` muestra **0.4.19**. En `status`, tu equipo tiene un identificador `host_id` y aparecen `revoked=no` y `tunnel=running`.
- En la instalación guiada, `doctor` muestra `paired=true enabled=true running=true` para el colector. El servicio del colector se inicia con tu sesión de usuario. En Windows, el host y el colector se ven como tareas de tu usuario en el Programador de tareas.
- En la web de **DEV**, comprueba que tu equipo está conectado. Abre una terminal, ejecuta `echo vitral-dev-ok` y ciérrala. Inicia una conversación de prueba **nueva** en Claude Code o Codex en ese equipo. Búscala en **Sesiones** y ábrela. Si aún no aparece, comprueba el estado del colector y verifica que usaste la misma cuenta DEV en el navegador.

En Windows, abre una terminal nueva después de la instalación para cargar el perfil de PowerShell.

En Linux con systemd, la instalación configura el `PATH` de los servicios de usuario. Incluye `$HOME/.local/bin` y las rutas absolutas con las que instalaste Codex o Claude Code. Si **Reanudar** no ofrece tu equipo, ejecuta `vitral-host status` para comprobar qué agente falta.

Si vas a usar Codex en Windows, configura y aprueba el gancho **SessionStart** con el paso de Windows del apartado 2. En Linux y macOS el asistente intenta instalarlo. Si informa que falta, usa el ejecutable instalado del servicio, normalmente `${VITRAL_TUNNEL_HOME:-$HOME/.vitral-tunnel}/vitral-host`. Ejecuta `version --running` con ese binario y comprueba que `running_executable` muestra la misma ruta antes de ejecutar `install-session-hook codex` o `install-session-hook claude` con él. Abre una sesión nueva después de configurarlo.

[Instrucciones oficiales del asistente](https://github.com/vitral-ai/vitral-host-agent-releases/blob/host-agent-publish-v0.4.19/README.md)

## 2. Alternativa manual

Úsala si el asistente no está disponible. Si el asistente llegó a iniciar algún servicio, detén primero esa instalación con el apartado 4. Para el ensayo de reanudación, sigue el apartado 1, que vincula el perfil verificado del colector al host. Instala **Cosign v3** y comprueba que `cosign version` funciona desde la terminal. Para el colector manual, usa Python 3.13 o posterior. Para las sesiones persistentes en Linux o macOS, instala también `tmux` y comprueba `tmux -V`. En Windows mantén abierta tu sesión de escritorio. [Instalación de Cosign](https://docs.sigstore.dev/cosign/system_config/installation/)

### Linux y macOS

El instalador oficial comprueba con Cosign quién firmó el manifiesto de la versión exacta y luego compara el SHA-256 del ejecutable para tu equipo. Si cualquiera de las dos comprobaciones falla, detente. El comando `install` registra el host con DEV. Abre la dirección que indique, inicia sesión con tu cuenta DEV y aprueba el código que aparece.

```bash
tag=host-agent-publish-v0.4.19
curl -fsSLo install.sh "https://raw.githubusercontent.com/vitral-ai/vitral-host-agent-releases/$tag/install.sh" &&
  bash install.sh --tag "$tag" &&
  "$HOME/.local/bin/vitral-host" version &&
  VITRAL_API=https://api-dev.vitralai.com "$HOME/.local/bin/vitral-host" install
host="${VITRAL_TUNNEL_HOME:-$HOME/.vitral-tunnel}/vitral-host"
"$host" status
"$host" install-session-hook codex
"$host" install-session-hook claude
```

Ejecuta los dos comandos de gancho con el mismo usuario local que ejecutará Codex y Claude Code. Para Codex debe aparecer `Installed the trusted Vitral Codex SessionStart hook.`. Si ya usas `CODEX_HOME`, conserva ese mismo perfil al instalar el gancho y al iniciar Codex.

Prepara el colector en una carpeta propia. Este bloque usa el código publicado de CSL 0.5.24 y comprueba su SHA-256 antes de extraerlo.

```bash
(
  set -e
  umask 077
  carpeta="$HOME/vitral-dev-manual"
  mkdir -p "$carpeta/csl" "$carpeta/collector"
  cd "$carpeta"
  curl -fsSLo csl.tar.gz https://codeload.github.com/vitral-ai/context-session-librarian/tar.gz/1039bc4445d5a2c28447bda9e1602635f6ce11bb
  printf '%s  %s\n' 1ebf2d6b46929dd166025e779e53c22859d52527e64aca7a5075470e15206451 csl.tar.gz |
    shasum -a 256 -c -
  tar -xzf csl.tar.gz --strip-components=1 -C csl
)
```

En Linux, si `shasum` no está disponible, sustituye `shasum -a 256 -c -` por `sha256sum -c -`. Luego inicia sesión en el navegador con la misma cuenta DEV. Mantén abierta esta terminal para que el colector funcione. Puedes detenerlo con **Ctrl+C**.

```bash
carpeta="$HOME/vitral-dev-manual"
python3 "$carpeta/csl/csl_sync.py" sync --home "$carpeta/collector" configure --selection new &&
python3 "$carpeta/csl/csl_sync.py" sync --home "$carpeta/collector" sign-in \
  --endpoint https://session-registry-dev.vitralai.com/session-registry/v1 \
  --discovery-url https://api-dev.vitralai.com/native-auth/v1/.well-known/oauth-authorization-server \
  --client-id vitral-session-collector-dev &&
python3 "$carpeta/csl/csl_sync.py" sync --home "$carpeta/collector" register-device &&
python3 "$carpeta/csl/csl_sync.py" sync --home "$carpeta/collector" watch
```

### Windows 11

Para el ensayo de **Reanudar**, usa la instalación guiada en Windows. El procedimiento manual de Windows de abajo permite instalar el host y subir grabaciones. Ejecuta desde una carpeta de trabajo en PowerShell. El instalador hace las mismas dos comprobaciones de firma y SHA-256. `install` muestra el código del equipo para que lo apruebes con tu cuenta DEV.

```powershell
$tag = 'host-agent-publish-v0.4.19'
curl.exe -fsSLo install.ps1 "https://raw.githubusercontent.com/vitral-ai/vitral-host-agent-releases/$tag/install.ps1"
if ($LASTEXITCODE -ne 0) { throw 'Falló la descarga del instalador' }
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Tag $tag
if ($LASTEXITCODE -ne 0) { throw 'Falló la instalación verificada' }
$hostExe = Join-Path $env:LOCALAPPDATA 'Vitral\bin\vitral-host.exe'
& $hostExe version
$env:VITRAL_API = 'https://api-dev.vitralai.com'
& $hostExe install
& $hostExe status
```

#### Gancho SessionStart de Codex en Windows

Con el mismo usuario que ejecutará Codex, abre `%USERPROFILE%\.codex\hooks.json` o el archivo del `CODEX_HOME`
que ya uses. Integra este objeto en la lista `hooks.SessionStart` y conserva los ganchos existentes. Si el archivo es nuevo, copia el bloque completo. Sustituye la ruta de ejemplo por la ruta absoluta del **Host en ejecución** que muestra `& $hostExe version --running`, normalmente `%USERPROFILE%\.vitral-tunnel\vitral-host.exe`. Para Reanudar en esta versión, escribe la ruta con barras `/` y sin espacios, comillas ni el operador `&`.

```json
{
  "hooks": {
    "SessionStart": [
      {"hooks": [{"type": "command", "command": "C:/Users/tu-usuario/.vitral-tunnel/vitral-host.exe keeper-native-id codex", "timeout": 3, "statusMessage": "Vitral session link"}]}
    ]
  }
}
```

Abre una sesión nueva de Codex. En la revisión de ganchos, comprueba que **Vitral session link** llama a ese
ejecutable verificado y apruébalo. Si tu versión de Codex ofrece un proceso compartido, abre la sesión con
`& $hostExe run -- codex --no-daemon` desde PowerShell. Si vas a usar Claude Code, configura también su gancho
**SessionStart** con el procedimiento de la guía y usa la misma ruta absoluta con barras `/`, seguida de `keeper-native-id claude`. Comprueba con `& $hostExe keeper-list` que el agente en vivo
tiene `native_session_id`. [Guía de ganchos SessionStart](https://github.com/vitral-ai/vitral-host-agent-releases/blob/host-agent-publish-v0.4.19/docs/session-hooks.md)

Comprueba `python --version`. Usa este bloque para preparar el colector, iniciar sesión en DEV y dejarlo activo mientras la ventana permanezca abierta. Detén el colector con **Ctrl+C** cuando termines.

```powershell
$carpeta = Join-Path $HOME 'vitral-dev-manual'
$codigo = Join-Path $carpeta 'csl'
$estado = Join-Path $carpeta 'collector'
$archivo = Join-Path $carpeta 'csl.tar.gz'
New-Item -ItemType Directory -Path $codigo,$estado -Force | Out-Null
curl.exe -fsSLo $archivo 'https://codeload.github.com/vitral-ai/context-session-librarian/tar.gz/1039bc4445d5a2c28447bda9e1602635f6ce11bb'
if ($LASTEXITCODE -ne 0) { throw 'Falló la descarga del colector' }
$sha = (Get-FileHash -Algorithm SHA256 -LiteralPath $archivo).Hash
if ($sha -ine '1ebf2d6b46929dd166025e779e53c22859d52527e64aca7a5075470e15206451') {
    throw 'El SHA-256 del colector no coincide'
}
tar.exe -xzf $archivo --strip-components=1 -C $codigo
if ($LASTEXITCODE -ne 0) { throw 'Falló la extracción del colector' }
$csl = Join-Path $codigo 'csl_sync.py'
python $csl sync --home $estado configure --selection new
if ($LASTEXITCODE -ne 0) { throw 'Falló la selección de sesiones' }
python $csl sync --home $estado sign-in `
    --endpoint 'https://session-registry-dev.vitralai.com/session-registry/v1' `
    --discovery-url 'https://api-dev.vitralai.com/native-auth/v1/.well-known/oauth-authorization-server' `
    --client-id 'vitral-session-collector-dev'
if ($LASTEXITCODE -ne 0) { throw 'Falló el inicio de sesión' }
python $csl sync --home $estado register-device
if ($LASTEXITCODE -ne 0) { throw 'Falló el registro del colector' }
python $csl sync --home $estado watch
```

Para comprobar el colector manual, ejecuta desde otra terminal la misma invocación de Python con `status` en lugar de `watch` y confirma que la conversación nueva aparece en **Sesiones** de DEV. [Publicación de CSL 0.5.24](https://github.com/vitral-ai/context-session-librarian/releases/tag/v0.5.24)

## 3. Reanudar en otro equipo

1. Instala y verifica Vitral Host **0.4.19** y el colector **CSL 0.5.24** en el origen y el destino. Comprueba
   que ambos equipos están conectados en **DEV** con la misma cuenta. Antes de empezar, confirma con quien
   coordina el ensayo que **Reanudar en otro equipo** está habilitado para esos equipos.
2. En la terminal del equipo de origen, inicia una conversación nueva en Codex o Claude Code. Envía un mensaje
   de prueba y espera la respuesta. Comprueba que la sesión aparece en **Sesiones** y que su agente en vivo
   tiene un `native_session_id`. Sal del agente normalmente y espera a que la grabación figure como **Completa**.
3. Abre la grabación en **Sesiones** y pulsa **Reanudar**. Selecciona el otro equipo por su nombre. Si el destino
   no aparece, comprueba que ambos equipos siguen conectados, que el colector y el agente funcionan allí
   y que ambos pertenecen a tu cuenta DEV. Deja el intento pendiente si Vitral indica que está verificando
   la reanudación y usa **Comprobar estado** para seguirlo.
4. Si se ofrece una terminal para confirmar la reanudación, ábrela y envía un mensaje cuando lo pida Vitral.
   Cuando aparezca **Abrir en vivo**, abre la conversación en el destino. Comprueba que conserva el intercambio
   anterior y responde a un mensaje nuevo. Si el ensayo incluye archivos del espacio de trabajo, comprueba la
   copia restaurada antes de dar por terminada la prueba.
5. Para la vuelta, termina el agente en el destino y espera a que la grabación vuelva a estar completa. Usa
   **Sesiones → Reanudar** y elige el equipo anterior. Haz la prueba con Codex y con Claude Code en
   conversaciones separadas.


### Activar la copia de archivos en Vitral Host 0.4.19

En cada equipo independiente del ensayo, entra con la misma cuenta local que instaló Vitral. Termina los agentes abiertos antes de reiniciar el Host. Elige **un** bloque según el sistema del equipo. El bloque activa `VITRAL_WORKSPACE_COLLECTOR=1` para el servicio de ese usuario. Usa solo equipos de prueba inscritos en DEV y una carpeta de trabajo de prueba.

#### Linux con systemd de usuario

```bash
(
  set -eu
  state="$HOME/.vitral-tunnel"
  test "$(cat "$state/api_url")" = https://api-dev.vitralai.com
  unit=vitral-host.service
  host="$state/vitral-host"
  verificar_host() {
    systemctl --user is-active --quiet "$unit" &&
      pid=$(systemctl --user show -p MainPID --value "$unit") &&
      test "$(readlink -f "/proc/$pid/exe")" = "$(realpath -e "$host")" &&
      python3 - "$pid" "$state" <<'PYTHON'
import os
import sys

pid, state = sys.argv[1:]
with open(f"/proc/{pid}/environ", "rb") as stream:
    env = stream.read().split(b"\0")
if [item for item in env if item.startswith(b"VITRAL_TUNNEL_HOME=")] != [b"VITRAL_TUNNEL_HOME=" + os.fsencode(state)]:
    sys.exit("El servicio activo usa otro directorio de estado.")
apis = [item.removeprefix(b"VITRAL_API=") for item in env if item.startswith(b"VITRAL_API=")]
if any(api and api.rstrip(b"/") != b"https://api-dev.vitralai.com" for api in apis):
    sys.exit("El Host activo usa una API distinta de DEV.")
PYTHON
  }
  verificar_host
  config="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/vitral-host.service.d"
  mkdir -p "$config"
  cat > "$config/99-vitral-workspace-collector.conf" <<'UNIT'
[Service]
Environment=VITRAL_WORKSPACE_COLLECTOR=1
UnsetEnvironment=VITRAL_API
ExecStartPre=/usr/bin/python3 -c 'import os,pathlib,sys; p=pathlib.Path(sys.argv[1]); sys.exit(0 if os.getenv("VITRAL_TUNNEL_HOME")==str(p) and (not os.getenv("VITRAL_API") or os.environ["VITRAL_API"].rstrip("/")=="https://api-dev.vitralai.com") and (p/"api_url").read_text().strip()=="https://api-dev.vitralai.com" else 1)' "%h/.vitral-tunnel"
UNIT
  systemctl --user daemon-reload
  systemctl --user restart "$unit"
  verificar_host
  grep -zFxq VITRAL_WORKSPACE_COLLECTOR=1 "/proc/$pid/environ"
  printf 'Copia de archivos activada en el Host DEV\n'
)
```

#### macOS con el LaunchAgent del usuario

```bash
(
  set -eu
  domain="gui/$(id -u)"
  label=ai.vitral.host
  plist="$HOME/Library/LaunchAgents/$label.plist"
  state="$HOME/.vitral-tunnel"
  host="$state/vitral-host"
  test "$(cat "$state/api_url")" = https://api-dev.vitralai.com
  launchctl print "$domain/$label" >/dev/null 2>&1 || domain="user/$(id -u)"
  api_dev_o_vacia() {
    case "$1" in ''|https://api-dev.vitralai.com|https://api-dev.vitralai.com/) return 0 ;; *) return 1 ;; esac
  }
  verificar_host() {
    api_dev_o_vacia "$(/usr/libexec/PlistBuddy -c 'Print :EnvironmentVariables:VITRAL_API' "$plist" 2>/dev/null || true)" &&
      api_dev_o_vacia "$(launchctl getenv VITRAL_API || true)" &&
      test "$(/usr/libexec/PlistBuddy -c 'Print :ProgramArguments:0' "$plist")" = "$host" &&
      test "$(/usr/libexec/PlistBuddy -c 'Print :EnvironmentVariables:VITRAL_TUNNEL_HOME' "$plist")" = "$state" &&
      loaded=$(launchctl print "$domain/$label" | sed 's/^[[:space:]]*//') &&
      grep -Fxq "path = $plist" <<<"$loaded" &&
      grep -Fxq "program = $host" <<<"$loaded" &&
      grep -Fxq "VITRAL_TUNNEL_HOME => $state" <<<"$loaded" &&
      ! (grep -E '^VITRAL_API =>' <<<"$loaded" | grep -qvE '^VITRAL_API =>( https://api-dev\.vitralai\.com/*)?[[:space:]]*$')
  }
  verificar_host
  cp -p -n "$plist" "$plist.pre-workspace"
  key=EnvironmentVariables:VITRAL_WORKSPACE_COLLECTOR
  /usr/libexec/PlistBuddy -c "Set :$key 1" "$plist" 2>/dev/null ||
    /usr/libexec/PlistBuddy -c "Add :$key string 1" "$plist"
  /usr/libexec/PlistBuddy -c 'Set :EnvironmentVariables:VITRAL_API https://api-dev.vitralai.com' "$plist" 2>/dev/null ||
    /usr/libexec/PlistBuddy -c 'Add :EnvironmentVariables:VITRAL_API string https://api-dev.vitralai.com' "$plist"
  plutil -lint "$plist"
  launchctl bootout "$domain/$label"
  launchctl bootstrap "$domain" "$plist"
  verificar_host
  grep -Fx 'VITRAL_WORKSPACE_COLLECTOR => 1' <<<"$loaded"
)
```

#### Windows 11 con la tarea del usuario

Usa este bloque en una cuenta local nueva para el ensayo, sin una configuración anterior de `VITRAL_API`. Comprueba que la tarea actual es la que instaló Vitral en esa cuenta.

```powershell
& {
    $ErrorActionPreference = 'Stop'
    $estado = Join-Path $env:USERPROFILE '.vitral-tunnel'
    $bin = Join-Path $estado 'vitral-host.exe'
    if ((Get-Content -Raw (Join-Path $estado 'api_url')).Trim() -ne 'https://api-dev.vitralai.com') {
        throw 'Este Host debe estar inscrito en DEV.'
    }
    if ([Environment]::GetEnvironmentVariable('VITRAL_API', 'Process') -or
        [Environment]::GetEnvironmentVariable('VITRAL_API', 'User') -or
        [Environment]::GetEnvironmentVariable('VITRAL_API', 'Machine')) {
        throw 'Usa una cuenta de ensayo sin una configuración de VITRAL_API.'
    }
    $argumentos = 'service-run --state "' + $estado + '"'
    $tareas = @(Get-ScheduledTask -TaskPath '\' -TaskName 'Vitral Host *' | Where-Object {
        @($_.Actions).Count -eq 1 -and $_.Actions[0].Execute -eq $bin -and
        $_.Actions[0].Arguments -ceq $argumentos -and $_.State -eq 'Running'
    })
    if ($tareas.Count -ne 1) { throw 'No se encontró una sola tarea activa de esta instalación.' }
    $tarea = $tareas[0]
    $script = @'
$ErrorActionPreference = 'Stop'
$estado = '{1}'
if ($env:VITRAL_API -or (Get-Content -Raw (Join-Path $estado 'api_url')).Trim() -ne 'https://api-dev.vitralai.com') {{ exit 5 }}
$env:VITRAL_WORKSPACE_COLLECTOR = '1'
& '{0}' service-run --state $estado
exit $LASTEXITCODE
'@ -f $bin.Replace("'", "''"), $estado.Replace("'", "''")
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($script))
    $accion = New-ScheduledTaskAction -Execute "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -WorkingDirectory $estado `
        -Argument "-NoProfile -NonInteractive -EncodedCommand $encoded"
    Stop-ScheduledTask -InputObject $tarea
    Set-ScheduledTask -TaskName $tarea.TaskName -TaskPath $tarea.TaskPath -Action $accion | Out-Null
    Start-ScheduledTask -TaskName $tarea.TaskName -TaskPath $tarea.TaskPath
    $guardada = Get-ScheduledTask -TaskName $tarea.TaskName -TaskPath $tarea.TaskPath
    if ($guardada.Actions.Arguments -cne $accion.Arguments) { throw 'La tarea no guardó el ajuste.' }
    $estadoPrevio = $env:VITRAL_TUNNEL_HOME
    try {
        $env:VITRAL_TUNNEL_HOME = $estado
        $version = @(& $bin version --running)
        if ($LASTEXITCODE -ne 0) { throw 'Comprueba la versión cuando el Host se conecte.' }
        $ejecutable = @($version | Where-Object { $_ -like 'running_executable=*' })
        if ($ejecutable.Count -ne 1 -or
            ($ejecutable[0].Substring('running_executable='.Length) | ConvertFrom-Json) -ne $bin) {
            throw 'Comprueba el ejecutable al conectarse el Host antes de la prueba.'
        }
        $version
    } finally {
        $env:VITRAL_TUNNEL_HOME = $estadoPrevio
    }
}
```

Los bloques también comprueban la API al arrancar. Si el Host deja de iniciar después de otro cambio en su servicio o su inscripción, revisa la configuración de DEV antes de repetir el ensayo.

En Windows, si el Host aún está iniciándose al mostrar la versión, vuelve a consultar `version --running` cuando el equipo se conecte. Antes de reinstalar el Host en Windows, ejecuta `& $hostExe stop` para detener la tarea modificada.

Antes de probar la transferencia, abre una conversación nueva en una carpeta de prueba con un archivo pequeño. Comprueba en **Sesiones → Detalles** que el espacio de trabajo se guardó. En el equipo de destino, verifica el archivo restaurado antes de enviar el siguiente mensaje.

## 4. Retirar Vitral al terminar

Primero cierra las terminales de prueba. Aplica estos pasos solo a los servicios y archivos que instalaste para esta prueba. Si quieres retirar también la autorización en DEV, localiza **tu** equipo por el identificador de `status` y revoca ese equipo en la web de DEV. Retirar la instalación local no borra las conversaciones que ya aparecen en Sesiones.

### Linux

Usa la variable `host` del método con el que instalaste. Si abriste una terminal nueva, vuelve a definirla con la ruta de ese apartado.

```bash
"$host" stop
"$host" uninstall
systemctl --user disable --now vitral-host.service
rm -f "$HOME/.config/systemd/user/vitral-host.service"
```

Si usaste el asistente, retira también el servicio del colector.

```bash
systemctl --user disable --now csl-sync.service
rm -f "${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/csl-sync.service"
```

Al final, ejecuta `systemctl --user daemon-reload`.

### macOS

Usa la variable `host` de tu instalación. Ejecuta desde la misma cuenta gráfica.

```bash
"$host" stop
"$host" uninstall
rm -f "$HOME/Library/LaunchAgents/ai.vitral.host.plist"
```

Si usaste el asistente, retira también el servicio del colector. Si el primer comando indica que el servicio ya no está cargado, puedes quitar el archivo.

```bash
launchctl bootout "gui/$(id -u)/ai.vitral.csl"
rm -f "$HOME/Library/LaunchAgents/ai.vitral.csl.plist"
```

### Windows 11

Usa `$hostExe` de tu instalación.

```powershell
& $hostExe stop
& $hostExe uninstall
$estadoHost = Join-Path $env:USERPROFILE '.vitral-tunnel'
$accionHost = 'service-run --state "' + $estadoHost + '"'
Get-ScheduledTask -TaskPath '\' -TaskName 'Vitral Host *' -ErrorAction SilentlyContinue |
    Where-Object { $_.Actions.Arguments -eq $accionHost } |
    Unregister-ScheduledTask -Confirm:$false
```

**Solo si usaste el asistente** y esa tarea corresponde a esta instalación, quita también la tarea del colector.

```powershell
Stop-ScheduledTask -TaskPath '\' -TaskName 'CSL Session Collector'
Unregister-ScheduledTask -TaskPath '\' -TaskName 'CSL Session Collector' -Confirm:$false
```

### Cerrar sesión del colector y quitar los archivos

- **Manual.** Detén `watch` con **Ctrl+C**. Ejecuta la invocación de Python que usaste para `watch`, sustituyendo `watch` por `sign-out`.
- **Guiada.** Después de quitar el servicio o la tarea, elimina la carpeta `guided-setup` de esta prueba para retirar el colector y su estado local. Está en `~/.local/share/vitral/` en Linux y macOS, y en `%LOCALAPPDATA%\Vitral\` en Windows.
- Si esta instalación era nueva y quieres quitar todo lo instalado para la prueba, borra también tu carpeta `.vitral-tunnel` desde el explorador de archivos. Elimina `vitral-dev-instalador` si la creaste. Para la instalación manual, elimina `vitral-dev-manual` y el ejecutable descargado. Su ruta es `~/.local/bin/vitral-host` en Linux y macOS, o `%LOCALAPPDATA%\Vitral\bin\vitral-host.exe` en Windows. Conserva tus carpetas de Claude Code y Codex.
