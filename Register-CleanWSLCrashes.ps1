<#
  Register-CleanWSLCrashes.ps1
  Enregistre une tâche planifiée Windows qui vide le dossier wsl-crashes via WSL.
  Nécessite des droits administrateur.
#>

$taskName   = "CleanWSLCrashes"
$scriptPath = "/mnt/c/Users/Utilisateur/albou/scripts/clean-wsl-crashes.sh"

$action  = New-ScheduledTaskAction `
    -Execute "wsl.exe" `
    -Argument "bash $scriptPath"

# Tous les soirs à 23:00
$trigger = New-ScheduledTaskTrigger -Daily -At "23:00"

$settings = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 5) `
    -StartWhenAvailable `
    -RunOnlyIfNetworkAvailable:$false

Register-ScheduledTask `
    -TaskName   $taskName `
    -Action     $action `
    -Trigger    $trigger `
    -Settings   $settings `
    -RunLevel   Highest `
    -Force

Write-Host "Tache '$taskName' enregistree." -ForegroundColor Green
Write-Host "Pour la lancer manuellement : Start-ScheduledTask -TaskName '$taskName'"
