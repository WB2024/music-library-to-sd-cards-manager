import os
import json
import shutil
import subprocess
from pathlib import Path
from collections import defaultdict

CONFIG_FILE = Path(__file__).parent / "cards_config.json"

# --- Configuration: Set your paths and device IDs here ---
LIBRARY_ROOT = Path("/path/to/your/music/library")
CARDS_ROOT = Path("/path/to/store/your/symbolic/folders")
MTP_DEVICE_NAME = "name of device"
MTP_VENDOR_ID = "XXXX"
MTP_PRODUCT_ID = "XXXX"
MTP_MOUNT_POINT = Path("/media/XXXX")
MTP_TARGET_DIR = MTP_MOUNT_POINT / "Internal storage"

# === Helpers ===
def load_config():
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE, 'r') as f:
            config = json.load(f)
    else:
        config = {}
    if 'cards' not in config: config['cards'] = {}
    if 'internal_storage' not in config: config['internal_storage'] = {}
    return config

def save_config(config):
    with open(CONFIG_FILE, 'w') as f:
        json.dump(config, f, indent=4)

def get_directory_size_gb(path):
    try:
        output = subprocess.check_output(['du', '-sBM', str(path)]).split()[0].decode('utf-8')
        size_mb = int(output.replace('M', ''))
        return size_mb / 1024.0
    except Exception:
        return 0

def collect_artist_dirs():
    artist_dirs = []
    print("Scanning library (this might take a moment)...")
    for genre_dir in sorted(LIBRARY_ROOT.iterdir()):
        if genre_dir.is_dir():
            for artist_dir in sorted(genre_dir.iterdir()):
                if artist_dir.is_dir():
                    size_gb = get_directory_size_gb(artist_dir)
                    if size_gb > 0:
                        artist_id = f"{genre_dir.name}/{artist_dir.name}"
                        artist_dirs.append({"id": artist_id, "path": artist_dir, "size": size_gb})
    print(f"Found {len(artist_dirs)} artist directories.")
    return sorted(artist_dirs, key=lambda x: x['id'])

# --- Allocation and Symlink Functions ---
def allocate_artists_to_cards(artist_dirs, card_config, verbose=False):
    allocations = defaultdict(list)
    usage = {card: 0.0 for card in card_config}
    skipped = []
    sorted_artists = sorted(artist_dirs, key=lambda x: -x['size'])
    print("\nAllocating artists to SD cards...")
    for artist_info in sorted_artists:
        added = False
        sorted_cards = sorted(card_config.items(), key=lambda item: (item[1]['size_gb'] - usage.get(item[0], 0)), reverse=True)
        for card, info in sorted_cards:
            if usage.get(card, 0) + artist_info['size'] <= info['size_gb'] * 0.97:
                allocations[card].append(artist_info)
                usage[card] = usage.get(card, 0) + artist_info['size']
                if verbose: print(f"Added {artist_info['id']} ({artist_info['size']:.2f}GB) to {card}")
                added = True
                break
        if not added:
            skipped.append(artist_info)
    if verbose:
        print("\n=== SD Card Allocation Summary ===")
        for card in card_config: print(f"{card}: {usage.get(card, 0):.2f} GB used of {card_config[card]['size_gb']} GB")
    return allocations, skipped

def create_symlinks_for_device(device_name, artists, all_artists_map=None):
    device_dir = CARDS_ROOT / device_name
    if device_dir.exists(): shutil.rmtree(device_dir)
    if not artists:
        print(f"No artists to process for '{device_name}'. Directory will be removed if it exists.")
        return
    print(f"Rebuilding symlink directory for '{device_name}'...")
    device_dir.mkdir(parents=True, exist_ok=True)
    for artist_info in artists:
        artist_id = artist_info if isinstance(artist_info, str) else artist_info['id']
        artist_details = all_artists_map.get(artist_id) if all_artists_map and isinstance(artist_info, str) else artist_info
        if not artist_details: continue
        genre, artist_name = artist_id.split('/', 1)
        target_dir = device_dir / genre
        target_dir.mkdir(parents=True, exist_ok=True)
        (target_dir / artist_name).symlink_to(artist_details['path'])
    print(f"'{device_name}' symlink directory rebuilt with {len(artists)} artists.")

# --- Sync Functions ---
def handle_mtp_sync():
    # ... (This function is unchanged but included for completeness)
    print(f"Checking for MTP device: {MTP_DEVICE_NAME}...")
    try:
        mtp_output = subprocess.check_output(['mtp-detect'], text=True, stderr=subprocess.DEVNULL)
        if f"idVendor: {MTP_VENDOR_ID}" in mtp_output and f"idProduct: {MTP_PRODUCT_ID}" in mtp_output:
            print(f"Device '{MTP_DEVICE_NAME}' detected.")
        else: return False
    except (FileNotFoundError, subprocess.CalledProcessError): return False
    MTP_MOUNT_POINT.mkdir(exist_ok=True)
    is_mounted = False
    try:
        if not os.path.ismount(MTP_MOUNT_POINT):
            print(f"Mounting device to {MTP_MOUNT_POINT}...")
            subprocess.check_call(['jmtpfs', '-o', 'allow_other', str(MTP_MOUNT_POINT)])
        is_mounted = True
        src = CARDS_ROOT / "Internal_Storage"
        if not src.exists():
            print(f"Error: Source directory {src} does not exist. Please run 'Process Storage' first.")
            return True
        if input(f"Sync '{MTP_DEVICE_NAME}' now? (y/n): ").strip().lower() == 'y':
            print(f"Syncing from {src} to {MTP_TARGET_DIR}...")
            subprocess.call(["rsync", "-avh", "--no-owner", "--no-group", "--delete", "--copy-links", f"{src}/", f"{str(MTP_TARGET_DIR)}/"])
            print("Sync complete.")
        return True
    except Exception as e:
        print(f"An error occurred during MTP handling: {e}")
        return True
    finally:
        if is_mounted:
            print(f"Unmounting {MTP_MOUNT_POINT}...")
            subprocess.call(['umount', str(MTP_MOUNT_POINT)])

def sync_mass_storage_devices(config):
    # ... (This function is unchanged but included for completeness)
    print("Checking for SD Card devices (Mass Storage)...")
    try:
        output = subprocess.check_output(['lsblk', '-o', 'LABEL,MOUNTPOINT', '-J'], text=True)
        data = json.loads(output)
        mounts = {dev['label']: dev['mountpoint'] for dev in data.get('blockdevices', []) if dev.get('label') and dev.get('mountpoint')}
    except Exception: mounts = {}
    if not mounts: print("No mounted Mass Storage volumes detected."); return
    device_map = {info['label']: name for name, info in config.get('cards', {}).items() if 'label' in info}
    synced_a_device = False
    for label, mountpoint in mounts.items():
        if label in device_map:
            synced_a_device = True
            src_folder_name = device_map[label]
            print(f"\nDetected SD Card: '{src_folder_name}' mounted at {mountpoint} (Label: {label})")
            if input(f"Sync this SD card? (y/n): ").strip().lower() == 'y':
                src, dst = CARDS_ROOT / src_folder_name, Path(mountpoint)
                if not src.exists(): print(f"Error: Source {src} does not exist."); continue
                print(f"Syncing from {src} to {dst}...")
                subprocess.call(["rsync", "-avh", "--no-owner", "--no-group", "--delete", "--copy-links", f"{src}/", f"{dst}/"])
                print("Sync complete.")
    if not synced_a_device: print("No configured SD cards detected among mounted volumes.")

# === CLI Menus (with bug fixes) ===
def manage_cards_cli(config):
    while True:
        print("\n[ Manage SD Card Configurations ]")
        print("1. Add Card\n2. View Cards\n3. Edit Card\n4. Delete Card\n5. Back")
        choice = input("> ").strip()
        if choice == '1':
            name = input("Card name: ").strip()
            if not name: print("Error: Name cannot be empty."); continue
            try: size = float(input("Card size (GB): ").strip())
            except ValueError: print("Error: Invalid size."); continue
            label = input("Volume label (case-sensitive): ").strip()
            config['cards'][name] = {"size_gb": size, "label": label}
            save_config(config); print(f"Card '{name}' added.")
        elif choice == '2':
            if not config['cards']: print("No cards configured.")
            for name, info in config['cards'].items(): print(f"- {name}: {info.get('size_gb')} GB, Label: {info.get('label')}")
        elif choice == '3':
            name = input("Card name to edit: ").strip()
            if name in config['cards']:
                try: size = float(input(f"New size (GB) [{config['cards'][name]['size_gb']}]: ").strip())
                except ValueError: print("Error: Invalid size."); continue
                label = input(f"New label [{config['cards'][name]['label']}]: ").strip()
                config['cards'][name] = {"size_gb": size, "label": label}
                save_config(config); print(f"Card '{name}' updated.")
            else: print("Error: Card not found.")
        elif choice == '4':
            name = input("Card name to delete: ").strip()
            if name in config['cards']:
                del config['cards'][name]
                save_config(config); print(f"Card '{name}' deleted.")
            else: print("Error: Card not found.")
        elif choice == '5': break

def manage_internal_storage_cli(config, all_artists):
    while True:
        print("\n[ Manage Internal Storage ]")
        print(f"1. Configure Storage (Size: {config['internal_storage'].get('size_gb', 'N/A')} GB)")
        print("2. Select Favourite Artists\n3. View Selected Artists\n4. Back")
        choice = input("> ").strip()
        if choice == '1':
            try: size = float(input(f"New size (GB) [{config['internal_storage'].get('size_gb', '')}]: ").strip())
            except ValueError: print("Error: Invalid size."); continue
            config['internal_storage']['size_gb'] = size
            save_config(config); print("Internal storage configured.")
        elif choice == '2':
            if 'size_gb' not in config['internal_storage']: print("Error: Set storage size first."); continue
            selected_ids = set(config['internal_storage'].get('selected_artists', []))
            artists_by_id = {a['id']: a for a in all_artists}
            while True:
                current_size = sum(artists_by_id[aid]['size'] for aid in selected_ids if aid in artists_by_id)
                print(f"\n--- Select Artists (Capacity: {current_size:.2f}/{config['internal_storage']['size_gb']:.2f} GB) ---")
                for i, artist in enumerate(all_artists): print(f"{i+1:3d} [{'✓' if artist['id'] in selected_ids else ' '}] {artist['id']} ({artist['size']:.2f} GB)")
                cmd = input("Enter number to add/remove, 'save', or 'cancel': ").strip().lower()
                if cmd == 'save':
                    config['internal_storage']['selected_artists'] = sorted(list(selected_ids))
                    save_config(config); print("Selection saved.")
                    break
                if cmd == 'cancel': print("Selection cancelled."); break
                try:
                    chosen_artist = all_artists[int(cmd) - 1]
                    if chosen_artist['id'] in selected_ids: selected_ids.remove(chosen_artist['id'])
                    elif current_size + chosen_artist['size'] > config['internal_storage']['size_gb']: print("Error: Exceeds capacity.")
                    else: selected_ids.add(chosen_artist['id'])
                except (ValueError, IndexError): print("Invalid input.")
        elif choice == '3':
            for artist_id in config['internal_storage'].get('selected_artists', []): print(f"- {artist_id}")
        elif choice == '4': break

def main():
    while True:
        print("\n[ Music Storage Manager v8.1 ]")
        print("1. Manage SD Card Configurations\n2. Manage Internal Storage\n3. Process All Storage & Create Symlinks\n4. Sync Connected Device\n5. Exit")
        choice = input("> ").strip()
        
        # Always load the latest config at the start of the loop
        config = load_config()

        if choice == '1': manage_cards_cli(config)
        elif choice == '2':
            all_artists = collect_artist_dirs()
            manage_internal_storage_cli(config, all_artists)
        elif choice == '3':
            all_artists = collect_artist_dirs()
            all_artists_map = {a['id']: a for a in all_artists}
            
            # --- Processing Logic with Bug Fixes ---
            reserved_ids = set(config.get('internal_storage', {}).get('selected_artists', []))
            
            # 1. Create Internal Storage symlinks from the reserved list
            create_symlinks_for_device("Internal_Storage", list(reserved_ids), all_artists_map)
            
            # 2. Filter artists for SD cards (artists not in the reserved set)
            artists_for_cards = [a for a in all_artists if a['id'] not in reserved_ids]
            
            # 3. Process SD Cards
            card_config = config.get('cards', {})
            if card_config:
                allocations, skipped = allocate_artists_to_cards(artists_for_cards, card_config, verbose=True)
                for name, artists in allocations.items():
                    create_symlinks_for_device(name, artists)
                # 4. Create Unallocated folder from what's left over from SD card allocation
                create_symlinks_for_device("Unallocated", skipped)
            else:
                print("No SD cards configured to process. 'Unallocated' will contain all non-reserved artists.")
                create_symlinks_for_device("Unallocated", artists_for_cards)

        elif choice == '4':
            if not handle_mtp_sync():
                sync_mass_storage_devices(config)
        elif choice == '5': break

if __name__ == '__main__':
    # It's recommended to run this script with sudo for MTP mount/unmount operations.
    main()