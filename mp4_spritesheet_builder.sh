#!/usr/bin/env bash
set -e

# --- DEFAULTS ---
FPS=30
TARGET_WIDTH=340
QUALITY="65-85"
EXTRACT_AUDIO=true
KEEP_BACKUP=false
SCALE_FLAGS="lanczos"

# --- FUNCTIONS ---
usage() {
    echo "Usage: $0 -i <input.mp4> [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  -i FILE   Input video file (Required)"
    echo "  -w NUM    Frame width in pixels (Default: 340)"
    echo "  -r NUM    Framerate / FPS (Default: 30)"
    echo "  -q STR    pngquant quality range (Default: 65-85)"
    echo "  -x        Skip audio extraction"
    echo "  -k        Keep unoptimized backup PNG"
    echo "  -h        Show this help message"
    exit 1
}

human_size() {
    local bytes=$1
    if [[ $bytes -lt 1024 ]]; then
        echo "${bytes}B"
    elif [[ $bytes -lt 1048576 ]]; then
        awk "BEGIN { printf \"%.1fKB\", $bytes/1024 }"
    else
        awk "BEGIN { printf \"%.2fMB\", $bytes/1048576 }"
    fi
}

check_dependencies() {
    for cmd in ffmpeg ffprobe bc pngquant; do
        if ! command -v "$cmd" &> /dev/null; then
            echo "❌ Error: '$cmd' is not installed."
            exit 1
        fi
    done
}

# --- PARSE ARGS ---
while getopts "i:w:r:q:xkh" opt; do
    case ${opt} in
        i ) INPUT_FILE=$OPTARG ;;
        w ) TARGET_WIDTH=$OPTARG ;;
        r ) FPS=$OPTARG ;;
        q ) QUALITY=$OPTARG ;;
        x ) EXTRACT_AUDIO=false ;;
        k ) KEEP_BACKUP=true ;;
        h ) usage ;;
        * ) usage ;;
    esac
done

if [ -z "$INPUT_FILE" ]; then
    echo "❌ Error: No input file provided."
    usage
fi

if [ ! -f "$INPUT_FILE" ]; then
    echo "❌ Error: File '$INPUT_FILE' not found."
    exit 1
fi

check_dependencies

# --- SETUP VARIABLES ---
BASENAME=$(basename "$INPUT_FILE" .mp4)
AUDIO_OUT="${BASENAME}.ogg"
SHEET_OUT="${BASENAME}.png"
BACKUP_OUT="${BASENAME}.bak.png"

echo "--- Processing: $INPUT_FILE ---"

# --- GATHER DATA ---
DURATION=$(ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "$INPUT_FILE")
TOTAL_FRAMES=$(echo "$DURATION * $FPS" | bc | awk '{print int($1+0.9)}')
GRID_SIDE=$(echo "sqrt($TOTAL_FRAMES)" | bc | awk '{print int($1+1)}')
ESTIMATED_SHEET_SIZE=$(($GRID_SIDE * $TARGET_WIDTH))

echo "📊 Stats:"
echo "   - Time: $DURATION s"
echo "   - Frames: $TOTAL_FRAMES"
echo "   - Grid: $GRID_SIDE x $GRID_SIDE"
echo "   - Frame Width: ${TARGET_WIDTH}px"

# Hardware texture limit check
if [ "$ESTIMATED_SHEET_SIZE" -gt 16384 ]; then
    echo "⚠️  WARNING: Image would be ${ESTIMATED_SHEET_SIZE}px wide (exceeds typical hardware limits)."
    TARGET_WIDTH=$((16000 / $GRID_SIDE))
    echo "   -> Automatically reducing frame width to: ${TARGET_WIDTH}px"
fi

# --- AUDIO EXTRACTION ---
if $EXTRACT_AUDIO; then
    echo "🎵 Extracting Audio..."
    ffmpeg -y -v error -i "$INPUT_FILE" -vn -acodec libvorbis "$AUDIO_OUT"
else
    echo "🔇 Skipping Audio Extraction..."
fi

# --- GENERATE SPRITESHEET ---
echo "🖼️  Generating Spritesheet..."
ffmpeg -y -v error -i "$INPUT_FILE" \
    -vf "fps=$FPS,scale=${TARGET_WIDTH}:-1:flags=${SCALE_FLAGS},tile=${GRID_SIDE}x${GRID_SIDE}" \
    -compression_level 9 \
    -an "$SHEET_OUT"

# --- OPTIMIZE PNG ---
echo "🗜️  Optimizing with pngquant..."
BEFORE_SIZE=$(wc -c < "$SHEET_OUT" | tr -d ' ')

if $KEEP_BACKUP; then
    cp "$SHEET_OUT" "$BACKUP_OUT"
fi

# Run pngquant in-place overwrite
pngquant --quality="$QUALITY" --force --ext .png "$SHEET_OUT"

AFTER_SIZE=$(wc -c < "$SHEET_OUT" | tr -d ' ')
SAVED=$((BEFORE_SIZE - AFTER_SIZE))
PERCENT=$(awk "BEGIN { printf \"%.1f\", ($SAVED / $BEFORE_SIZE) * 100 }")

# --- FINAL REPORT ---
echo ""
echo "✅ Done!"
echo "------------------------------------------------"
echo "Output:"
echo " 🖼️  $SHEET_OUT"
echo "     Before: $(human_size "$BEFORE_SIZE")"
echo "     After : $(human_size "$AFTER_SIZE")"
echo "     Saved : $(human_size "$SAVED") (${PERCENT}%)"
if $EXTRACT_AUDIO; then
    echo " 🎵 $AUDIO_OUT"
fi
echo "------------------------------------------------"
echo "🤖 GODOT SETTINGS:"
echo " > Hframes: $GRID_SIDE"
echo " > Vframes: $GRID_SIDE"
echo "------------------------------------------------"