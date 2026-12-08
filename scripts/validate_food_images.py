"""Validate all 148 SmartFoodCourt food item images for existence, format, and uniqueness."""
from __future__ import annotations

import hashlib
from pathlib import Path
import sys
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database.session import SessionLocal  # noqa: E402
from app.models.menu import FoodItem  # noqa: E402


PUBLIC_DIR = ROOT_DIR / "frontend" / "public"
FOODS_DIR = PUBLIC_DIR / "images" / "foods"


def compute_dhash(img: Image.Image, hash_size: int = 8) -> str:
    gray = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = list(gray.get_flattened_data() if hasattr(gray, "get_flattened_data") else gray.getdata())
    bits = []
    for row in range(hash_size):
        offset = row * (hash_size + 1)
        for col in range(hash_size):
            bits.append("1" if pixels[offset + col] > pixels[offset + col + 1] else "0")
    return hex(int("".join(bits), 2))


def validate_all() -> int:
    db = SessionLocal()
    try:
        items = db.query(FoodItem).order_by(FoodItem.id.asc()).all()
    finally:
        db.close()

    total = len(items)
    missing_refs = []
    broken_paths = []
    non_photo_refs = []
    unreadable_files = []
    too_small = []
    url_to_names: dict[str, list[str]] = {}
    sha_to_names: dict[str, list[str]] = {}
    dhash_to_names: dict[str, list[str]] = {}

    for item in items:
        url = (item.image_url or "").strip()
        if not url:
            missing_refs.append((item.id, item.name))
            continue

        url_to_names.setdefault(url, []).append(item.name)

        if not url.startswith("/images/foods/") or url.lower().endswith(".svg"):
            non_photo_refs.append((item.id, item.name, url))
            continue

        disk_path = PUBLIC_DIR / url.lstrip("/")
        if not disk_path.exists() or not disk_path.is_file():
            broken_paths.append((item.id, item.name, str(disk_path)))
            continue

        file_bytes = disk_path.read_bytes()
        sha = hashlib.sha256(file_bytes).hexdigest()
        sha_to_names.setdefault(sha, []).append(item.name)

        try:
            with Image.open(disk_path) as im:
                im.verify()
            with Image.open(disk_path) as im:
                w, h = im.size
                fmt = im.format
                if fmt not in ("JPEG", "PNG", "WEBP"):
                    unreadable_files.append((item.id, item.name, f"Unsupported format: {fmt}"))
                elif w < 300 or h < 200:
                    too_small.append((item.id, item.name, f"{w}x{h}"))
                dh = compute_dhash(im)
                dhash_to_names.setdefault(dh, []).append(item.name)
        except Exception as exc:
            unreadable_files.append((item.id, item.name, str(exc)))

    dup_urls = {u: names for u, names in url_to_names.items() if len(names) > 1}
    dup_shas = {s: names for s, names in sha_to_names.items() if len(names) > 1}
    dup_dhashes = {d: names for d, names in dhash_to_names.items() if len(names) > 1}

    print("=== SmartFoodCourt Food Image Validation Report ===")
    print(f"Total database items checked : {total}")
    print(f"Images directory             : {FOODS_DIR}")
    print(f"Missing image_url            : {len(missing_refs)}")
    print(f"Non-photo / legacy SVG refs  : {len(non_photo_refs)}")
    print(f"Broken file paths            : {len(broken_paths)}")
    print(f"Unreadable / corrupt files   : {len(unreadable_files)}")
    print(f"Undersized (<300x200)        : {len(too_small)}")
    print(f"Duplicate URL assignments    : {len(dup_urls)}")
    print(f"Duplicate file bytes (SHA256): {len(dup_shas)}")
    print(f"Near-identical (dHash)       : {len(dup_dhashes)}")

    if missing_refs:
        print("\n[MISSING REFS]", missing_refs)
    if non_photo_refs:
        print("\n[NON-PHOTO REFS]", non_photo_refs[:20])
    if broken_paths:
        print("\n[BROKEN PATHS]", broken_paths[:20])
    if unreadable_files:
        print("\n[UNREADABLE FILES]", unreadable_files[:20])
    if too_small:
        print("\n[UNDERSIZED]", too_small[:20])
    if dup_urls:
        print("\n[DUPLICATE URLS]", dup_urls)
    if dup_shas:
        print("\n[DUPLICATE SHA256]", dup_shas)
    if dup_dhashes:
        print("\n[DUPLICATE DHASH]", dup_dhashes)

    failures = (
        len(missing_refs)
        + len(non_photo_refs)
        + len(broken_paths)
        + len(unreadable_files)
        + len(too_small)
        + len(dup_urls)
        + len(dup_shas)
        + len(dup_dhashes)
    )
    if total < 148:
        print(f"\nERROR: Expected at least 148 food items, found {total}.")
        return 1
    if failures > 0:
        print(f"\nVALIDATION FAILED with {failures} issue(s).")
        return 1

    print("\nVALIDATION PASSED: All 148 food items have valid, unique, local photographs!")
    return 0


if __name__ == "__main__":
    raise SystemExit(validate_all())
