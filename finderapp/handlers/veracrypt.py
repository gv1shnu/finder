"""veracrypt_create handler: build and run a VeraCrypt container-creation command.

Security posture:
- On macOS/Linux the container is created via VeraCrypt's text mode WITHOUT the
  --password flag, so VeraCrypt prompts for the password itself. The secret is
  typed directly into VeraCrypt and never passes through this process, the shell
  history, or the process list.
- On Windows the "VeraCrypt Format.exe" CLI has no interactive password prompt,
  so the password is collected locally via getpass and passed to that binary.
- Nothing is ever created without an explicit confirmation from the user.
"""
from __future__ import annotations

import getpass
import shutil
import subprocess
import sys
from pathlib import Path

from ..config import Config
from ..platform import IS_MAC, IS_WIN


def _find_binary() -> str | None:
    if IS_WIN:
        for c in (
            r"C:\Program Files\VeraCrypt\VeraCrypt Format.exe",
            r"C:\Program Files (x86)\VeraCrypt\VeraCrypt Format.exe",
        ):
            if Path(c).exists():
                return c
        return shutil.which("VeraCrypt Format") or shutil.which("veracrypt")
    # mac / linux
    found = shutil.which("veracrypt")
    if found:
        return found
    mac_app = Path("/Applications/VeraCrypt.app/Contents/MacOS/VeraCrypt")
    return str(mac_app) if mac_app.exists() else None


def _prompt(text: str, default: str | None = None) -> str:
    suffix = f" [{default}]" if default else ""
    val = input(f"{text}{suffix}: ").strip()
    return val or (default or "")


def handle_veracrypt_create(cfg: Config, intent: dict) -> int:
    binary = _find_binary()
    if not binary:
        print("VeraCrypt is not installed (or not found).", file=sys.stderr)
        print("Install it from https://www.veracrypt.fr and re-run.", file=sys.stderr)
        return 1

    # --- gather parameters ---
    size_gb = intent.get("size_gb")
    if not size_gb:
        size_gb = _prompt("Container size in GB", "10")
    try:
        size_gb = float(size_gb)
    except ValueError:
        print(f"Invalid size: {size_gb}", file=sys.stderr)
        return 2

    default_path = str(Path.home() / f"finder-container-{int(size_gb)}gb.hc")
    out_path = _prompt("Container file path", default_path)

    if Path(out_path).exists():
        if _prompt(f"{out_path} exists. Overwrite? (yes/no)", "no").lower() not in ("y", "yes"):
            print("Aborted.")
            return 1

    encryption = "AES"
    hash_algo = "sha-512"
    filesystem = "exFAT"  # cross-platform readable container

    # --- confirm before doing anything on disk ---
    print("\nAbout to create a VeraCrypt container:")
    print(f"  path:        {out_path}")
    print(f"  size:        {size_gb:g} GB")
    print(f"  encryption:  {encryption}")
    print(f"  hash:        {hash_algo}")
    print(f"  filesystem:  {filesystem}")
    if _prompt("Proceed? (yes/no)", "no").lower() not in ("y", "yes"):
        print("Aborted.")
        return 1

    size_arg = f"{int(size_gb)}G" if float(size_gb).is_integer() else f"{size_gb}G"

    if IS_WIN:
        return _create_windows(binary, out_path, size_arg, encryption, hash_algo, filesystem)
    return _create_unix(binary, out_path, size_arg, encryption, hash_algo, filesystem)


def _create_unix(binary, out_path, size_arg, encryption, hash_algo, filesystem) -> int:
    # No --password: VeraCrypt prompts for it interactively. --random-source
    # avoids the manual "type random keys" entropy step.
    cmd = [
        binary, "--text", "--create", out_path,
        "--size", size_arg,
        "--volume-type", "normal",
        "--encryption", encryption,
        "--hash", hash_algo,
        "--filesystem", filesystem,
        "--pim", "0",
        "--keyfiles", "",
        "--random-source", "/dev/urandom",
    ]
    print("\nVeraCrypt will now ask you for the password.\n")
    # Inherit stdin/stdout so the user talks to VeraCrypt directly.
    r = subprocess.run(cmd)
    if r.returncode == 0:
        print(f"\nCreated {out_path}")
        return 0
    print("\nVeraCrypt reported an error creating the container.", file=sys.stderr)
    return r.returncode


def _create_windows(binary, out_path, size_arg, encryption, hash_algo, filesystem) -> int:
    # The Windows Format CLI cannot prompt, so collect the password here.
    pw = getpass.getpass("Enter a password for the new container: ")
    pw2 = getpass.getpass("Re-enter the password: ")
    if pw != pw2:
        print("Passwords do not match. Aborted.", file=sys.stderr)
        return 2
    if not pw:
        print("Empty password. Aborted.", file=sys.stderr)
        return 2
    win_hash = "sha512"
    cmd = [
        binary, "/create", out_path,
        "/size", size_arg,
        "/password", pw,
        "/encryption", encryption,
        "/hash", win_hash,
        "/filesystem", filesystem.lower(),
        "/pim", "0",
        "/quick", "/force", "/silent",
    ]
    r = subprocess.run(cmd)
    del pw, pw2  # drop references promptly
    if r.returncode == 0:
        print(f"\nCreated {out_path}")
        return 0
    print("\nVeraCrypt reported an error creating the container.", file=sys.stderr)
    return r.returncode
