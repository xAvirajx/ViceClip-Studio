@echo off
title Viral Clipping Studio - INSTAGRAM Login
echo ===================================================================
echo Logging in to INSTAGRAM...
echo Once you finish signing in, close this browser and return to Studio.
echo ===================================================================
start "" "C:\Program Files\Google\Chrome\Application\chrome.exe" --user-data-dir="C:\Users\hp\Desktop\Clipping\workspace\browser_profiles\instagram" --no-first-run --disable-blink-features=AutomationControlled "https://www.instagram.com/accounts/login/"
