#!/bin/bash

set -euo pipefail

if [[ $# -ne 5 ]]; then
    echo "Usage: $0 FFMPEG INPUT OUTPUT_DIR NAME MASKS_JSON" >&2
    exit 2
fi

ffmpeg_exe=$1
input_file=$2
output_dir=$3
name=$4
masks_json=$5

if ! command -v jq >/dev/null 2>&1; then
    echo "Error: jq is required to parse the masks JSON." >&2
    exit 1
fi

filter=$(
    jq -er --argjson masks "$masks_json" '
        if ($masks | type) != "array" then
            error("Masks JSON must be an array")
        else
            $masks[]
        end
        | select(.width > 0 and .height > 0)
        | if
            (.x | type) == "number" and (.x | floor) == .x and
            (.y | type) == "number" and (.y | floor) == .y and
            (.width | type) == "number" and (.width | floor) == .width and
            (.height | type) == "number" and (.height | floor) == .height and
            (.color | type) == "string" and
            (.color | test("^0x[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?$"))
          then
            "drawbox=x=\(.x):y=\(.y):w=\(.width):h=\(.height):color=\(.color):t=fill"
          else
            error("Each mask needs integer coordinates and a color in 0xRRGGBB or 0xRRGGBBAA format")
          end
    ' | paste -sd, -
)

if [[ -z "$filter" ]]; then
    echo "Error: no masks with positive width and height were provided." >&2
    exit 1
fi

output_file="${output_dir%/}/masked_${name}.mp4"

"$ffmpeg_exe" -y -i "$input_file" -vf "$filter" "$output_file"