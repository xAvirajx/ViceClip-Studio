import os
import sys
import json
import urllib.request
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DOWNLOAD_DIR = BASE_DIR / "workspace" / "vsix_downloads"
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

EXTENSIONS = [
    {"namespace": "RooVeterinaryInc", "name": "roo-code-nightly"},
    {"namespace": "coderabbit", "name": "coderabbit-vscode"},
    {"namespace": "abhishekbhakat", "name": "ralph-loop-for-antigravity"},
]

def log(msg: str):
    print(f"[EXT-INSTALL] {msg}", flush=True)

def run_command(cmd_list):
    log(f"Running: {' '.join(cmd_list)}")
    res = subprocess.run(cmd_list, capture_output=True, text=True, shell=True)
    if res.stdout:
        print(res.stdout.strip())
    if res.stderr:
        print(res.stderr.strip(), file=sys.stderr)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed with exit code {res.returncode}")
    return res.stdout

def main():
    log("Step 3: Querying Open VSX Registry and downloading VSIX packages...")
    
    # Locate Antigravity CLI binary
    antigravity_cli = "antigravity.cmd"
    
    installed_files = []
    for ext in EXTENSIONS:
        ns = ext["namespace"]
        name = ext["name"]
        api_url = f"https://open-vsx.org/api/{ns}/{name}/latest"
        log(f"Querying Open VSX: {api_url}")
        
        req = urllib.request.Request(api_url, headers={"User-Agent": "AntigravityInstaller/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            
        version = data.get("version", "latest")
        download_url = data.get("files", {}).get("download")
        if not download_url:
            raise ValueError(f"No download URL found for {ns}.{name}")
            
        vsix_filename = f"{ns}.{name}-{version}.vsix"
        vsix_path = DOWNLOAD_DIR / vsix_filename
        
        log(f"Downloading {ns}.{name} v{version} from {download_url}...")
        urllib.request.urlretrieve(download_url, str(vsix_path))
        file_size_mb = vsix_path.stat().st_size / (1024 * 1024)
        log(f"Downloaded {vsix_filename} ({file_size_mb:.2f} MB)")
        
        log(f"Installing {vsix_filename} with {antigravity_cli} --install-extension...")
        run_command([antigravity_cli, "--install-extension", str(vsix_path)])
        installed_files.append(vsix_path)

    log("Cleaning up workspace/vsix_downloads/ folder...")
    for f in installed_files:
        try:
            f.unlink()
        except Exception as e:
            log(f"Warning: could not delete {f.name}: {e}")
    try:
        DOWNLOAD_DIR.rmdir()
    except Exception as e:
        log(f"Warning: could not remove {DOWNLOAD_DIR}: {e}")
        
    log("Listing installed extensions with antigravity --list-extensions:")
    out = run_command([antigravity_cli, "--list-extensions"])
    
    # Verify the 3 extensions
    lower_out = out.lower()
    assert "roo-code-nightly" in lower_out or "roo-cline" in lower_out, "Roo Code not found in installed extensions"
    assert "coderabbit-vscode" in lower_out, "coderabbit-vscode not found in installed extensions"
    assert "ralph-loop-for-antigravity" in lower_out, "ralph-loop-for-antigravity not found in installed extensions"
    log("✓ Successfully verified all 3 target extensions are installed in Antigravity!")

if __name__ == "__main__":
    main()
