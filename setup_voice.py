"""Install the verified offline English speech model. Run with the server's Python."""
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent
NAME = "vosk-model-small-en-us-0.15"
DIGEST = "30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498"


def main():
    destination = ROOT / "models"
    destination.mkdir(exist_ok=True)
    if (destination / NAME / "am" / "final.mdl").is_file():
        print("Offline speech model ready.")
        return
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        archive = Path(tmp)/"model.zip"
        print("Downloading the offline English speech model (40 MB)…",flush=True)
        with urllib.request.urlopen("https://alphacephei.com/vosk/models/"+NAME+".zip", timeout=90) as source, archive.open("wb") as out:
            shutil.copyfileobj(source,out)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != DIGEST:
            raise ValueError("Speech model checksum mismatch. Run setup again.")
        with zipfile.ZipFile(archive) as z:
            z.extractall(tmp)
        os.replace(Path(tmp)/NAME,destination/NAME)
    print("Offline speech model ready.")


if __name__ == "__main__":
    main()
