# Build the single native zero-console Windows launcher in the repository root using built-in .NET csc.exe
$ErrorActionPreference = "Stop"
$Root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$Source = Join-Path $PSScriptRoot "PCBWorkbenchLauncher.cs"
$Output = Join-Path $Root "PCB压合工作台.exe"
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
