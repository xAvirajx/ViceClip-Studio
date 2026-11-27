"""
scripts/tray_launcher.py
Viral Clipping Studio 3.0 - Windows 10 & 11 Native Desktop System Tray Launcher

Runs as a normal user-controlled desktop application (interactive desktop session).
Features:
  - Single-instance Win32 Mutex guard (opens dashboard if clicked twice)
  - Manages backend/studio_server.py as a clean desktop child process
  - Ensures port 8770 is never blocked by stale orphaned processes
  - System Tray icon (Pystray + Pillow) with live status
  - Menu:
      • Open Studio Dashboard (default action / double click)
      • Restart Studio Server
      • Toggle Start with Windows (%APPDATA%\\...\\Startup)
      • Quit Completely (clean process teardown)
"""

import os
import sys
import time
import socket
import platform
import ctypes
import threading
import subprocess
import webbrowser
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw

# Ensure Windows OS
if platform.system() != "Windows":
    print("[TrayLauncher] Warning: Designed for Windows 10 and Windows 11.")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PYTHON_EXE = PROJECT_ROOT / ".venv" / "Scripts" / "python.exe"
if not PYTHON_EXE.exists():
    PYTHON_EXE = Path(sys.executable)

STUDIO_URL = "http://127.0.0.1:8770"
MUTEX_NAME = "ViralClippingStudioMutex_8770"

STARTUP_DIR = Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
STARTUP_SHORTCUT = STARTUP_DIR / "Viral Clipping Studio.lnk"


# ==============================================================================
# SINGLE INSTANCE MUTEX GUARD
# ==============================================================================
_mutex_handle = None

def acquire_single_instance_mutex() -> bool:
    """
    Creates a named Windows mutex. If already running, returns False so the caller
    can open the browser and exit cleanly without crashing on a port conflict.
    """
    global _mutex_handle
    if platform.system() != "Windows":
        return True

    try:
        kernel32 = ctypes.windll.kernel32
        mutex = kernel32.CreateMutexW(None, True, MUTEX_NAME)
        last_error = kernel32.GetLastError()
        if last_error == 183:  # ERROR_ALREADY_EXISTS
            return False
        _mutex_handle = mutex
        return True
    except Exception as e:
        print(f"[TrayLauncher] Mutex check warning: {e}")
        return True


# ==============================================================================
# PORT & PROCESS HYGIENE
# ==============================================================================
def is_port_in_use(port: int = 8770) -> bool:
    """Checks if port 8770 is currently open and listening."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.6)
        return s.connect_ex(("127.0.0.1", port)) == 0


def kill_port_listener(port: int = 8770):
    """
    Kills any stale orphaned process listening on port 8770 to prevent WinError 10048.
    """
    try:
        cmd = f'powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort {port} -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess"'
        res = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=5)
        pids = set()
        for line in res.stdout.strip().splitlines():
            line = line.strip()
            if line.isdigit():
                pid = int(line)
                if pid > 0 and pid != os.getpid():
                    pids.add(pid)

        for pid in pids:
            print(f"[TrayLauncher] Terminating stale process on port {port} (PID: {pid})...")
            subprocess.run(f"taskkill /F /PID {pid}", shell=True, capture_output=True)
    except Exception as e:
        print(f"[TrayLauncher] Port hygiene note: {e}")


# ==============================================================================
# STARTUP SHORTCUT MANAGEMENT
# ==============================================================================
def is_startup_enabled() -> bool:
    """Checks if the startup shortcut exists in the user's Startup folder."""
    return STARTUP_SHORTCUT.exists()


def set_startup_enabled(enable: bool) -> bool:
    """
    Adds or removes the startup shortcut in %APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\Startup.
    No administrator privileges required.
    """
    try:
        if enable:
            STARTUP_DIR.mkdir(parents=True, exist_ok=True)
            bat_target = PROJECT_ROOT / "Start_Viral_Studio.bat"
            ps_script = (
                f'$ws = New-Object -ComObject WScript.Shell; '
                f'$s = $ws.CreateShortcut("{STARTUP_SHORTCUT}"); '
                f'$s.TargetPath = "{bat_target}"; '
                f'$s.WorkingDirectory = "{PROJECT_ROOT}"; '
                f'$s.Description = "Viral Clipping Studio 3.0"; '
                f'$s.Save()'
            )
            subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], check=True, timeout=10)
            print(f"[TrayLauncher] Startup shortcut installed: {STARTUP_SHORTCUT}")
            return True
        else:
            if STARTUP_SHORTCUT.exists():
                STARTUP_SHORTCUT.unlink()
                print(f"[TrayLauncher] Startup shortcut removed.")
            return False
    except Exception as e:
        print(f"[TrayLauncher] Error updating startup shortcut: {e}")
        return is_startup_enabled()


# ==============================================================================
# TRAY ICON GENERATION (PIL)
# ==============================================================================
def create_tray_icon_image(is_running: bool = True) -> Image.Image:
    """
    Generates a high-contrast 64x64 icon with dark studio canvas,
    vibrant cyan/emerald play glyph, and a live server status indicator.
    """
    size = (64, 64)
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 1. Dark Studio Rounded Base
    bg_color = (12, 17, 29, 255)
    draw.rounded_rectangle((2, 2, 62, 62), radius=14, fill=bg_color, outline=(34, 45, 68, 255), width=2)

    # 2. Sleek Play / Studio Glyph (Cyan Gradient Accent)
    play_color = (0, 229, 255, 255) if is_running else (140, 150, 165, 255)
    draw.polygon([(22, 16), (46, 32), (22, 48)], fill=play_color)

    # 3. Status Indicator Dot in Lower Right
    status_color = (16, 185, 129, 255) if is_running else (239, 68, 68, 255)  # Green or Red
    draw.ellipse((46, 46, 58, 58), fill=status_color, outline=(12, 17, 29, 255), width=2)

    return img


# ==============================================================================
# STUDIO PROCESS CONTROLLER
# ==============================================================================
class StudioController:
    """Controls the background studio server process with zero orphan guarantees."""

    def __init__(self):
        self.process: Optional[subprocess.Popen] = None
        self.lock = threading.Lock()
        self.is_shutting_down = False

    def start_server(self):
        with self.lock:
            if self.process and self.process.poll() is None:
                print("[StudioController] Server is already running.")
                return

            # Clean port before binding
            if is_port_in_use(8770):
                kill_port_listener(8770)
                time.sleep(0.5)

            cmd = [str(PYTHON_EXE), "backend/studio_server.py"]
            print(f"[StudioController] Spawning studio server: {' '.join(cmd)}")

            # Normal desktop child process (interactive session)
            self.process = subprocess.Popen(
                cmd,
                cwd=str(PROJECT_ROOT),
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if platform.system() == "Windows" else 0
            )

    def stop_server(self):
        with self.lock:
            if self.process:
                print("[StudioController] Terminating studio server...")
                try:
                    self.process.terminate()
                    self.process.wait(timeout=3)
                except Exception:
                    try:
                        self.process.kill()
                    except Exception:
                        pass
                self.process = None

            # Final port hygiene check
            kill_port_listener(8770)

    def restart_server(self):
        print("[StudioController] Restarting studio server...")
        self.stop_server()
        time.sleep(1.0)
        self.start_server()

    def is_alive(self) -> bool:
        if self.process and self.process.poll() is None:
            return True
        return is_port_in_use(8770)


# ==============================================================================
# MAIN TRAY APPLICATION
# ==============================================================================
def main():
    # 1. Single Instance Check
    if not acquire_single_instance_mutex():
        print("[TrayLauncher] Viral Clipping Studio is already running! Focusing dashboard in browser...")
        webbrowser.open(STUDIO_URL)
        sys.exit(0)

    import pystray
    from pystray import MenuItem as item, Menu

    controller = StudioController()
    controller.start_server()

    # Wait briefly for server to bind port, then open dashboard
    def _open_initial_dashboard():
        time.sleep(1.2)
        webbrowser.open(STUDIO_URL)

    threading.Thread(target=_open_initial_dashboard, daemon=True).start()

    # Menu Callbacks
    def on_open_dashboard(icon, item):
        webbrowser.open(STUDIO_URL)

    def on_restart(icon, item):
        controller.restart_server()
        icon.icon = create_tray_icon_image(is_running=True)

    def on_toggle_startup(icon, item):
        new_state = not is_startup_enabled()
        set_startup_enabled(new_state)

    def on_quit(icon, item):
        print("[TrayLauncher] Quitting Viral Clipping Studio completely...")
        controller.is_shutting_down = True
        controller.stop_server()
        icon.stop()

    tray_menu = Menu(
        item("Open Studio Dashboard", on_open_dashboard, default=True),
        item("Restart Studio Server", on_restart),
        item("Start with Windows", on_toggle_startup, checked=lambda item: is_startup_enabled()),
        Menu.SEPARATOR,
        item("Quit Completely", on_quit)
    )

    icon = pystray.Icon(
        name="ViralClippingStudio",
        icon=create_tray_icon_image(is_running=True),
        title="Viral Clipping Studio 4.0 (127.0.0.1:8770)",
        menu=tray_menu
    )

    # Background Health Monitor Thread
    def _health_watcher():
        while not controller.is_shutting_down:
            time.sleep(3.0)
            if not controller.is_shutting_down:
                alive = controller.is_alive()
                if alive:
                    icon.title = "Viral Clipping Studio 4.0 (Running on :8770)"
                else:
                    icon.title = "Viral Clipping Studio 4.0 (Server Stopped)"

    watcher_thread = threading.Thread(target=_health_watcher, daemon=True, name="TrayHealthWatcher")
    watcher_thread.start()

    print("[TrayLauncher] System tray initialized. Running interactive event loop...")
    try:
        icon.run()
    finally:
        controller.stop_server()


if __name__ == "__main__":
    main()
