# Build the native zero-console Windows launcher under scripts/launcher/ using built-in .NET csc.exe
$ErrorActionPreference = "Stop"
$Source = Join-Path $PSScriptRoot "PCBWorkbenchLauncher.cs"
$Output = Join-Path $PSScriptRoot "PCBWorkbenchLauncher.exe"
$Csc = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"

if (-not (Test-Path $Csc)) {
    Write-Error "Built-in .NET Framework csc.exe not found at $Csc"
    exit 1
}

& $Csc /nologo /optimize+ /target:winexe /utf8output `
    /r:System.dll /r:System.Windows.Forms.dll `
    /out:"$Output" "$Source"

if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
Write-Host "Built native launcher: $Output"
