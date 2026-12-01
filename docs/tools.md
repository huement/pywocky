# Pywocky tools

Every tool in this repo can be run two ways.

- **TUI.** From anywhere, after the package is installed, run `pywocky`. Pick the tool in the sidebar, fill in the form, and press Run. The form is the YAML file in `pywocky/tools/`. Pywocky turns those fields into the command below and runs it from the repository root. Progress shows in the console window.
- **Command line.** From the repository root, run the script directly. Add `--help` to any Python script for the full flag list. A checkbox in the TUI is a bare flag on the command line (`--gpu`, `--no-webp`). A field with no flag name is a positional argument.

Paths below are relative to the repository root.

```bash
pywocky
python3 file_mgmt/png2webp.py ./photos --quality 80
```

Keys live in `.env` at the repository root (see `env.example.txt`). Real environment variables win over that file.

| Tool | Section |
| --- | --- |
| [Replicate Image](#replicate-image) | Image |
| [Web & Image Optimizer](#web--image-optimizer) | Image |
| [Smart Thumbnailer](#smart-thumbnailer) | Image |
| [PNG to WebP](#png-to-webp) | Image |
| [WebP to PNG](#webp-to-png) | Image |
| [Pixel Art Converter](#pixel-art-converter) | Image |
| [S3 Img2WebP Upload](#s3-img2webp-upload) | Image |
| [Video Optimizer](#video-optimizer) | Video |
| [Retro & Visual FX](#retro--visual-fx) | Video |
| [AI Cartoonizer](#ai-cartoonizer) | Video |
| [Video Databend & Glitch](#video-databend--glitch) | Video |
| [Video Layer Compositor](#video-layer-compositor) | Video |
| [Video Looper](#video-looper) | Video |
| [CyberGif (pyGifr)](#cybergif-pygifr) | Video |
| [Video to GIF](#video-to-gif) | Video |
| [TTS Blendr](#tts-blendr) | Audio |
| [Batch Filename Cleaner](#batch-filename-cleaner) | Utilities |
| [Code Snapshot](#code-snapshot) | Utilities |
| [YouTube Downloader](#youtube-downloader) | General |

## Image processing

### Replicate Image

Generate an image from a text prompt, or edit an existing image with a prompt. The request goes to [Replicate](https://replicate.com). Set `REPLICATE_API_TOKEN` in `.env`.

The default model is `google/nano-banana`, which accepts a prompt alone or a prompt plus an image. `google/nano-banana-pro` is the higher-quality option and accepts `--resolution` (`1K`, `2K`, `4K`). `black-forest-labs/flux-schnell` is text-only and fast. `black-forest-labs/flux-kontext-pro` is for image edits. If the chosen model cannot take an image, or requires one and you left it out, the command stops before it spends credits.

Progress is printed on stderr. The saved file path is the only line on stdout, so a script can capture it. With no `--output`, the file lands in `out/replicate/`.

**TUI:** Image Processing → Replicate Image. Prompt is required. Leave Input Image empty to generate from text only.

```bash
python3 file_mgmt/replicate_image.py "a glass potion bottle on black"

python3 file_mgmt/replicate_image.py "paint this as a game icon" -i photo.png -o out/icon.png

python3 file_mgmt/replicate_image.py --prompt "a red cube" --model black-forest-labs/flux-schnell

img=$(python3 file_mgmt/replicate_image.py "a red apple on white")
```

| Flag | Meaning |
| --- | --- |
| prompt or `--prompt` | What to generate, or how to change the input image |
| `-i`, `--image` | Local image or URL. Repeat the flag to send more than one |
| `-o`, `--output` | Where to write the file |
| `-m`, `--model` | `owner/name` on Replicate. Default `google/nano-banana` |
| `--aspect-ratio` | Frame shape. Default `1:1`. Skipped when the model has no such input |
| `--format` | `png` (default), `jpg`, or `webp` |
| `--resolution` | `1K`, `2K`, or `4K` on models that accept it (Nano Banana Pro) |
| `--seed` | Repeat a result when the model accepts a seed |
| `--timeout` | Seconds to wait. Default 600 |
| `--dry-run` | Print the inputs and stop. No credits spent |

### Web & Image Optimizer

Compress a JPEG, PNG, or WebP in place, and write a `.webp` copy next to it. JPEG and WebP use the quality setting. PNG is optimized losslessly. This rewrites the original file.

**TUI:** Image Processing → Web & Image Optimizer.

```bash
python3 optimize_scripts/optimize_images.py ./photos
python3 optimize_scripts/optimize_images.py ./photos/shot.jpg --quality 70 --no-webp
```

| Flag | Meaning |
| --- | --- |
| path | Image file or folder. Required |
| `--quality` | 1–100. Default 80 |
| `--no-webp` | Skip the extra WebP file |

### Smart Thumbnailer

Center-crop an image, or a frame from a video, into a thumbnail that keeps its aspect ratio. A folder is processed as a batch. Video frames are taken at `--timecode` (default `00:00:01`).

**TUI:** Image Processing → Smart Thumbnailer & Video Grabber.

```bash
python3 optimize_scripts/thumbnails.py ./photos
python3 optimize_scripts/thumbnails.py clip.mp4 --youtube --timecode 00:00:04
python3 optimize_scripts/thumbnails.py shot.png --width 800 --height 450 --output-dir ./thumbs
```

| Flag | Meaning |
| --- | --- |
| path | Image, video, or folder. Required |
| `--width`, `--height` | Crop size in pixels. Default 500×500 |
| `--youtube` | Use 1280×720 instead of `--width` and `--height` |
| `--timecode` | Frame to grab from a video. Default `00:00:01` |
| `--output-dir` | Folder for the thumbnails. Optional |

### PNG to WebP

Convert every PNG in a folder to WebP. Originals stay put.

**TUI:** Image Processing → PNG to WebP Converter.

```bash
python3 file_mgmt/png2webp.py ./photos
python3 file_mgmt/png2webp.py ./photos --quality 90
```

| Flag | Meaning |
| --- | --- |
| directory | Folder of PNGs. Default `.` |
| `--quality` | WebP quality, 1–100. Default 80 |

### WebP to PNG

Convert one WebP into two PNGs in the output folder: a 1:1 copy (`name.png`) and a 150% Lanczos upscale (`name_150pct.png`).

**TUI:** Image Processing → WebP to PNG Upscaler.

```bash
python3 file_mgmt/webp2png.py photo.webp
python3 file_mgmt/webp2png.py photo.webp --output-dir ./pngs
```

| Flag | Meaning |
| --- | --- |
| file | The `.webp` file. Required |
| `--output-dir` | Where both PNGs are written. Default `.` |

### Pixel Art Converter

Turn a PNG, JPG, or SVG into pixel art. Optional palette size, edge chipping, a color tint, and a preview printed in the terminal. SVG input needs `cairosvg`. The terminal preview needs `climage`.

**TUI:** Image Processing → Pixel Art Converter.

```bash
python3 pixel-artify/pixelator.py art/hero.png
python3 pixel-artify/pixelator.py art/hero.png -p 12 -c 16 -d 20 --tint crimson -o art/hero-pixel.png
python3 pixel-artify/pixelator.py art/hero.png --terminal --tw 80
```

| Flag | Meaning |
| --- | --- |
| input image | Source file. Required |
| `-o`, `--output` | Full output path. Otherwise the file goes in `--output-dir` |
| `--input-dir` | Where a bare filename is looked up. Default `input_images` |
| `--output-dir` | Default `output_images` |
| `-p`, `--pixel-size` | Block size. Default 8. Larger is chunkier |
| `-c`, `--colors` | Max palette colors |
| `-d`, `--distress-edges` | Edge chipping chance, 0–100. Default 0 |
| `--decay-rate` | How fast that chipping falls off. Default 0.65 |
| `--tint` | Color name or hex, such as `red` or `#FF0000` |
| `-t`, `--terminal` | Print the result in the terminal |
| `--tw` | Width of that preview, in characters. Default 60 |

### S3 Img2WebP Upload

Upload a folder to the S3-compatible bucket in `.env`. PNG and JPEG files are converted to WebP in memory and stored with a `.webp` key. Other files are uploaded as-is. The walk is recursive.

Required `.env` values: `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_BUCKET`, `AWS_ENDPOINT`. Optional: `AWS_DEFAULT_REGION`, `S3_REMOTE_DIR` (default remote prefix is `images` when neither the env var nor `--remote-dir` is set).

**TUI:** Image Processing → S3 Img2WebP Upload.

```bash
python3 file_mgmt/s3upload.py ./photos
python3 file_mgmt/s3upload.py ./photos --extension png --remote-dir images/blog --quality 80
```

| Flag | Meaning |
| --- | --- |
| directory | Local folder to upload. Required |
| `--extension` | Only this extension, such as `png` or `webp` |
| `--remote-dir` | Key prefix inside the bucket. Overrides `S3_REMOTE_DIR` |
| `--quality` | WebP quality for converted images. Default 80 |

## Video and animation

These commands expect `ffmpeg` on `PATH`. `--gpu` uses Apple VideoToolbox (`h264_videotoolbox`) where the script offers it.

### Video Optimizer

Resize, upscale, downscale, re-encode, or watermark an MP4, or every MP4 in a folder.

**TUI:** Video & Animation → Video Optimizer.

```bash
python3 vid_mog/media_optimize.py -i clip.mp4 -o ./out --bitrate 4000k --optimize 1080p
python3 vid_mog/media_optimize.py -i ./clips --downscale 720p --watermark logo.png --wm-width 160
```

| Flag | Meaning |
| --- | --- |
| `-i`, `--input` | MP4 file or folder. Required |
| `-o`, `--output` | Output folder. Default is the input's folder |
| `-b`, `--bitrate` | Target bitrate. Default `2000k` |
| `--optimize` | `none` (default), `720p`, `1080p`, `1440p`, or `4k`. Denoise and upscale when the source is smaller |
| `-ds`, `--downscale` | Target height, such as `720p` or `480` |
| `-wm`, `--watermark` | PNG laid over the video |
| `-ww`, `--wm-width` | Watermark width in pixels. Default 120 |

### Retro & Visual FX

CRT scanlines, film grain, vignette, chromatic aberration, bloom, a `.cube` LUT, and two slow-motion modes. Intensities are 0–100, and 0 means off. A LUT path can be any `.cube` file; the TUI lists files in `vid_mog/LUTs/`.

**TUI:** Video & Animation → Retro & Visual FX Engine.

```bash
python3 vid_mog/retro_toolkit.py -i clip.mp4 --crt 40 --grain 15 --vignette 25
python3 vid_mog/retro_toolkit.py -i clip.mp4 --lut vid_mog/LUTs/grade.cube --bloom --crush
python3 vid_mog/retro_toolkit.py -i clip.mp4 --slowsmooth
```

| Flag | Meaning |
| --- | --- |
| `-i`, `--input` | MP4 file or folder. Required |
| `-o`, `--output` | Output folder |
| `-b`, `--bitrate` | Default `2000k` |
| `-l`, `--lut` | Path to a `.cube` LUT |
| `--crt` | Scanline strength, 0–100 |
| `--grain` | Film grain, 0–100 |
| `--vignette` | Corner darkening, 0–100 |
| `--rgb-shift` | Chromatic aberration, 0–100 |
| `--bloom` | Soft glow |
| `--twinkle` | Luminance pulse |
| `--crush` | Deeper shadows |
| `--slowsmooth` | Optical-flow slow motion, 50% speed at 60fps |
| `--ghosting` | Frame-blended motion trail, 50% speed at 60fps |

### AI Cartoonizer

Restyle a video as a cartoon. Four engines:

- `ai` — guided-filter outlines (default)
- `recipe` — fast FFmpeg color quantization
- `frei0r` — retro cartoon filter
- `shader` — a GLSL file. The TUI lists `vid_mog/glsl/`. On the command line pass a path or a filename in that folder.

**TUI:** Video & Animation → AI Cartoonizer & Media Suite.

```bash
python3 vid_mog/pyviddy/cartoonize.py --input clip.mp4 --mode ai --radius 2 --eps 5e-3 --intensity 80
python3 vid_mog/pyviddy/cartoonize.py --input clip.mp4 --mode shader --shader toon.glsl --output clip-toon.mp4
```

| Flag | Meaning |
| --- | --- |
| `--input` | MP4, MOV, or MKV. Required |
| `--mode` | `ai`, `recipe`, `frei0r`, or `shader` |
| `--output` | Destination file. Omitted, a name is generated |
| `--shader` | GLSL path or filename. Used when `--mode shader` |
| `--radius` | Outline thickness for `ai`. Default 1, range 1–10 |
| `--eps` | Surface smoothing for `ai`. Default `5e-3` |
| `--intensity` | Stylization strength, 1–100. Default 80 |

### Video Databend & Glitch

Apply one glitch treatment to a video or image, or to every file in a folder.

Modes: `aberration` (default, chromatic aberration), `vectors` (motion vectors), `stack` (temporal stack), `echo`, `databend`, `morph`.

**TUI:** Video & Animation → Video Databend & Glitch Generator.

```bash
python3 vid_mog/glitch_generator.py -i clip.mp4 -m aberration
python3 vid_mog/glitch_generator.py -i ./clips -m databend -o ./glitched --gpu
```

| Flag | Meaning |
| --- | --- |
| `-i`, `--input` | File or folder. Required |
| `-o`, `--output` | Output folder. Default is beside the input |
| `-m`, `--mode` | One of the modes above |
| `--gpu` | Encode with Apple VideoToolbox |

### Video Layer Compositor

Stack two videos. The base clip is the bottom layer. The top clip is blended over it.

Modes: `multiply` (default), `screen`, `overlay`, `softlight`, `hardlight`, `addition`, `darken`, `lighten`, `difference`.

**TUI:** Video & Animation → Video Layer Compositor.

```bash
python3 vid_mog/video_compositor.py -b color.mp4 -t lines.mp4 -m multiply -p 20 -o stacked.mp4
python3 vid_mog/video_compositor.py --base plate.mp4 --top glow.mp4 --mode screen --opacity 40 --gpu
```

| Flag | Meaning |
| --- | --- |
| `-b`, `--base` | Bottom clip. Required |
| `-t`, `--top` | Top clip. Required |
| `-o`, `--output` | Destination. Omitted, a name is generated |
| `-m`, `--mode` | Blend mode. Default `multiply` |
| `-p`, `--opacity` | Top-layer opacity, 1–100. Default 20 |
| `--gpu` | Encode with Apple VideoToolbox |

### Video Looper

Build a seamless repeat, or a reverse boomerang with a crossfade. `--output` is required on the command line.

**TUI:** Video & Animation → Video Looper Utility.

```bash
python3 vid_mog/pyviddy/looper.py --input clip.mp4 --output loop.mp4 --mode repeat --count 4 --fade 1.0
python3 vid_mog/pyviddy/looper.py --input clip.mp4 --output boom.mp4 --mode boomerang --fade 0.5 --gpu
```

| Flag | Meaning |
| --- | --- |
| `--input` | Source video. Required |
| `--output` | Destination file. Required |
| `--mode` | `repeat` (default) or `boomerang` |
| `--count` | How many repeats. Default 3. Used by `repeat` |
| `--fade` | Crossfade length in seconds. Default `1.0` |
| `--gpu` | Encode with Apple VideoToolbox |

### CyberGif (pyGifr)

Turn one or more folders of images into a cropped GIF and a matching MP4, with a hold on each frame and a crossfade between them. Width and height default to the smallest image in the set.

**TUI:** Video & Animation → CyberGif (pyGifr). In the TUI, put folder paths in the Input Directories field, separated by spaces.

```bash
python3 gifs/pyGifr.py --dirs ./frames/take1 ./frames/take2 --output ./out/seq.gif
python3 gifs/pyGifr.py ./frames --width 800 --height 450 --fps 12 --hold 2 --fade 1
```

| Flag | Meaning |
| --- | --- |
| `--dirs` | One or more image folders. Positional folders work too |
| `-o`, `--output` | GIF path. An MP4 is written beside it |
| `--width`, `--height` | Output size. Default is the smallest source |
| `--fps` | Default 12 |
| `--hold` | Seconds to hold each frame. Default 20 |
| `--fade` | Crossfade seconds. Default 5 |

### Video to GIF

Compress one or more videos into GIFs. In both the TUI and the command, pass several files as one space-separated string.

**TUI:** Video & Animation → Video to Optimized GIF.

```bash
python3 gifs/vid2gif.py --inputs "clip.mp4 other.mov" --width 600 --fps 12
```

| Flag | Meaning |
| --- | --- |
| `--inputs` | Video paths, separated by spaces. Required |
| `--width` | Max width in pixels. Default 600 |
| `--fps` | Default 12 |

## Audio and speech

### TTS Blendr

Interactive voice blender. It has its own full-screen TUI: pick a text file, one or two local Kokoro voices, a blend ratio, and an output name. It does not take generation flags. Pywocky suspends itself and hands the terminal to this app.

It runs from its own virtualenv (`submodules/tts-blendr/.venv`), which is Python 3.12. Create that env and install `submodules/tts-blendr/requirements.txt` before the first launch. See `submodules/tts-blendr/README.md`.

**TUI:** Audio & Speech → TTS Blendr → Launch.

```bash
submodules/tts-blendr/.venv/bin/python submodules/tts-blendr/main.py
```

From inside the submodule, `./run.sh` does the same launch.

## Utilities and code

### Batch Filename Cleaner

Delete a substring from every filename in a folder. The match is literal. Example: `--directory ./exports` with substring `-deep-toon` renames `shot-deep-toon.png` to `shot.png`.

**TUI:** Utilities & Code → Batch Filename Cleaner. The first field is the substring, not a path.

```bash
python3 file_mgmt/rename.py "-deep-toon" --directory ./exports
python3 file_mgmt/rename.py "_backup"
```

| Flag | Meaning |
| --- | --- |
| substring | Text to strip from each filename. Required |
| `--directory` | Folder to rename. Default `.` |

### Code Snapshot

Render a source file, a directory of source files, or code piped on stdin into a syntax-highlighted PNG. Uses [Silicon](https://github.com/Aloxaf/silicon) and ImageMagick, both of which need to be installed.

**TUI:** Utilities & Code → Code Snapshot Generator.

```bash
bash code_snapshots/snapshot.sh -i file_mgmt/png2webp.py --theme cyberpunk
bash code_snapshots/snapshot.sh -i src/ --output ./shots --rounded --border
echo "print('hello')" | bash code_snapshots/snapshot.sh -i - --lang python
```

| Flag | Meaning |
| --- | --- |
| `-i`, `--input` | File, directory, or `-` for stdin. Required |
| `-o`, `--output` | Output directory. Default is a local `screenshots` folder |
| `-t`, `--theme` | `basic` (default), `cyberpunk`, or `1980` |
| `--lang` | Syntax name. Needed when the input is a pipe |
| `--font` | Default `FiraCode Nerd Font Mono Med` |
| `--text` | Caption along the bottom |
| `--rounded` | Round the canvas corners |
| `--vignette` | Darken the edges |
| `--border` | Cyan frame |
| `--no-numbers` | Hide line numbers |
| `--no-window` | Hide the window chrome |
| `--no-shadow` | Drop the drop shadow |

## General

### YouTube Downloader

Download one YouTube video with pytube, as a video file or as audio only. `--output` is the destination folder (default `downloads`).

**TUI:** General Tools → YouTube Downloader.

```bash
python3 optimize_scripts/youtube-dl.py --url "https://www.youtube.com/watch?v=VIDEO_ID"
python3 optimize_scripts/youtube-dl.py --url "https://www.youtube.com/watch?v=VIDEO_ID" --audio-only --output ./downloads
```

| Flag | Meaning |
| --- | --- |
| `--url` | Video URL. Required |
| `--audio-only` | Save audio instead of video |
| `--output` | Folder for the download. Default `downloads` |
