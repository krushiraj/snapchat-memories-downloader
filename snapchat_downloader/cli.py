#!/usr/bin/env python3
"""
Fast Snapchat Memories Downloader
Downloads all memories from memories_history.html with parallel downloads and progress tracking.
"""

import asyncio
import aiohttp
import re
import os
import sys
import time
import zipfile
import io
import argparse
from pathlib import Path
from dataclasses import dataclass
from typing import Optional


@dataclass
class Memory:
    url: str
    date: str
    media_type: str  # "Video" or "Image"
    location: str
    index: int


class MemoriesParser:
    """Parse memories_history.html to extract download URLs and metadata."""

    def __init__(self):
        self.memories = []


def parse_memories_from_html(html_path: str) -> list[Memory]:
    """Extract all memories from the HTML file."""
    print(f"Parsing {html_path}...")

    with open(html_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Regex approach for faster parsing (HTML parser is slow on large files)
    memories = []

    # Find all download URLs
    url_pattern = r"downloadMemories\('([^']+)',\s*this,\s*(true|false)\)"
    urls = re.findall(url_pattern, content)

    # Find all table rows with data
    row_pattern = r'<td>(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} UTC)</td>\s*<td>(Video|Image)</td>\s*<td>([^<]*)</td>'
    rows = re.findall(row_pattern, content)

    print(f"Found {len(urls)} download URLs and {len(rows)} metadata rows")

    # Match URLs with metadata (they should be in same order)
    for i, (url, is_get) in enumerate(urls):
        date = rows[i][0] if i < len(rows) else f"unknown_{i}"
        media_type = rows[i][1] if i < len(rows) else "Unknown"
        location = rows[i][2] if i < len(rows) else ""

        memories.append(Memory(
            url=url,
            date=date,
            media_type=media_type,
            location=location,
            index=i
        ))

    return memories


def get_filename(memory: Memory) -> str:
    """Generate filename for a memory."""
    # Parse date for folder organization
    date_part = memory.date.replace(" ", "_").replace(":", "-")
    ext = "mp4" if memory.media_type == "Video" else "jpg"

    # Extract unique ID from URL
    match = re.search(r'mid=([A-F0-9-]+)', memory.url)
    unique_id = match.group(1)[:8] if match else str(memory.index)

    return f"{date_part}_{unique_id}.{ext}"


class ProgressTracker:
    """Track download progress with accurate statistics."""

    def __init__(self, total: int):
        self.total = total
        self.completed = 0
        self.failed = 0
        self.skipped = 0
        self.bytes_downloaded = 0
        self.start_time = time.time()
        self.lock = asyncio.Lock()

    async def update(self, success: bool, bytes_size: int = 0, skipped: bool = False):
        async with self.lock:
            if skipped:
                self.skipped += 1
            elif success:
                self.completed += 1
                self.bytes_downloaded += bytes_size
            else:
                self.failed += 1
            self.print_progress()

    def print_progress(self):
        done = self.completed + self.failed + self.skipped
        elapsed = time.time() - self.start_time
        rate = self.completed / elapsed if elapsed > 0 else 0
        mb_downloaded = self.bytes_downloaded / (1024 * 1024)

        # Calculate ETA
        remaining = self.total - done
        eta = remaining / rate if rate > 0 else 0
        eta_str = f"{int(eta//60)}m {int(eta%60)}s" if eta > 0 else "..."

        # Progress bar
        pct = done / self.total * 100
        bar_len = 30
        filled = int(bar_len * done / self.total)
        bar = "█" * filled + "░" * (bar_len - filled)

        print(f"\r[{bar}] {pct:5.1f}% | "
              f"✓ {self.completed} | ✗ {self.failed} | ⊘ {self.skipped} | "
              f"{mb_downloaded:.1f}MB | {rate:.1f}/s | ETA: {eta_str}   ",
              end="", flush=True)


def extract_from_zip(content: bytes) -> tuple[bytes, str]:
    """Extract media file from ZIP archive and return (content, extension)."""
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            # Find the media file inside
            for name in zf.namelist():
                lower_name = name.lower()
                if lower_name.endswith(('.mp4', '.mov', '.avi', '.webm')):
                    return zf.read(name), 'mp4'
                elif lower_name.endswith(('.jpg', '.jpeg')):
                    return zf.read(name), 'jpg'
                elif lower_name.endswith('.png'):
                    return zf.read(name), 'png'
                elif lower_name.endswith('.webp'):
                    return zf.read(name), 'webp'
            # If no recognized extension, just get the first file
            if zf.namelist():
                first_file = zf.namelist()[0]
                return zf.read(first_file), first_file.split('.')[-1] if '.' in first_file else 'mp4'
    except Exception:
        pass
    return content, 'bin'


def detect_file_type(content: bytes, memory_type: str) -> tuple[bytes, str]:
    """Detect file type and extract from ZIP if needed. Returns (content, extension)."""
    # Check for ZIP (PK signature)
    if content[:2] == b'PK':
        extracted, ext = extract_from_zip(content)
        return extracted, ext

    # Check for MP4 variants (ftyp box)
    if len(content) >= 8 and content[4:8] == b'ftyp':
        return content, 'mp4'

    # Check for MP4 (various box sizes)
    if content[:4] in (b'\x00\x00\x00\x1c', b'\x00\x00\x00\x18', b'\x00\x00\x00\x20', b'\x00\x00\x00\x14'):
        return content, 'mp4'

    # JPEG
    if content[:3] == b'\xff\xd8\xff':
        return content, 'jpg'

    # PNG
    if content[:8] == b'\x89PNG\r\n\x1a\n':
        return content, 'png'

    # WebP
    if content[:4] == b'RIFF' and content[8:12] == b'WEBP':
        return content, 'webp'

    # Default based on metadata
    return content, 'mp4' if memory_type == 'Video' else 'jpg'


async def download_memory(
    session: aiohttp.ClientSession,
    memory: Memory,
    output_dir: Path,
    progress: ProgressTracker,
    semaphore: asyncio.Semaphore
) -> bool:
    """Download a single memory file."""
    base_filename = get_filename(memory).rsplit('.', 1)[0]

    # Check if any version of this file already exists (with any extension)
    existing_files = list(output_dir.glob(f"{base_filename}.*"))
    for existing in existing_files:
        if existing.stat().st_size > 0:
            # Verify it's not a ZIP file mislabeled
            with open(existing, 'rb') as f:
                header = f.read(2)
            if header != b'PK':  # Not a ZIP, so it's valid
                await progress.update(success=True, skipped=True)
                return True
            else:
                # It's a ZIP mislabeled, delete it and re-download
                existing.unlink()

    async with semaphore:
        try:
            headers = {"X-Snap-Route-Tag": "mem-dmd"}
            async with session.get(memory.url, headers=headers, timeout=aiohttp.ClientTimeout(total=60)) as resp:
                if resp.status == 200:
                    content = await resp.read()

                    # Detect type and extract from ZIP if needed
                    final_content, ext = detect_file_type(content, memory.media_type)

                    # Update filename with correct extension
                    filename = f"{base_filename}.{ext}"
                    filepath = output_dir / filename

                    with open(filepath, 'wb') as f:
                        f.write(final_content)

                    await progress.update(success=True, bytes_size=len(final_content))
                    return True
                else:
                    await progress.update(success=False)
                    return False

        except Exception as e:
            await progress.update(success=False)
            return False


async def download_all(memories: list[Memory], output_dir: Path, max_concurrent: int):
    """Download all memories with parallel downloads."""
    print(f"\nDownloading {len(memories)} memories to {output_dir}/")
    print(f"Using {max_concurrent} parallel connections\n")

    output_dir.mkdir(parents=True, exist_ok=True)

    progress = ProgressTracker(len(memories))
    semaphore = asyncio.Semaphore(max_concurrent)

    connector = aiohttp.TCPConnector(
        limit=max_concurrent,
        limit_per_host=max_concurrent,
        ttl_dns_cache=300,
        enable_cleanup_closed=True
    )

    async with aiohttp.ClientSession(connector=connector) as session:
        tasks = [
            download_memory(session, memory, output_dir, progress, semaphore)
            for memory in memories
        ]
        await asyncio.gather(*tasks)

    print(f"\n\n{'='*60}")
    print(f"Download Complete!")
    print(f"  Successful: {progress.completed}")
    print(f"  Failed: {progress.failed}")
    print(f"  Skipped (already downloaded): {progress.skipped}")
    print(f"  Total size: {progress.bytes_downloaded / (1024*1024):.1f} MB")
    print(f"  Time: {time.time() - progress.start_time:.1f}s")
    print(f"{'='*60}")


def main():
    parser = argparse.ArgumentParser(
        description="Fast parallel downloader for Snapchat memories from HTML export",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  snapchat-download memories_history.html
  snapchat-download memories_history.html -o ./my_memories
  snapchat-download memories_history.html --parallel 100
        """
    )

    parser.add_argument(
        'html_file',
        type=str,
        help='Path to memories_history.html file from Snapchat data export'
    )

    parser.add_argument(
        '-o', '--output',
        type=str,
        default='snapchat_takeout',
        help='Output directory for downloaded memories (default: snapchat_takeout)'
    )

    parser.add_argument(
        '-p', '--parallel',
        type=int,
        default=50,
        help='Number of parallel downloads (default: 50)'
    )

    parser.add_argument(
        '--version',
        action='version',
        version='%(prog)s 1.0.0'
    )

    args = parser.parse_args()

    # Validate HTML file exists
    html_path = Path(args.html_file)
    if not html_path.exists():
        print(f"Error: {args.html_file} not found")
        sys.exit(1)

    # Parse memories
    memories = parse_memories_from_html(str(html_path))

    if not memories:
        print("No memories found to download!")
        sys.exit(1)

    print(f"Found {len(memories)} memories to download")

    # Output directory
    output_dir = Path(args.output)

    # Run downloads
    asyncio.run(download_all(memories, output_dir, args.parallel))


if __name__ == "__main__":
    main()
