"""Prepare the local runtime on first use, then open NEXORA."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import venv

from agent import Ollama
from nexora.mobile import host_name

ROOT = Path(__file__).resolve().parent


def prepare_environment():
    env = ROOT / ".venv"
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists():
        print("Creating NEXORA's Python environment…", flush=True)
        venv.EnvBuilder(with_pip=True).create(env)
    requirements = ROOT / "requirements-optional.txt"
    fingerprint = hashlib.sha256(requirements.read_bytes()).hexdigest()
    marker = env / ".nexora-requirements"
    if not marker.exists() or marker.read_text() != fingerprint:
        subprocess.run([python, "-m", "pip", "install", "-r", requirements], check=True)
        marker.write_text(fingerprint)
    if not os.environ.get("NEXORA_VOSK_MODEL"):
        subprocess.run([python, ROOT / "setup_voice.py"], check=True)
    return python


def prepare_model():
    client = Ollama()
    binary = shutil.which("ollama")
    try:
        models = client.models()
    except RuntimeError:
        if not binary:
            raise RuntimeError("Install Ollama from https://ollama.com/download and reopen NEXORA.")
        print("Starting the local Ollama service…", flush=True)
        subprocess.Popen([binary, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(30):
            time.sleep(1)
            try:
                models = client.models()
                break
            except RuntimeError:
                continue
        else:
            raise RuntimeError("Ollama did not start within 30 seconds. Open Ollama and retry.")
    if not models:
        if not binary:
            raise RuntimeError("Install a local model in the Ollama app, then reopen NEXORA.")
        print("Downloading qwen3:4b for local use. First launch can take several minutes.", flush=True)
        subprocess.run([binary, "pull", "qwen3:4b"], check=True)
        if not client.models():
            raise RuntimeError("Ollama did not report an installed local model.")
    print("Local model ready.", flush=True)


def main():
    args = sys.argv[1:]
    if args == ["--mobile-setup"]:
        host = input("Paste the Tailscale Serve host (including port, without https://): ").strip().lower()
        args = ["--mobile-host",host_name(host)]
    prepare_model()
    python = prepare_environment()
    return subprocess.call([python, ROOT / "server.py", *args])


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"NEXORA could not start: {error}")
