#!/bin/bash

ffmpeg=$1
input_dir=$2
output_dir=$3
width=$4
height=$5
color=$6

filter="scale=${width}:${height}:force_original_aspect_ratio=decrease,pad=${width}:${height}:(ow-iw)/2:(oh-ih)/2:${color}"

find "$input_dir" -maxdepth 1 -type f -print0 |
while IFS= read -r -d '' file; do
    output_file="$output_dir/$(basename "$file")"
    "$ffmpeg" -y -i "$file" -vf "$filter" "$output_file"
done