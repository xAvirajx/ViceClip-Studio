@echo off
start "" "C:\Program Files\Google\Chrome\Application\chrome.exe" --user-data-dir="%~dp0..\browser_profiles\instagram" --no-first-run --new-window "https://www.instagram.com/accounts/login/"
