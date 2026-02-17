# [![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-Support-yellow?logo=buy-me-a-coffee)](https://buymeacoffee.com/succinctrecords)

# Music Storage Manager for MP3 Players and SD Cards

This Python script provides a powerful command-line interface (CLI) to manage and synchronize a large music library across multiple storage devices, specifically designed for a primary MP3 player with limited internal storage and multiple larger-capacity SD cards.

It solves the problem of wanting a curated list of "favourite" artists on a primary device while automatically filling the remaining SD cards with the rest of the library in a space-optimized way, without duplication.

## Core Features

- **Hybrid Management:** Combines manual, curated selection for a primary device and automatic, space-optimized allocation for secondary SD cards.
- **Interactive CLI:** A user-friendly menu system to manage all configurations without manually editing JSON files.
- **Internal Storage Priority:** Manually select your favourite artists for your primary device's internal storage. The script respects a defined capacity limit.
- **Smart SD Card Allocation:** Automatically distributes the rest of your music library across multiple SD cards using a bin-packing algorithm to maximize space usage.
- **No Duplication:** Artists selected for the internal storage are automatically excluded from the SD card allocation pool.
- **Unallocated Folder:** Any music that doesn't fit on the internal storage or the SD cards is neatly organized into an `Unallocated` folder for review.
- **Automated Syncing:**
    - **MTP Device Support:** Automatically detects, mounts, syncs, and unmounts specific MTP (Media Transfer Protocol) devices like Astell&Kern players.
    - **Mass Storage Support:** Automatically detects and syncs standard USB Mass Storage devices (like SD card readers) based on their volume labels.
- **Non-Destructive Workflow:** The script works by creating a "staging area" of symbolic links. Your original music library is never modified.
- **Persistent Configuration:** All your settings are saved in a `cards_config.json` file.

## How It Works

The script operates in two main phases:

1.  **Processing:** The script first scans your entire source music library to get a list of all artists and their disk sizes. Based on your configuration, it creates a staging directory (e.g., `/Music/Mp3/`) containing sub-folders for each of your devices (`Internal_Storage`, `Card1`, `Unallocated`, etc.). These folders contain symbolic links pointing back to the real artist folders in your source library.

2.  **Syncing:** When a device is connected, the script detects it (either as an MTP device or by its volume label). It then uses `rsync` to efficiently synchronize the contents of the corresponding staging folder to the device, copying the actual music files by following the symbolic links.

## Prerequisites

- **OS:** A Debian-based Linux distribution (e.g., Debian, Ubuntu, OpenMediaVault).
- **Python 3:** The script is written for Python 3.

### Dependencies

This script has **no external Python package requirements**. It uses only standard libraries, so a `requirements.txt` file is not needed.

However, it depends on the following **system-level command-line tools**:
- `rsync`
- `mtp-tools` (for MTP device detection)
- `jmtpfs` (for mounting MTP devices)

You can install these on a Debian-based system with:
```bash
sudo apt-get update
sudo apt-get install rsync mtp-tools jmtpfs
```

## Setup & Configuration

1.  **Place the Script:** Put the `music_card_manager.py` script in a directory on your server.

2.  **Edit Script Variables:** Open `music_card_manager.py` in a text editor and configure the variables at the top of the file.

    ```python
    # --- Configuration: Set your paths and device IDs here ---
    LIBRARY_ROOT = Path("/path/to/your/source/music/library")
    CARDS_ROOT = Path("/path/to/your/staging/directory")

    # --- MTP Device Specifics ---
    MTP_DEVICE_NAME = "AK70_MKII"       # A friendly name for your device
    MTP_VENDOR_ID = "4102"              # The idVendor from 'mtp-detect' or 'dmesg'
    MTP_PRODUCT_ID = "1207"             # The idProduct from 'mtp-detect' or 'dmesg'
    MTP_MOUNT_POINT = Path("/media/AK70") # A temporary directory to mount the player
    MTP_TARGET_DIR = MTP_MOUNT_POINT / "Internal storage" # The destination folder inside the player
    ```
    - `LIBRARY_ROOT`: The absolute path to your master music library, organized by `Genre/Artist`.
    - `CARDS_ROOT`: The absolute path to the directory where the script will create the symbolic link folders (`Internal_Storage`, `Card1`, etc.).
    - **MTP Variables**: If you have an MTP device, fill these out using the output from the `mtp-detect` command.

## Usage

Because the script mounts and unmounts filesystems, it's recommended to run it with `sudo`.

```bash
sudo python3 music_card_manager.py
```

### The Main Menu

- **`1. Manage SD Card Configurations`**: Add, edit, view, or delete your SD cards. When adding a card, you must provide:
    - **Name:** A simple name (e.g., `Card1`).
    - **Size (GB):** The capacity of the card.
    - **Label:** The exact, case-sensitive volume label of the card's filesystem.

- **`2. Manage Internal Storage`**: Configure your primary MTP player.
    - **Configure Storage:** Set the usable capacity (in GB) of the internal storage.
    - **Select Favourite Artists:** Enter an interactive menu to select the artists you want on this device. The menu shows real-time capacity usage.

- **`3. Process All Storage & Create Symlinks`**: This is the main processing step. It reads your configuration and builds the entire staging directory under `CARDS_ROOT`, creating the `Internal_Storage`, card, and `Unallocated` symlink folders. **Run this whenever your music library changes or you update your artist selections.**

- **`4. Sync Connected Device`**: This option initiates the sync process.
    - It will first check for the configured MTP device. If found, it will automatically mount, sync, and unmount it.
    - If no MTP device is found, it will then scan for connected SD cards and sync any that it recognizes by their volume label.

### Recommended Workflow

1.  **First-Time Setup:**
    - Use option `1` to add all your SD cards.
    - Use option `2` to set your internal storage size and select your favourite artists.
2.  **Process Library:**
    - Run option `3` to build the symbolic link folders.
3.  **Sync a Device:**
    - Connect your MP3 player or an SD card to the server.
    - Run option `4` to sync the files.
    - Repeat for each device.

## License

This project is open source and available under the [MIT License](LICENSE).

---
*Copyright (c) 2025 WB2024*
