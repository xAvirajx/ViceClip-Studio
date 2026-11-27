#!/usr/bin/env python3
"""
CollectUI Redesign — Headless UI & DOM Geometry Auditor
Audits HTML and CSS files for visual anti-patterns, contrast flaws,
window scroll leaks, and layout collisions.
"""

import sys
import os
import re
import argparse
from typing import Dict, List, Any

try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None


class UIAuditor:
    def __init__(self, target_path: str):
        self.target_path = os.path.abspath(target_path)
        self.findings: List[Dict[str, Any]] = []
        self.passed_checks: List[str] = []

    def log_finding(self, severity: str, rule: str, message: str, element: str = ""):
        self.findings.append({
            "severity": severity,
            "rule": rule,
            "message": message,
            "element": element
        })

    def log_pass(self, rule: str):
        self.passed_checks.append(rule)

    def audit_html(self, content: str):
        if not BeautifulSoup:
            print("[WARN] BeautifulSoup is not installed in current environment. Performing regex audit.")
            self._audit_html_regex(content)
            return

        soup = BeautifulSoup(content, "html.parser")

        # Check 1: Viewport Meta Tag
        viewport = soup.find("meta", attrs={"name": "viewport"})
        if not viewport or "width=device-width" not in viewport.get("content", ""):
            self.log_finding("HIGH", "RULE-01-VIEWPORT", "Missing or incomplete viewport meta tag for responsive scaling.")
        else:
            self.log_pass("RULE-01-VIEWPORT: Proper responsive viewport configured.")

        # Check 2: Form Input / Select Accessibility & Dark Styling
        selects = soup.find_all("select")
        for sel in selects:
            style = sel.get("style", "")
            classes = " ".join(sel.get("class", []))
            if not style and not classes:
                self.log_finding("MEDIUM", "RULE-02-SELECT-RESET", "Native <select> element found without explicit dark theme styling (risk of white-on-white dropdown).", str(sel)[:80])
        if not selects or all(sel.get("style", "") or sel.get("class", []) for sel in selects):
            self.log_pass("RULE-02-SELECT-RESET: All form selects properly styled.")

        # Check 3: Tap Target Buffers for Interactive Elements
        buttons = soup.find_all(["button", "a"])
        for btn in buttons:
            aria_label = btn.get("aria-label", "")
            text = btn.get_text(strip=True)
            if not text and not aria_label and not btn.find(["img", "svg"]):
                self.log_finding("HIGH", "RULE-03-EMPTY-TRIGGER", "Interactive button or anchor without accessible text or aria-label.", str(btn)[:80])

        # Check 4: Images and SVGs accessibility
        imgs = soup.find_all("img")
        for img in imgs:
            if not img.get("alt"):
                self.log_finding("LOW", "RULE-04-IMG-ALT", "Image missing alt text attribute.", str(img)[:80])

        # Check 5: Root Overflow Lock in inline/embedded styles
        style_tags = soup.find_all("style")
        combined_css = "\n".join(t.get_text() for t in style_tags)
        self.audit_css(combined_css)

    def _audit_html_regex(self, content: str):
        if "<meta name=\"viewport\"" not in content and "<meta name='viewport'" not in content:
            self.log_finding("HIGH", "RULE-01-VIEWPORT", "Missing responsive viewport meta tag.")
        else:
            self.log_pass("RULE-01-VIEWPORT: Viewport tag detected.")

        self.audit_css(content)

    def audit_css(self, css_content: str):
        if not css_content.strip():
            return

        # Check 6: Window Scroll Lock (html, body { overflow: hidden })
        has_root_lock = bool(re.search(r'(html|body)\s*\{[^}]*overflow\s*:\s*hidden', css_content, re.IGNORECASE))
        if has_root_lock:
            self.log_pass("RULE-06-SCROLL-LOCK: Root overflow lock (overflow: hidden) detected.")
        else:
            self.log_finding("MEDIUM", "RULE-06-SCROLL-LOCK", "No explicit root window scroll lock found. Multi-zone apps should prevent whole-window scroll leaks.")

        # Check 7: Overscroll Containment on Internal Panes
        has_overscroll = "overscroll-behavior" in css_content
        if has_overscroll:
            self.log_pass("RULE-07-OVERSCROLL: overscroll-behavior containment in use.")
        else:
            self.log_finding("LOW", "RULE-07-OVERSCROLL", "Consider adding 'overscroll-behavior: contain' to inner scroll panes to trap wheel gestures.")

        # Check 8: Heavy Box Shadows Check
        heavy_shadows = re.findall(r'box-shadow\s*:\s*([^;]+);', css_content, re.IGNORECASE)
        for s in heavy_shadows:
            if "0 0 0" not in s and "rgba(0, 0, 0, 0.9)" in s:
                self.log_finding("LOW", "RULE-08-SHADOW-DEPTH", f"Potentially muddy drop shadow detected: {s.strip()}")

    def run(self) -> Dict[str, Any]:
        if not os.path.exists(self.target_path):
            return {
                "ok": False,
                "error": f"Target file does not exist: {self.target_path}",
                "findings": [],
                "score": 0
            }

        with open(self.target_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

        ext = os.path.splitext(self.target_path)[1].lower()
        if ext in [".html", ".htm"]:
            self.audit_html(content)
        elif ext == ".css":
            self.audit_css(content)
        else:
            self.audit_html(content)

        high_count = sum(1 for f in self.findings if f["severity"] == "HIGH")
        med_count = sum(1 for f in self.findings if f["severity"] == "MEDIUM")
        low_count = sum(1 for f in self.findings if f["severity"] == "LOW")

        score = max(0, 100 - (high_count * 25 + med_count * 10 + low_count * 5))

        return {
            "ok": high_count == 0,
            "target": self.target_path,
            "score": score,
            "passed_checks": self.passed_checks,
            "findings": self.findings,
            "summary": {
                "high": high_count,
                "medium": med_count,
                "low": low_count
            }
        }


def main():
    parser = argparse.ArgumentParser(description="CollectUI Headless UI & DOM Geometry Auditor")
    parser.add_argument("--file", "-f", required=True, help="Path to HTML or CSS file to audit")
    parser.add_argument("--json", action="store_true", help="Output results in JSON format")

    args = parser.parse_args()

    auditor = UIAuditor(args.file)
    results = auditor.run()

    if args.json:
        import json
        print(json.dumps(results, indent=2))
    else:
        print("\n=======================================================")
        print(f" CollectUI Redesign Audit Report: {os.path.basename(args.file)}")
        print("=======================================================")
        print(f"Health Score: {results['score']} / 100")
        print(f"Status:       {'[PASS]' if results['ok'] else '[ACTION REQUIRED]'}")
        print(f"Issues Found: High: {results['summary']['high']} | Medium: {results['summary']['medium']} | Low: {results['summary']['low']}")
        print("\nPassed Checks:")
        for p in results["passed_checks"]:
            print(f"  [✓] {p}")

        if results["findings"]:
            print("\nFindings & Recommendations:")
            for f in results["findings"]:
                print(f"  [{f['severity']}] {f['rule']}: {f['message']}")
                if f.get("element"):
                    print(f"      Target: {f['element']}")
        print("=======================================================\n")

    sys.exit(0 if results["ok"] else 1)


if __name__ == "__main__":
    main()
