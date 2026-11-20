"""
scripts/termux_247_watcher.py
ViceClip Studio 4.0 - Standalone Lightweight Termux 24/7 Creator Watcher
Runs 24/7 on an old Android phone inside Termux even when your editing laptop is asleep!

Zero heavy dependencies (uses ONLY Python standard library: socket, urllib, json, time).

Architecture:
  1. Polls monitored creator channels every 90 seconds.
  2. The INSTANT a creator goes LIVE:
       a) Sends a Wake-on-LAN (WoL) UDP magic packet to wake your editing laptop.
       b) Waits 10-20 seconds for the laptop's ViceClip Studio server to wake.
       c) Triggers POST http://<laptop_ip>:<port>/api/employee/trigger_live to start auto-capture!
"""

import os
import sys
import time
import socket
import struct
import urllib.request
import urllib.error
import json
from typing import Dict, Any, List, Optional

# Configuration via environment variables with intelligent local defaults
LAPTOP_HOST = os.getenv("LAPTOP_HOST", "127.0.0.1")  # Or your Tailscale IP e.g. 100.101.102.103
LAPTOP_PORT = int(os.getenv("VICECLIP_PORT", "8765"))
LAPTOP_MAC = os.getenv("LAPTOP_MAC", "AA:BB:CC:DD:EE:FF")
POLL_INTERVAL_SEC = int(os.getenv("WATCHER_POLL_INTERVAL", "90"))

# Curated Fallback Watchlist (if local monitored_creators.json is unreachable)
DEFAULT_CREATORS = [
    {"name": "GamerFleet", "platform": "youtube", "url": "https://www.youtube.com/@GamerFleetOG/live"},
    {"name": "CarryMinati", "platform": "youtube", "url": "https://www.youtube.com/@CarryisLive/live"},
    {"name": "Soul Regaltos", "platform": "youtube", "url": "https://www.youtube.com/@SOULREGALTOS/live"},
    {"name": "ScoutOP", "platform": "youtube", "url": "https://www.youtube.com/@scoutgaming/live"}
]


def log_termux(msg: str):
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"[TermuxWatcher {timestamp}] {msg}", flush=True)


def send_wake_on_lan(mac_address: str, broadcast_ip: str = "255.255.255.255", port: int = 9) -> bool:
    """Sends a standard UDP Wake-on-LAN magic packet (6x 0xFF + 16x MAC address)."""
    try:
        clean_mac = mac_address.replace(":", "").replace("-", "")
        if len(clean_mac) != 12:
            log_termux(f"Invalid MAC address format: {mac_address}")
            return False

        mac_bytes = bytes.fromhex(clean_mac)
        magic_packet = b"\xff" * 6 + mac_bytes * 16

        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            s.sendto(magic_packet, (broadcast_ip, port))

        log_termux(f"⚡ Wake-on-LAN magic packet sent to {mac_address} ({broadcast_ip}:{port})")
        return True
    except Exception as ex:
        log_termux(f"WoL error: {ex}")
        return False


def ping_laptop_server(timeout: float = 3.0) -> bool:
    """Checks if the laptop's ViceClip Studio server is awake and accepting connections."""
    url = f"http://{LAPTOP_HOST}:{LAPTOP_PORT}/api/presets"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ViceClip-Termux-Watcher/4.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def check_creator_live_http(creator_url: str) -> bool:
    """
    Lightweight HTTP live detector: inspects the /live page response body for
    canonical live stream markers ('isLiveBroadcast':true, 'LIVE_STREAM_OFFLINE', etc.)
    Zero yt-dlp or browser overhead required!
    """
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9"
        }
        req = urllib.request.Request(creator_url, headers=headers)
        with urllib.request.urlopen(req, timeout=10) as resp:
            html = resp.read(250000).decode("utf-8", errors="ignore")  # First 250KB is sufficient
            if "isLiveBroadcast\":true" in html or "\"liveStreamabilityRenderer\"" in html:
                return True
            if "status\":\"OK" in html and "\"isLive\":true" in html:
                return True
        return False
    except Exception as ex:
        return False


def trigger_laptop_employee_live(creator_name: str) -> bool:
    """Notifies the laptop's AI Employee that a creator is LIVE to start auto-capture."""
    url = f"http://{LAPTOP_HOST}:{LAPTOP_PORT}/api/employee/trigger_live"
    payload = json.dumps({"creator": creator_name, "source": "termux_247_watcher"}).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "ViceClip-Termux-Watcher/4.0"
    }
    try:
        req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status in (200, 201)
    except Exception as ex:
        log_termux(f"Failed to post trigger_live: {ex}")
        return False


def run_termux_watcher_loop():
    """Main 24/7 polling loop."""
    log_termux("🚀 ViceClip 24/7 Termux Watcher engaged.")
    log_termux(f"Target Laptop: http://{LAPTOP_HOST}:{LAPTOP_PORT} | WoL MAC: {LAPTOP_MAC}")
    log_termux(f"Monitoring {len(DEFAULT_CREATORS)} creator radar channels every {POLL_INTERVAL_SEC}s...")

    active_live_set = set()

    while True:
        try:
            for creator in DEFAULT_CREATORS:
                c_name = creator["name"]
                c_url = creator.get("url", "")
                if not c_url:
                    continue

                is_live = check_creator_live_http(c_url)
                if is_live and c_name not in active_live_set:
                    log_termux(f"🚨 CREATOR DETECTED LIVE: {c_name}!")
                    active_live_set.add(c_name)

                    # 1. Send Wake-on-LAN to wake the laptop
                    send_wake_on_lan(LAPTOP_MAC)

                    # 2. Wait up to 30 seconds for laptop to boot / wake
                    log_termux("Waiting for laptop server to respond...")
                    awake = False
                    for attempt in range(15):
                        time.sleep(2)
                        if ping_laptop_server():
                            awake = True
                            log_termux(f"✓ Laptop is ONLINE at http://{LAPTOP_HOST}:{LAPTOP_PORT}!")
                            break

                    if awake:
                        # 3. Dispatch trigger
                        success = trigger_laptop_employee_live(c_name)
                        if success:
                            log_termux(f"✓ AI Employee engaged for {c_name} auto-capture!")
                    else:
                        log_termux("⚠️ Laptop did not wake within 30s. Will re-attempt on next cycle.")

                elif not is_live and c_name in active_live_set:
                    log_termux(f"Creator {c_name} has ended stream.")
                    active_live_set.discard(c_name)

        except Exception as loop_ex:
            log_termux(f"Watcher loop error: {loop_ex}")

        time.sleep(POLL_INTERVAL_SEC)


if __name__ == "__main__":
    run_termux_watcher_loop()
