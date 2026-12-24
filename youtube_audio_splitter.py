#!/usr/bin/env python3
"""
YouTube Audio Downloader and Splitter
Downloads audio from YouTube videos and splits them into separate tracks
"""

import argparse
import io
import os
import re
import shutil
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path

import yt_dlp


def sanitize_filename(filename: str) -> str:
    """
    Remove invalid characters from filename and ensure it's valid
    """
    # Remove invalid characters
    filename = re.sub(r'[<>:"/\\|?*]', "", filename)
    # Remove leading/trailing dots and spaces
    filename = filename.strip(". ")
    # Ensure filename is not empty
    if not filename:
        filename = "Untitled"
    return filename


def parse_timestamp(timestamp: str) -> int:
    """
    Converts timestamp string (HH:MM:SS or MM:SS) to milliseconds
    """
    parts = timestamp.strip().split(":")
    if len(parts) == 3:
        hours, minutes, seconds = map(int, parts)
    elif len(parts) == 2:
        hours = 0
        minutes, seconds = map(int, parts)
    else:
        raise ValueError(f"Invalid timestamp format: {timestamp}")

    if seconds > 59:
        raise ValueError(f"seconds can't exceed 59: {timestamp}")
    # Without hours, long minutes such as 90:00 are valid
    if len(parts) == 3 and minutes > 59:
        raise ValueError(f"minutes can't exceed 59 when hours are given: {timestamp}")

    total_ms = (hours * 3600 + minutes * 60 + seconds) * 1000
    return total_ms


def format_time(ms: int) -> str:
    """
    Formats milliseconds as M:SS, or H:MM:SS from one hour on
    """
    minutes, seconds = divmod(ms // 1000, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"


def parse_tracklist(filename: str) -> list[tuple[int, str]]:
    """
    Reads text file and extracts timestamps and track names
    Returns list of tuples (timestamp_ms, track_name)
    Raises ValueError listing every invalid line
    """
    tracks = []
    invalid_lines = []

    if not os.path.exists(filename):
        raise FileNotFoundError(f"Tracklist file not found: {filename}")

    # utf-8-sig also accepts files without a BOM
    with open(filename, encoding="utf-8-sig") as f:
        line_number = 0
        for line in f:
            line_number += 1
            line = line.strip()

            # Skip empty lines
            if not line:
                continue

            # Skip comment lines
            if line.startswith("#"):
                continue

            # Drop inline comments: "#" with spaces around it, so "Track #1" is kept
            content = re.split(r"\s#\s", line, maxsplit=1)[0]

            # Regex to capture timestamp and track name
            # Supports different separators: -, |, :, etc
            # (?!:\d) keeps a typo like 1:23:4 from being read as 1:23
            match = re.match(r"(\d{1,2}:\d{2}(?::\d{2})?)(?!:\d)\s*[-–—|:]\s*(.+)", content)
            if match:
                timestamp_str = match.group(1)
                track_name = match.group(2).strip()

                # Sanitize track name for file system
                track_name = sanitize_filename(track_name)

                try:
                    timestamp_ms = parse_timestamp(timestamp_str)
                    tracks.append((timestamp_ms, track_name))
                except ValueError as e:
                    invalid_lines.append(f"  Line {line_number}: {line} ({e})")
            else:
                invalid_lines.append(f"  Line {line_number}: {line} (expected: TIMESTAMP - NAME)")

    if invalid_lines:
        raise ValueError(
            "Invalid lines in the tracklist:\n"
            + "\n".join(invalid_lines)
            + "\nFix them, or start the line with # if it is a comment."
        )

    if not tracks:
        raise ValueError("No valid tracks found in the tracklist file")

    # Sort tracks by timestamp to ensure correct order
    tracks.sort(key=lambda x: x[0])

    # Check for duplicate timestamps
    for i in range(1, len(tracks)):
        if tracks[i][0] == tracks[i - 1][0]:
            print(f"Warning: Duplicate timestamp at {tracks[i][0] // 1000}s")

    return tracks


def youtube_runtime_options() -> dict:
    """Enable installed JS runtimes required for YouTube challenge solving."""
    if find_spec("yt_dlp_ejs") is None:
        raise RuntimeError(
            "Missing YouTube challenge solver. Run: "
            'python -m pip install --upgrade "yt-dlp[default]"'
        )
    runtimes = {}
    for name in ("deno", "node"):
        executable = shutil.which(name)
        if executable:
            runtimes[name] = {"path": executable}
    if not runtimes:
        raise RuntimeError(
            "YouTube requires Deno >= 2.3.0 or Node.js >= 22. "
            "Install one, add it to PATH, and reopen your terminal."
        )
    return {"js_runtimes": runtimes}


def download_audio(url: str, output_path: str = "audio_temp") -> tuple[str, str]:
    """
    Downloads the native bestaudio stream from YouTube using yt-dlp (ONLY ONCE)
    No MP3 conversion happens here: each track is encoded once during splitting
    Returns the path of the downloaded file and the video title
    """
    runtime_options = youtube_runtime_options()

    # Clean up temporary files left by an interrupted run
    temp_base = Path(output_path)
    for temp_file in temp_base.parent.glob(f"{temp_base.name}.*"):
        print(f"Removing existing temporary file: {temp_file}")
        temp_file.unlink()

    ydl_opts = {
        **runtime_options,
        "noplaylist": True,
        "format": "bestaudio/best",
        # "%" is special in yt-dlp templates, and the path includes the user's folder
        "outtmpl": f"{output_path.replace('%', '%%')}.%(ext)s",
        "quiet": False,
        "no_warnings": False,
        "progress_hooks": [
            lambda d: print(
                f"Download progress: {d.get('_percent_str', 'N/A')}"
                if d["status"] == "downloading"
                else ""
            )
        ],
    }

    print(f"\n{'=' * 60}")
    print(f"Downloading audio from: {url}")
    print(f"{'=' * 60}\n")

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            video_title = info.get("title") or "Unknown"
            downloads = info.get("requested_downloads") or []
            if downloads and downloads[0].get("filepath"):
                audio_file = downloads[0]["filepath"]
            else:
                audio_file = ydl.prepare_filename(info)
            print(f"\nVideo title: {video_title}")
    except yt_dlp.utils.DownloadError as e:
        raise RuntimeError(
            f"Failed to download audio: {e}\n"
            "First update the YouTube extractor and challenge solver: "
            'python -m pip install --upgrade "yt-dlp[default]"\n'
            "Also verify Deno >= 2.3.0 or Node.js >= 22 is on PATH. "
            "Browser playback alone does not guarantee download access; "
            "if HTTP 403 persists, YouTube may require authentication or restrict your network."
        ) from e

    if not os.path.exists(audio_file):
        raise FileNotFoundError(f"Audio file not found after download: {audio_file}")

    file_size = os.path.getsize(audio_file) / (1024 * 1024)  # Convert to MB
    print(f"Downloaded file size: {file_size:.2f} MB")

    return audio_file, video_title


def probe_duration_ms(audio_file: str) -> int:
    """Returns the duration of an audio file in milliseconds using ffprobe."""
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                audio_file,
            ],
            capture_output=True,
            text=True,
            check=True,
        )
    except FileNotFoundError as e:
        raise RuntimeError("ffprobe not found. Install FFmpeg and add it to PATH.") from e
    except subprocess.CalledProcessError as e:
        raise RuntimeError((e.stderr or str(e)).strip()) from e
    return round(float(result.stdout.strip()) * 1000)


def split_audio(
    audio_file: str,
    tracks: list[tuple[int, str]],
    output_dir: str = "output",
    bitrate: str = "320k",
) -> int:
    """
    Splits the SINGLE downloaded audio file into separate tracks using FFmpeg
    Each track is read from the source and encoded to MP3 once, without loading
    the whole file in memory
    All output files are saved in the specified output directory
    Returns the number of tracks that were NOT saved
    """
    # Ensure output directory exists
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    print(f"\nOutput directory: {output_path.absolute()}")

    print(f"\nReading audio file: {audio_file}")
    try:
        total_duration = probe_duration_ms(audio_file)
    except Exception as e:
        raise Exception(f"Failed to load audio file: {e}") from e

    print(
        f"Total duration: {total_duration // 1000}s "
        f"({total_duration // 60000}m {(total_duration // 1000) % 60}s)"
    )
    print(f"Output quality: {bitrate}")
    print(f"\n{'=' * 60}")
    print(f"Splitting into {len(tracks)} tracks...")
    print(f"{'=' * 60}\n")

    successful_tracks = 0

    for i, (start_ms, track_name) in enumerate(tracks):
        # Determine end time (start of next track or end of audio)
        if i < len(tracks) - 1:
            end_ms = tracks[i + 1][0]
        else:
            end_ms = total_duration

        # Validate timestamps
        if start_ms >= total_duration:
            print(
                f"Warning: Track {i + 1} start time ({start_ms // 1000}s) "
                "exceeds audio duration. Skipping."
            )
            continue

        if end_ms > total_duration:
            end_ms = total_duration

        duration_ms = end_ms - start_ms
        if duration_ms <= 0:
            print(f"Warning: Track {i + 1} has invalid duration. Skipping.")
            continue

        # Create output filename with track number prefix
        output_filename = os.path.join(output_dir, f"{i + 1:02d} - {track_name}.mp3")

        # Cut the segment and encode it once: -ss seeks, -t bounds the output
        command = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{start_ms / 1000:.3f}",
            "-i",
            audio_file,
            "-vn",
            "-map_metadata",
            "-1",
            "-t",
            f"{duration_ms / 1000:.3f}",
            "-codec:a",
            "libmp3lame",
            "-b:a",
            bitrate,
            "-y",
            output_filename,
        ]

        print(f"Track {i + 1}/{len(tracks)}: {track_name}")
        print(f"  Duration: {duration_ms // 1000}s")
        print(f"  Saving as: {output_filename}")

        try:
            subprocess.run(command, check=True, capture_output=True, text=True)
            successful_tracks += 1
            print("  ✓ Saved successfully\n")
        except subprocess.CalledProcessError as e:
            print(f"  ✗ Error saving track: {(e.stderr or str(e)).strip()}\n")
        except FileNotFoundError:
            print("  ✗ Error saving track: ffmpeg not found. Install FFmpeg and add it to PATH.\n")

    print(f"{'=' * 60}")
    print(f"Process completed! {successful_tracks}/{len(tracks)} tracks saved.")
    print(f"Output directory: {output_path.absolute()}")
    print(f"{'=' * 60}")

    return len(tracks) - successful_tracks


def keep_original(audio_file: str, title: str) -> str:
    """
    Renames the downloaded audio after the video title, never overwriting a file
    Keeps the native extension of the downloaded file
    Returns the new path
    """
    source = Path(audio_file)
    suffix = source.suffix or ".mp3"
    # Linux limits file names to 255 bytes; leave room for the suffix
    short_title = title.encode("utf-8")[:200].decode("utf-8", errors="ignore")
    name = f"{sanitize_filename(short_title)} (original)"

    target = source.with_name(f"{name}{suffix}")
    copy_number = 2
    while target.exists():
        target = source.with_name(f"{name} ({copy_number}){suffix}")
        copy_number += 1

    source.rename(target)
    return str(target)


def main():
    parser = argparse.ArgumentParser(
        description="Downloads audio from YouTube and splits into separate tracks",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Example:
  python youtube_audio_splitter.py "https://youtube.com/watch?v=xxx" tracks.txt

Tracklist format (tracks.txt):
  0:00:00 - Song 1
  0:03:45 - Song 2
  0:07:30 - Song 3
        """,
    )
    parser.add_argument("url", help="YouTube video URL")
    parser.add_argument("tracklist", help=".txt file with timestamps and track names")
    parser.add_argument(
        "-o", "--output-dir", default="output", help="Output directory for tracks (default: output)"
    )
    parser.add_argument(
        "-k",
        "--keep-original",
        action="store_true",
        help="Keep the original audio in the output directory after splitting",
    )
    parser.add_argument(
        "-q",
        "--quality",
        default="320",
        choices=["128", "192", "256", "320"],
        help="MP3 quality in kbps (default: 320)",
    )

    args = parser.parse_args()

    # Redirected output may use an encoding without "✓" or the track names (cp1252 on
    # Windows): write those characters as escape codes instead of crashing
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="backslashreplace")

    try:
        # 1. Parse the tracklist FIRST to validate before downloading
        print("Step 1: Reading tracklist...")
        tracks = parse_tracklist(args.tracklist)
        print(f"✓ Found {len(tracks)} tracks:")
        for timestamp, name in tracks:
            print(f"  {format_time(timestamp)} - {name}")

        # 2. Download the audio ONCE, into the output directory
        print("\nStep 2: Downloading audio from YouTube (this happens only once)...")
        output_dir = Path(args.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        audio_file, title = download_audio(args.url, output_path=str(output_dir / "audio_temp"))
        print("✓ Download completed!")

        # 3. Split the audio into tracks
        print("\nStep 3: Splitting audio into individual tracks...")
        failed = False
        try:
            missing = split_audio(audio_file, tracks, args.output_dir, bitrate=f"{args.quality}k")
            if missing:
                failed = True
                print(f"\n✗ {missing} of {len(tracks)} tracks were not saved.", file=sys.stderr)
        except Exception as e:
            failed = True
            print(f"\n✗ Error: {e}", file=sys.stderr)

        # 4. Delete the audio only if nothing is missing and the user didn't ask to keep it
        if failed or args.keep_original:
            try:
                print(f"\nOriginal audio kept at: {keep_original(audio_file, title)}")
            except OSError as e:
                failed = True
                print(
                    f"\n✗ Could not rename the original audio: {e}\n"
                    f"It is still at {audio_file}, but the next run using this "
                    "output directory will delete it. Move it if you need it.",
                    file=sys.stderr,
                )
        else:
            print(f"\nRemoving temporary file: {audio_file}")
            os.remove(audio_file)
            print("✓ Cleanup completed!")

        if failed:
            sys.exit(1)

        print("\n✓ All done! Enjoy your music! 🎵")

    except KeyboardInterrupt:
        print("\n\nProcess interrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
