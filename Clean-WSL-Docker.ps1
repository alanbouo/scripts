<#  Clean-WSL-Docker.ps1
    Nettoyage espace disque : Docker + WSL VHDX compaction
    Usage:
      - par défaut : demande confirmation pour la purge Docker
      - ajoutez -Force pour tout faire sans confirmation
      - ajoutez -SkipDockerPrune pour sauter la purge Docker
#>

[CmdletBinding()]
param(
  [switch]$Force,
  [switch]$SkipDockerPrune
)

# --- Sécurité : exécution en admin obligatoire
$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltinRole]::Administrator)) {
  Write-Error "Exécutez ce script en **Administrateur**."
  exit 1
}

$log = Join-Path $env:TEMP ("clean_wsl_docker_{0:yyyyMMdd_HHmmss}.log" -f (Get-Date))
"=== Clean start: $(Get-Date) ===" | Tee-Object -FilePath $log

function Write-Log($msg) { $msg | Tee-Object -FilePath $log -Append }

function Get-ReadableSize([long]$bytes) {
  $units = "o","Ko","Mo","Go","To"
  $i = 0; while ($bytes -ge 1024 -and $i -lt $units.Length-1) { $bytes = [math]::Round($bytes/1024,2); $i++ }
  return "$bytes $($units[$i])"
}

function Compact-VHDX([string]$Path) {
  if (-not (Test-Path $Path)) { Write-Log "VHDX introuvable: $Path"; return }
  $before = (Get-Item $Path).Length
  Write-Log "Compactage: $Path  (taille avant: $(Get-ReadableSize $before))"

  $script = @"
select vdisk file="$Path"
attach vdisk readonly
compact vdisk
detach vdisk
exit
"@

  $dp = Join-Path $env:TEMP ("compact_{0}.txt" -f ([IO.Path]::GetFileNameWithoutExtension($Path)))
  $script | Set-Content -Path $dp -Encoding ASCII
  $null = diskpart /s $dp

  Start-Sleep -Seconds 1
  $after = (Get-Item $Path).Length
  $freed = $before - $after
  Write-Log (" -> après: {0}, libéré: {1}" -f (Get-ReadableSize $after), (Get-ReadableSize $freed))
}

# ---------- 1) Purge Docker (optionnelle)
if (-not $SkipDockerPrune) {
  $docker = Get-Command docker -ErrorAction SilentlyContinue
  if ($null -eq $docker) {
    Write-Log "Docker CLI non trouvé, skip purge."
  } else {
    if ($Force -or (Read-Host "Purger Docker (docker system prune -a --volumes) ? [o/N]" ) -match '^(o|O|y|Y)$') {
      Write-Log "Docker prune en cours..."
      docker system prune -a --volumes --force | Tee-Object -FilePath $log -Append
    } else {
      Write-Log "Purge Docker annulée par l'utilisateur."
    }
  }
}

# ---------- 2) Éteindre WSL
Write-Log "Arrêt WSL..."
wsl --shutdown 2>&1 | Tee-Object -FilePath $log -Append

# ---------- 3) Chemins VHDX des distros WSL (registre HKCU\...\Lxss)
$wslVhdx = @()
$lxss = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Lxss'
if (Test-Path $lxss) {
  $wslVhdx = Get-ChildItem $lxss | ForEach-Object {
    try {
      $bp = (Get-ItemProperty $_.PsPath).BasePath
      if ($bp) { Join-Path $bp 'ext4.vhdx' }
    } catch { $null }
  } | Where-Object { $_ -and (Test-Path $_) }
}

# ---------- 4) Chemins VHDX de Docker Desktop (tentes connues)
$dockerCandidates = @(
  "$env:LOCALAPPDATA\Docker\wsl\data\ext4.vhdx",
  "$env:LOCALAPPDATA\Docker\wsl\main\ext4.vhdx"
) | Where-Object { Test-Path $_ }

# ---------- 5) Compactage
foreach ($v in ($wslVhdx | Select-Object -Unique)) { Compact-VHDX $v }
foreach ($d in ($dockerCandidates | Select-Object -Unique)) { Compact-VHDX $d }

Write-Log "=== Fin: $(Get-Date) ==="
Write-Host "`nJournal: $log"