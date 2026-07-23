param(
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$Repo = Split-Path -Parent $PSScriptRoot
$Stage = Join-Path $Repo "release\IA_Local_DOS_Portable"
$AppStage = Join-Path $Stage "app"
$Zip = Join-Path $Repo "release\IA_Local_DOS_Portable_Windows.zip"
$Commit = (git -C $Repo rev-parse HEAD).Trim()
$PythonHome = (& $Python -c "import sys; print(sys.base_prefix)").Trim()
$TclSource = Join-Path $PythonHome "tcl"
$TclWork = Join-Path $Repo ".portable-tcl"

# Algunas instalaciones de Python para Windows traen un init.tcl con una
# validación exacta que impide a PyInstaller detectar Tcl/Tk. Se crea una copia
# temporal compatible; nunca se modifica la instalación de Python.
if (Test-Path $TclWork) { Remove-Item -Recurse -Force -LiteralPath $TclWork }
New-Item -ItemType Directory -Force -Path $TclWork | Out-Null
Copy-Item -Recurse (Join-Path $TclSource "tcl8.6") $TclWork
Copy-Item -Recurse (Join-Path $TclSource "tk8.6") $TclWork
$InitTcl = Join-Path $TclWork "tcl8.6\init.tcl"
$InitContent = [System.IO.File]::ReadAllText($InitTcl)
$InitContent = $InitContent -replace 'package require -exact Tcl [0-9.]+', 'package require Tcl 8.6'
[System.IO.File]::WriteAllText(
    $InitTcl,
    $InitContent,
    [System.Text.UTF8Encoding]::new($false)
)
$env:TCL_LIBRARY = Join-Path $TclWork "tcl8.6"
$env:TK_LIBRARY = Join-Path $TclWork "tk8.6"

& $Python -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name IA_Local_DOS `
    --collect-data certifi `
    --hidden-import sqlite3 `
    --hidden-import subprocess `
    --hidden-import queue `
    --hidden-import threading `
    --hidden-import datetime `
    --hidden-import typing `
    --hidden-import tkinter.simpledialog `
    --hidden-import tkinter.ttk `
    (Join-Path $Repo "portable_launcher.py")

if (Test-Path $Stage) { Remove-Item -Recurse -Force -LiteralPath $Stage }
if (Test-Path $Zip) { Remove-Item -Force -LiteralPath $Zip }
New-Item -ItemType Directory -Force -Path $AppStage | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $Stage "userdata") | Out-Null

Copy-Item (Join-Path $Repo "dist\IA_Local_DOS.exe") $Stage
Copy-Item (Join-Path $Repo "launcher.json") $Stage
Copy-Item (Join-Path $Repo "_run_modular.py") $AppStage
Copy-Item (Join-Path $Repo "config.json") $AppStage
Copy-Item (Join-Path $Repo "README.md") $AppStage
Copy-Item (Join-Path $Repo "AGENTS.md") $AppStage
Copy-Item -Recurse (Join-Path $Repo "ia_local_dos") $AppStage

@{ commit = $Commit } | ConvertTo-Json | Set-Content `
    -Encoding UTF8 (Join-Path $AppStage ".portable-version.json")

@"
IA LOCAL DOS - PORTABLE PARA WINDOWS

1. Descomprime el ZIP completo.
2. Abre IA_Local_DOS.exe.
3. En el primer inicio pega la OPENAI_API_KEY cuando la aplicación la solicite.

No muevas solamente el EXE: conserva juntas las carpetas app y userdata.
Las conversaciones y claves quedan en userdata y no se borran al actualizar.

Las actualizaciones se descargan desde el repositorio público y no necesitan
cuenta ni token de GitHub.
"@ | Set-Content -Encoding UTF8 (Join-Path $Stage "LEEME.txt")

Compress-Archive -Path (Join-Path $Stage "*") -DestinationPath $Zip -CompressionLevel Optimal
Write-Host "Portable creado: $Zip"
