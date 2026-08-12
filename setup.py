#!/usr/bin/env python3
"""
setup.py — One-time project setup script.
Run: python setup.py
"""
import os
import sys
import subprocess
import shutil

ROOT = os.path.dirname(os.path.abspath(__file__))


def run(cmd, cwd=None):
    print(f"  > {cmd}")
    result = subprocess.run(cmd, shell=True, cwd=cwd or ROOT)
    if result.returncode != 0:
        print(f"  [ERROR] Command failed: {cmd}")
        sys.exit(1)


def main():
    print("\n" + "="*55)
    print("  AI Smart Healthcare — Project Setup")
    print("="*55 + "\n")

    # 1. Check Python version
    ver = sys.version_info
    if ver.major < 3 or (ver.major == 3 and ver.minor < 9):
        print("[ERROR] Python 3.9+ required. Current:", sys.version)
        sys.exit(1)
    print(f"[OK] Python {ver.major}.{ver.minor}.{ver.micro}")

    # 2. Create virtual environment
    venv_path = os.path.join(ROOT, "venv")
    if not os.path.exists(venv_path):
        print("\n[1/4] Creating virtual environment…")
        run(f'"{sys.executable}" -m venv venv')
        print("[OK] venv created")
    else:
        print("[OK] venv already exists")

    # 3. Determine pip path
    if sys.platform == "win32":
        pip = os.path.join(ROOT, "venv", "Scripts", "pip")
    else:
        pip = os.path.join(ROOT, "venv", "bin", "pip")

    # 4. Install dependencies
    print("\n[2/4] Installing dependencies…")
    run(f'"{pip}" install --upgrade pip')
    run(f'"{pip}" install -r requirements.txt')
    print("[OK] Dependencies installed")

    # 5. Create .env if missing
    print("\n[3/4] Checking .env file…")
    env_path  = os.path.join(ROOT, ".env")
    env_ex    = os.path.join(ROOT, ".env.example")
    if not os.path.exists(env_path):
        shutil.copy(env_ex, env_path)
        print("[OK] .env created from .env.example")
        print("     ⚠  Open .env and set your GEMINI_API_KEY and SECRET_KEY")
    else:
        print("[OK] .env already exists")

    # 6. Ensure directories
    print("\n[4/4] Creating required directories…")
    dirs = [
        "backend/app/static/temp",
        "backend/app/static/uploads",
        "backend/app/static/reports",
        "backend/uploads",
        "backend/logs",
        "screenshots",
    ]
    for d in dirs:
        os.makedirs(os.path.join(ROOT, d), exist_ok=True)
    print("[OK] Directories ready")

    # Done
    activate = (
        r"venv\Scripts\activate" if sys.platform == "win32"
        else "source venv/bin/activate"
    )
    print("\n" + "="*55)
    print("  Setup complete!")
    print("="*55)
    print(f"\n  To start the app:")
    print(f"    {activate}")
    print(f"    python run.py")
    print(f"\n  Then open:  http://localhost:5000")
    print(f"\n  Demo login: admin@healthcare.np / admin123\n")


if __name__ == "__main__":
    main()
