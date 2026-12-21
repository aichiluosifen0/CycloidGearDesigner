$ErrorActionPreference = "Stop"

$projectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$desktop = [Environment]::GetFolderPath("Desktop")
$shortcutPath = Join-Path $desktop "CycloidGear Designer.lnk"
$target = Join-Path $projectDir "start.bat"
$icon = Join-Path $projectDir "assets\cycloid.ico"

if (-not (Test-Path $target)) {
    throw "Launcher not found: $target"
}
if (-not (Test-Path $icon)) {
    throw "Icon not found: $icon"
}

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $target
$shortcut.WorkingDirectory = $projectDir
$shortcut.IconLocation = "$icon,0"
$shortcut.Description = "RV Cycloidal Disc Design and Verification"
$shortcut.WindowStyle = 7
$shortcut.Save()

Write-Output $shortcutPath