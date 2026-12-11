param(
    [Parameter(Mandatory = $true)]
    [string]$Ffmpeg,

    [Parameter(Mandatory = $true)]
    [string]$InputDir,

    [Parameter(Mandatory = $true)]
    [string]$NewVideoFps,

    [Parameter(Mandatory = $true)]
    [string]$OutputDir
)

$InputDir = (Resolve-Path -LiteralPath $InputDir).Path

New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null

Get-ChildItem -LiteralPath $InputDir -File | ForEach-Object {
    $outputFile = Join-Path $OutputDir "cap_$($_.Name).mp4"
    & $Ffmpeg -y -i $_.FullName -filter:v "fps=$NewVideoFps" $outputFile
}