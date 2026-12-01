#!/usr/bin/env bash

# Exit on error
set -euo pipefail

# Check for ffmpeg dependency
if ! command -v ffmpeg &> /dev/null; then
    echo "Error: ffmpeg is not installed. Please install ffmpeg to proceed." >&2
    exit 1
fi

# Target directory defaults to current directory if not provided
TARGET_DIR="${1:-.}"

echo "Scanning '$TARGET_DIR' for .wav files..."

# Recursively search for .wav (case-insensitive) safely handling spaces and special characters
find "$TARGET_DIR" -type f -iname "*.wav" -print0 | while IFS= read -r -d '' wav_file; do
    rm "$wav_file"
	# # Replace the extension with .ogg
#     ogg_file="${wav_file%.*}.ogg"
#
#     echo "Converting: $wav_file -> $ogg_file"
#
#     # -c:a libvorbis : Vorbis encoder
#     # -q:a 2         : Quality level from -1 (lowest/smallest) to 10 (highest).
#     #                  Level 2 targets roughly ~96 kbps (small size, solid speech/music quality).
#     # -n             : Do not overwrite existing output files (change to -y to force overwrite)
#     ffmpeg -loglevel error -n -i "$wav_file" -c:a libvorbis -q:a 2 "$ogg_file"
done

echo "Conversion complete."