param(
    [Parameter(Mandatory = $true)]
    [string]$Ffmpeg,

    [Parameter(Mandatory = $true)]
    [string]$In,

    [Parameter(Mandatory = $true)]
    [string]$OutputDir,

    [Parameter(Mandatory = $true)]
    [string]$Name,

    [Parameter(Mandatory = $true)]
    [string]$MasksJson
)

try {
    $parsedMasks = ConvertFrom-Json -InputObject $MasksJson -ErrorAction Stop

    if ($parsedMasks -is [array]) {
        $maskCount = $parsedMasks.Count
    } else {
        $parsedMasks = @($parsedMasks)
        $maskCount = 1
    }

    $filters = @()

    for ($i = 0; $i -lt $maskCount; $i++) {
        $mask = $parsedMasks[$i]

        $x = [int]$mask.x
        $y = [int]$mask.y
        $width = [int]$mask.width
        $height = [int]$mask.height
        $color = [string]$mask.color

        if ($width -le 0 -or $height -le 0) {
            continue
        }

        $filters += (
            "drawbox=x={0}:y={1}:w={2}:h={3}:color={4}:t=fill" -f `
                $x, $y, $width, $height, $color
        )
    }

    if ($filters.Count -eq 0) {
        throw "No masks with positive width and height were provided."
    }

    $filter = $filters -join ","
    $outputFile = Join-Path $OutputDir "masked_$Name.mp4"

    & $Ffmpeg -y -i $In -vf $filter $outputFile

    if ($LASTEXITCODE -ne 0) {
        throw "FFmpeg exited with code $LASTEXITCODE."
    }
}
catch {
    Write-Error $_
    exit 1
}