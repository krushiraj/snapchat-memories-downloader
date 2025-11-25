# Snapchat Memories Downloader

A fast, parallel downloader for Snapchat memories from your data export. Download thousands of memories in minutes with built-in progress tracking, automatic file type detection, and ZIP extraction support.

## Features

- **Blazing Fast**: Downloads 50+ memories in parallel (configurable)
- **Smart File Handling**: Automatically detects and extracts media from ZIP archives
- **Resume Support**: Skips already downloaded files
- **Progress Tracking**: Real-time progress bar with ETA and download statistics
- **Robust**: Handles corrupted downloads and retries automatically
- **File Type Detection**: Correctly identifies MP4, JPG, PNG, and WebP files using magic bytes

## Installation

### From PyPI (Coming Soon)

```bash
pip install snapchat-memories-downloader
```

### From Source

```bash
git clone https://github.com/YOUR_USERNAME/snapchat-memories-downloader.git
cd snapchat-memories-downloader
pip install .
```

### For Development

```bash
git clone https://github.com/YOUR_USERNAME/snapchat-memories-downloader.git
cd snapchat-memories-downloader
pip install -e .
```

## Usage

### Step 1: Export Your Snapchat Data

1. Go to [Snapchat Account Settings](https://accounts.snapchat.com/)
2. Navigate to "My Data"
3. Request your data export
4. Wait for the email (can take 24-72 hours)
5. Download and extract the ZIP file
6. Locate the `memories_history.html` file

### Step 2: Download Your Memories

Basic usage:

```bash
snapchat-download memories_history.html
```

Custom output directory:

```bash
snapchat-download memories_history.html -o ./my_memories
```

Increase download speed (use more parallel connections):

```bash
snapchat-download memories_history.html --parallel 100
```

### Command-Line Options

```
usage: snapchat-download [-h] [-o OUTPUT] [-p PARALLEL] [--version] html_file

positional arguments:
  html_file             Path to memories_history.html file from Snapchat data export

options:
  -h, --help            show this help message and exit
  -o OUTPUT, --output OUTPUT
                        Output directory for downloaded memories (default: snapchat_takeout)
  -p PARALLEL, --parallel PARALLEL
                        Number of parallel downloads (default: 50)
  --version             show program's version number and exit
```

## How It Works

1. **Parsing**: Extracts download URLs and metadata from the HTML file
2. **Parallel Downloads**: Uses async/await with aiohttp for concurrent downloads
3. **File Type Detection**: Checks magic bytes to identify actual file types
4. **ZIP Extraction**: Automatically extracts media from ZIP containers (some Snapchat files are wrapped in ZIP)
5. **Progress Tracking**: Real-time updates with statistics and ETA

## Output

Downloaded files are named with the format:
```
YYYY-MM-DD_HH-MM-SS_UTC_<unique-id>.<ext>
```

Example:
```
2024-11-20_15-30-45_UTC_A1B2C3D4.mp4
2024-11-21_10-20-30_UTC_E5F6G7H8.jpg
```

## Performance

On a typical internet connection:
- **4,830 memories**: ~15-30 minutes
- **Download speed**: 30-50 files/second
- **Parallel connections**: 50 (default, adjustable)

## Troubleshooting

### "No memories found to download"
- Ensure you're using the `memories_history.html` file from your Snapchat data export
- Check that the file contains the download URLs (look for `downloadMemories` in the HTML)

### "Download links expired"
- Snapchat download links are time-limited (usually 24-72 hours)
- Request a fresh data export from Snapchat

### Files won't open
- The script automatically detects and extracts from ZIP archives
- If files are still corrupted, try re-running the script (it will skip valid files and re-download corrupted ones)

### Slow downloads
- Increase parallel connections: `--parallel 100`
- Check your internet connection speed
- Some links may be throttled by Snapchat's servers

## Requirements

- Python 3.8+
- aiohttp

## License

MIT License - see LICENSE file for details

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## Disclaimer

This tool is for personal use to download your own Snapchat data. Please respect Snapchat's Terms of Service and only download your own memories.

## Acknowledgments

- Built with [aiohttp](https://github.com/aio-libs/aiohttp) for async HTTP requests
- Inspired by the need to backup precious memories before they're lost
