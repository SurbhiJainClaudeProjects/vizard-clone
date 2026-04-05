"""
Run this once to download the required fonts from Google Fonts.
Usage: python download_fonts.py
"""
import os
import urllib.request

FONTS_DIR = os.path.join(os.path.dirname(__file__), "fonts")
os.makedirs(FONTS_DIR, exist_ok=True)

FONTS = [
    (
        "Montserrat-Bold.ttf",
        "https://github.com/JulietaUla/Montserrat/raw/master/fonts/ttf/Montserrat-Bold.ttf",
    ),
    (
        "Anton-Regular.ttf",
        "https://github.com/google/fonts/raw/main/ofl/anton/Anton-Regular.ttf",
    ),
    (
        "Poppins-Regular.ttf",
        "https://github.com/google/fonts/raw/main/ofl/poppins/Poppins-Regular.ttf",
    ),
    (
        "BebasNeue-Regular.ttf",
        "https://github.com/google/fonts/raw/main/ofl/bebasneue/BebasNeue-Regular.ttf",
    ),
]

headers = {"User-Agent": "Mozilla/5.0"}

for filename, url in FONTS:
    dest = os.path.join(FONTS_DIR, filename)
    if os.path.exists(dest):
        print(f"  [skip] {filename} already exists")
        continue
    print(f"  Downloading {filename}...")
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req) as response, open(dest, "wb") as out:
            out.write(response.read())
        print(f"  [ok]   {filename}")
    except Exception as e:
        print(f"  [fail] {filename}: {e}")

print("\nDone. Fonts saved to ./fonts/")
