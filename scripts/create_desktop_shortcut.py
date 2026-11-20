"""
scripts/create_desktop_shortcut.py
Creates a desktop shortcut for Viral Clipping Studio 3.0 on Windows 10 & 11.
"""

import os
import sys
import platform
import subprocess
from pathlib import Path

def create_desktop_shortcut():
    if platform.system() != "Windows":
        print("[Shortcut] Skipping: Not a Windows OS.")
        return False

    project_root = Path(__file__).resolve().parent.parent
    bat_target = project_root / "Start_Viral_Studio.bat"
    
    desktop_dir = Path(os.environ.get("USERPROFILE", "")) / "Desktop"
    if not desktop_dir.exists():
        desktop_dir = Path.home() / "Desktop"

    if not desktop_dir.exists():
        print(f"[Shortcut] Error: Desktop directory not found at {desktop_dir}")
        return False

    shortcut_path = desktop_dir / "Viral Clipping Studio.lnk"

    # Use PowerShell to create standard Windows shortcut (.lnk)
    ps_cmd = (
        f'$ws = New-Object -ComObject WScript.Shell; '
        f'$s = $ws.CreateShortcut("{shortcut_path}"); '
        f'$s.TargetPath = "{bat_target}"; '
        f'$s.WorkingDirectory = "{project_root}"; '
        f'$s.Description = "Viral Clipping Studio 3.0 - AI Video Repurposing"; '
        f'$s.Save()'
    )

    try:
        subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], check=True, timeout=10)
        print(f"[Shortcut] ✓ Desktop shortcut created successfully:")
        print(f"            {shortcut_path}")
        print(f"            Points to: {bat_target}")
        return True
    except Exception as e:
        print(f"[Shortcut] Failed to create desktop shortcut: {e}")
        return False

if __name__ == "__main__":
    create_desktop_shortcut()
