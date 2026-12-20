param(
    [string]$HostAddress = "127.0.0.1",
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$EnvFile = Join-Path $RepoRoot ".env"
if ($env:AGUILA_ENV -ne "production" -and (Test-Path $EnvFile)) {
    foreach ($line in Get-Content $EnvFile -Encoding UTF8) {
        $trimmed = $line.Trim()
        if (-not $trimmed -or $trimmed.StartsWith("#")) { continue }
        $idx = $trimmed.IndexOf("=")
        if ($idx -lt 1) { continue }
        $key = $trimmed.Substring(0, $idx).Trim()
        $val = $trimmed.Substring($idx + 1).Trim()
        if ($val.Length -ge 2 -and (($val.StartsWith('"') -and $val.EndsWith('"')) -or ($val.StartsWith("'") -and $val.EndsWith("'")))) {
            $val = $val.Substring(1, $val.Length - 2)
        }
        if (-not (Test-Path "Env:$key") -or [string]::IsNullOrEmpty((Get-Item "Env:$key").Value)) {
            Set-Item -Path "Env:$key" -Value $val
        }
    }
}

if (-not $env:AGUILA_ENV -and $HostAddress -eq "127.0.0.1") { $env:AGUILA_ENV = "development" }

$VenvUvicorn = Join-Path $RepoRoot ".venv\Scripts\uvicorn.exe"
if (-not (Test-Path $VenvUvicorn)) {
    Write-Error "No se encontró .venv\Scripts\uvicorn.exe. Crea el entorno virtual e instala requirements-core.txt."
}

New-Item -ItemType Directory -Force -Path "data\evidence" | Out-Null

Write-Host "Levantando Águila 2.0 API Core en http://${HostAddress}:${Port}..."
& $VenvUvicorn "aguila.backend.app:create_app" --factory --host $HostAddress --port $Port
