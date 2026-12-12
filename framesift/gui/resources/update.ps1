# Run from the private staging directory. Never replace the parent folder or user files.
$ErrorActionPreference = 'Stop'
$stage = $env:FRAMESIFT_STAGE
$target = $env:FRAMESIFT_TARGET
if ((Split-Path -Leaf $stage) -notlike '.framesift-update-*' -or
    (Split-Path -Parent $stage) -ne (Split-Path -Parent $target)) { throw 'Invalid staging folder.' }
$source = Join-Path $stage 'Framesift'
$backup = Join-Path $stage 'previous'
$files = @('framesift-gui.exe', 'framesift.exe', '_internal')
$old = @()
$new = @()
try {
    $app = Get-Process -Id $env:FRAMESIFT_PID -ErrorAction SilentlyContinue
    if ($app -and !$app.WaitForExit(60000)) { throw 'Framesift is still running.' }
    [void][IO.Directory]::CreateDirectory($backup)
    foreach ($name in $files) {
        Move-Item -LiteralPath (Join-Path $target $name) -Destination $backup
        $old += $name
    }
    foreach ($name in $files) {
        Move-Item -LiteralPath (Join-Path $source $name) -Destination $target
        $new += $name
    }
    Start-Process -FilePath (Join-Path $target 'framesift-gui.exe') -WorkingDirectory $target
} catch {
    foreach ($name in $new) {
        Move-Item -LiteralPath (Join-Path $target $name) -Destination $source
    }
    foreach ($name in $old) {
        Move-Item -LiteralPath (Join-Path $backup $name) -Destination $target
    }
    Start-Process -FilePath (Join-Path $target 'framesift-gui.exe') -WorkingDirectory $target -ArgumentList '--update-failed'
}
Set-Location -LiteralPath $target
Remove-Item -LiteralPath $stage -Recurse -Force
