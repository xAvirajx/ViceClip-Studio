# TERMUX 24/7 CREATOR WATCHER SETUP GUIDE

Run ViceClip's creator monitoring 24/7 on an old Android phone using **Termux**. When a monitored creator goes live, your old phone will send a **Wake-on-LAN** magic packet to wake your editing laptop and start autonomous stream capture.

---

## 1. Prerequisites on Android Phone
1. Install **Termux** from [F-Droid](https://f-droid.org/en/packages/com.termux/) (avoid Google Play Store version as it is deprecated).
2. Install **Tailscale** from the Play Store on both your phone and laptop so they share a private mesh network (e.g. `100.x.y.z`).

---

## 2. Termux Installation (Run Inside Termux)

```bash
# 1. Update package repositories & install Python + Git
pkg update -y && pkg install -y python git

# 2. Prevent Android OS from sleeping the Termux process
termux-wake-lock

# 3. Clone or copy your ViceClip scripts repository
mkdir -p ~/viceclip
cd ~/viceclip

# Copy scripts/termux_247_watcher.py into ~/viceclip/termux_watcher.py
```

---

## 3. Configure Environment Variables

Edit or export your laptop's connection details:

```bash
# Your laptop's Tailscale IP address (or local Wi-Fi IP)
export LAPTOP_HOST="100.101.102.103"

# Port (default 8765 or fallback 8770)
export VICECLIP_PORT="8765"

# Your laptop's Wi-Fi / Ethernet MAC address (for Wake-on-LAN)
# (Find it on Windows PowerShell via: Get-NetAdapter | Select-Object Name, MacAddress)
export LAPTOP_MAC="34:17:EB:AA:BB:CC"

# Polling frequency in seconds (default 90)
export WATCHER_POLL_INTERVAL="90"
```

---

## 4. Run 24/7 in Background

```bash
# Run in background with persistent logging
nohup python ~/viceclip/termux_watcher.py > ~/viceclip/watcher.log 2>&1 &

# View live log anytime:
tail -f ~/viceclip/watcher.log
```

---

## 5. Enable Wake-on-LAN on Windows Laptop
1. Open **Device Manager** -> **Network adapters** -> Right-click your Ethernet / Wi-Fi adapter -> **Properties**.
2. Under **Power Management**, check:
   - `[x] Allow this device to wake the computer`
   - `[x] Only allow a magic packet to wake the computer`
3. Under **Advanced**, enable **Wake on Magic Packet**.
