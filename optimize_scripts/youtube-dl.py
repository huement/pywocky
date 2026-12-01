#!/usr/bin/env python3
import argparse
import os
from pathlib import Path
from pytube import YouTube

def download_video(url, output_path, audio_only):
    try:
        yt = YouTube(url)
        if audio_only:
            stream = yt.streams.filter(only_audio=True).first()
            print(f"Downloading audio: {yt.title}")
        else:
            stream = yt.streams.get_highest_resolution()
            print(f"Downloading video: {yt.title}")
        
        stream.download(output_path=output_path)
        print(f"Download complete!")

    except Exception as e:
        print(f"Error: {e}")

def main():
    parser = argparse.ArgumentParser(description="YouTube Downloader")
    parser.add_argument("--url", required=True, help="YouTube video URL")
    parser.add_argument("--output", help="Output directory")
    parser.add_argument("--audio-only", action="store_true", help="Download audio only")

    args = parser.parse_args()

    output_dir = args.output if args.output else Path.home() / "Downloads"
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    download_video(args.url, output_dir, args.audio_only)

if __name__ == "__main__":
    main()
