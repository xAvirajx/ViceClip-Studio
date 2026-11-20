"""
Windows Desktop Pop-Up Notifications Engine
Provides native Windows 10/11 toast notifications via winotify with PowerShell fallback.
"""

import sys
import os
import subprocess
from pathlib import Path
from typing import Optional

from backend.config import READY_TO_UPLOAD_DIR


def _fallback_powershell_toast(title: str, message: str, launch_path: Optional[str] = None):
    """Fallback notification using PowerShell in case winotify encounters permissions issues."""
    try:
        clean_title = title.replace('"', '\\"').replace("'", "''")
        clean_msg = message.replace('"', '\\"').replace("'", "''")
        ps_script = f"""
        [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
        [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
        $template = @"
<toast>
    <visual>
        <binding template="ToastGeneric">
            <text>{clean_title}</text>
            <text>{clean_msg}</text>
        </binding>
    </visual>
    <audio src="ms-winsoundevent:Notification.Default"/>
</toast>
"@
        $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
        $xml.LoadXml($template)
        $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
        [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("ViralReelsGenerator").Show($toast)
        """
        subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5
        )
    except Exception:
        pass


def notify_batch_ready(total_clips: int, total_batches: int):
    """
    Triggers a Windows desktop pop-up notification when Director Agent finishes
    discovering all viral moments, notifying the user that batch selection is awaiting input.
    """
    title = "🎬 Viral Clips Discovered!"
    msg = f"Found {total_clips} Viral Clips ({total_batches} Batches of 3) — Waiting for your batch choice in terminal!"
    print(f"\n[Notification] 🔔 {title}: {msg}")

    try:
        from winotify import Notification, audio
        toast = Notification(
            app_id="ViralReelsGenerator",
            title=title,
            msg=msg,
            duration="short"
        )
        toast.set_audio(audio.Reminder, loop=False)
        toast.show()
    except Exception as e:
        _fallback_powershell_toast(title, msg)


def notify_reels_ready(count: int, folder_path: Optional[Path] = None):
    """
    Triggers a Windows desktop pop-up notification when rendering and Vision Critic QA finish,
    with a direct action button to open the ready_to_upload folder.
    """
    dest_dir = folder_path if folder_path else READY_TO_UPLOAD_DIR
    dest_str = str(dest_dir.resolve())
    title = "🚀 Viral Reels Ready to Upload!"
    msg = f"{count} Studio-Grade Hinglish Reel(s) verified & saved to ready_to_upload/."
    print(f"\n[Notification] 🔔 {title}: {msg}")

    try:
        from winotify import Notification, audio
        toast = Notification(
            app_id="ViralReelsGenerator",
            title=title,
            msg=msg,
            duration="long"
        )
        toast.set_audio(audio.SMS, loop=False)
        toast.add_actions(label="📂 Open Folder", launch=dest_str)
        toast.show()
    except Exception as e:
        _fallback_powershell_toast(title, msg, launch_path=dest_str)
