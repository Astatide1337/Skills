# Run in a child so even an explicit exit returns here. Require a completion record.
$ErrorActionPreference = 'Stop'
$global:LASTEXITCODE = 1
& "$PSHOME\powershell.exe" -NoProfile -NonInteractive -ExecutionPolicy RemoteSigned -File "$PSScriptRoot\check.ps1"
$code = $LASTEXITCODE
Write-Output "AGENT-EXIT=$code"
exit $code
