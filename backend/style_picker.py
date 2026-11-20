"""
Interactive One-Click Browser Style Picker Engine
Serves a responsive glassmorphic dark-mode web grid of all 16 Studio Presets + Cloned Styles,
opens the browser for 1-click selection, shuts down automatically, and continues pipeline.
"""

import sys
import json
import socket
import webbrowser
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from typing import Optional, List, Dict, Any

from backend.config import WORKSPACE_DIR
from backend.presets import list_all_presets, get_preset, StudioPresetConfig, BRAND_PRESET_PATH


STYLE_PICKER_HTML_PATH = WORKSPACE_DIR / "style_picker.html"


def find_free_port(start_port: int = 8765) -> int:
    """Finds an available TCP port starting from start_port."""
    for p in range(start_port, start_port + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", p)) != 0:
                return p
    return 8765


def generate_style_picker_html(presets: List[StudioPresetConfig], selected_id: str = "bold_hook") -> Path:
    """Generates a responsive studio-grade dark-mode HTML file."""
    WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)

    cards_html = []
    for p in presets:
        is_active = p.id == selected_id
        is_brand = p.id == "your_brand"
        badge = "✨ CUSTOM CLONED" if p.is_custom and not is_brand else ("🎨 BRAND CONFIG" if is_brand else "PRESET")

        primitives_badges = "".join(
            f'<span class="primitive-tag">{prim.replace("_", " ").title()}</span>'
            for prim in p.motion_primitives[:3]
        )

        card = f"""
        <div class="preset-card {'active' if is_active else ''}" data-id="{p.id}" onclick="selectPreset('{p.id}')">
            <div class="card-header">
                <span class="badge { 'badge-custom' if p.is_custom else '' }">{badge}</span>
                <span class="canvas-tag">{p.canvas_mode.replace('_', ' ').upper()}</span>
            </div>
            <div class="preview-box" style="background-color: {p.color_palette.background};">
                <div class="preview-inner" style="
                    border-radius: {min(p.card_style.border_radius, 14)}px;
                    border: {p.card_style.border if p.card_style.border != 'none' else '1px solid rgba(255,255,255,0.1)'};
                    background: {p.card_style.box_shadow};
                ">
                    <span class="sample-text" style="
                        font-family: {p.font_pairing.headline_font}, sans-serif;
                        color: {p.color_palette.text};
                    ">
                        VIRAL <span style="color: {p.active_word_style.color}; background: {p.active_word_style.bg_highlight_color or 'transparent'}; padding: 2px 6px; border-radius: 4px;">REEL</span>
                    </span>
                </div>
            </div>
            <div class="card-body">
                <h3 class="preset-title">{p.name}</h3>
                <p class="preset-desc">{p.tagline}</p>
                <div class="swatches">
                    <span class="swatch" style="background-color: {p.color_palette.primary};" title="Primary"></span>
                    <span class="swatch" style="background-color: {p.color_palette.accent};" title="Accent"></span>
                    <span class="swatch" style="background-color: {p.active_word_style.color};" title="Highlight"></span>
                    <span class="swatch" style="background-color: {p.color_palette.background};" title="Background"></span>
                </div>
                <div class="font-info">
                    <span>🔤 {p.font_pairing.headline_font} + {p.font_pairing.body_font}</span>
                </div>
                <div class="primitives-list">
                    {primitives_badges}
                </div>
            </div>
            <button class="select-btn" onclick="applyPreset(event, '{p.id}')">Apply {p.name}</button>
        </div>
        """
        cards_html.append(card)

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Studio Multi-Layout Style Picker</title>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&family=Montserrat:wght@700;900&family=Playfair+Display:wght@700&family=Poppins:wght@700;900&family=Cinzel:wght@700;900&family=Caveat:wght@700&display=swap" rel="stylesheet">
    <style>
        :root {{
            --bg: #090D16;
            --surface: rgba(17, 24, 39, 0.85);
            --surface-border: rgba(255, 255, 255, 0.12);
            --primary: #FFE600;
            --accent: #00F0FF;
            --text: #F8FAFC;
            --text-muted: #94A3B8;
        }}
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            background-color: var(--bg);
            color: var(--text);
            font-family: 'Inter', sans-serif;
            padding: 40px 30px;
            min-height: 100vh;
            background-image: radial-gradient(circle at 50% 0%, rgba(0, 240, 255, 0.08) 0%, transparent 60%);
        }}
        .header {{
            text-align: center;
            max-width: 800px;
            margin: 0 auto 40px;
        }}
        .header h1 {{
            font-family: 'Montserrat', sans-serif;
            font-size: 42px;
            font-weight: 900;
            letter-spacing: -0.02em;
            margin-bottom: 10px;
            background: linear-gradient(135deg, #FFFFFF 0%, #00F0FF 50%, #FFE600 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }}
        .header p {{
            font-size: 18px;
            color: var(--text-muted);
            line-height: 1.5;
        }}
        .grid {{
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
            gap: 24px;
            max-width: 1440px;
            margin: 0 auto;
        }}
        .preset-card {{
            background: var(--surface);
            border: 1.5px solid var(--surface-border);
            border-radius: 20px;
            padding: 20px;
            display: flex;
            flex-direction: column;
            cursor: pointer;
            transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
            backdrop-filter: blur(16px);
            position: relative;
        }}
        .preset-card:hover {{
            transform: translateY(-6px);
            border-color: rgba(0, 240, 255, 0.5);
            box-shadow: 0 20px 40px rgba(0, 0, 0, 0.6), 0 0 25px rgba(0, 240, 255, 0.2);
        }}
        .preset-card.active {{
            border-color: var(--primary);
            box-shadow: 0 0 30px rgba(255, 230, 0, 0.35);
        }}
        .card-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 14px;
        }}
        .badge {{
            font-size: 11px;
            font-weight: 800;
            padding: 4px 10px;
            border-radius: 20px;
            background: rgba(255, 255, 255, 0.1);
            color: #E2E8F0;
            letter-spacing: 0.08em;
        }}
        .badge-custom {{
            background: linear-gradient(135deg, #FF0077, #7000FF);
            color: #FFFFFF;
        }}
        .canvas-tag {{
            font-size: 11px;
            font-weight: 700;
            color: var(--text-muted);
            letter-spacing: 0.05em;
        }}
        .preview-box {{
            height: 140px;
            border-radius: 12px;
            display: flex;
            justify-content: center;
            align-items: center;
            margin-bottom: 16px;
            overflow: hidden;
            box-shadow: inset 0 0 20px rgba(0, 0, 0, 0.5);
            position: relative;
        }}
        .preview-inner {{
            padding: 14px 22px;
            background: rgba(0, 0, 0, 0.65);
            border-radius: 8px;
        }}
        .sample-text {{
            font-size: 20px;
            font-weight: 900;
            letter-spacing: 0.05em;
        }}
        .preset-title {{
            font-size: 20px;
            font-weight: 800;
            margin-bottom: 6px;
            color: #FFFFFF;
        }}
        .preset-desc {{
            font-size: 13px;
            color: var(--text-muted);
            line-height: 1.4;
            height: 48px;
            overflow: hidden;
            text-overflow: ellipsis;
            margin-bottom: 14px;
        }}
        .swatches {{
            display: flex;
            gap: 8px;
            margin-bottom: 12px;
        }}
        .swatch {{
            width: 22px;
            height: 22px;
            border-radius: 50%;
            border: 1px solid rgba(255, 255, 255, 0.2);
            box-shadow: 0 2px 5px rgba(0,0,0,0.4);
        }}
        .font-info {{
            font-size: 12px;
            color: #CBD5E1;
            margin-bottom: 12px;
            font-weight: 600;
        }}
        .primitives-list {{
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
            margin-bottom: 16px;
        }}
        .primitive-tag {{
            font-size: 10px;
            font-weight: 700;
            padding: 3px 8px;
            background: rgba(0, 240, 255, 0.12);
            color: #38BDF8;
            border-radius: 4px;
        }}
        .select-btn {{
            width: 100%;
            padding: 12px 18px;
            background: rgba(255, 255, 255, 0.08);
            color: #FFFFFF;
            border: 1px solid var(--surface-border);
            border-radius: 10px;
            font-weight: 700;
            font-size: 14px;
            cursor: pointer;
            transition: all 0.2s;
            margin-top: auto;
        }}
        .preset-card:hover .select-btn, .select-btn:hover {{
            background: var(--primary);
            color: #0B0F19;
            border-color: var(--primary);
        }}
        .toast {{
            position: fixed;
            bottom: 30px;
            left: 50%;
            transform: translateX(-50%);
            background: #10B981;
            color: #FFFFFF;
            padding: 16px 32px;
            border-radius: 50px;
            font-weight: 800;
            font-size: 16px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.5);
            display: none;
            z-index: 100;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>Studio Visual Style Picker</h1>
        <p>Choose from 16 Master-Class Layout Presets or your custom cloned reference styles. Click any preset to instantly apply it to your video render.</p>
    </div>

    <div class="grid">
        {"".join(cards_html)}
    </div>

    <div id="toast" class="toast">✓ Style Selected! Continuing pipeline...</div>

    <script>
        function selectPreset(presetId) {{
            document.querySelectorAll('.preset-card').forEach(c => c.classList.remove('active'));
            const card = document.querySelector(`[data-id="${{presetId}}"]`);
            if (card) card.classList.add('active');
        }}

        function applyPreset(event, presetId) {{
            event.stopPropagation();
            selectPreset(presetId);
            
            const toast = document.getElementById('toast');
            toast.style.display = 'block';

            fetch('/select', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify({{ preset: presetId }})
            }}).then(res => {{
                setTimeout(() => {{
                    window.close();
                }}, 600);
            }}).catch(err => {{
                console.error('Selection post failed:', err);
            }});
        }}
    </script>
</body>
</html>
"""
    with open(STYLE_PICKER_HTML_PATH, "w", encoding="utf-8") as f:
        f.write(html_content)

    return STYLE_PICKER_HTML_PATH


class StylePickerServer:
    """Lightweight local webserver listening for 1-click style choice."""
    def __init__(self, port: int, default_preset: str = "bold_hook"):
        self.port = port
        self.chosen_preset = default_preset
        self.server: Optional[HTTPServer] = None
        self.done_event = threading.Event()

    def run(self) -> str:
        handler = self._create_handler()
        self.server = HTTPServer(("127.0.0.1", self.port), handler)
        print(f"[StylePicker] Local interactive style server running at http://127.0.0.1:{self.port}...")

        # Run server in separate thread
        server_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        server_thread.start()

        # Open in default browser
        webbrowser.open(f"http://127.0.0.1:{self.port}")

        # Wait for selection or timeout after 180s
        self.done_event.wait(timeout=180.0)

        # Cleanup
        try:
            self.server.shutdown()
        except Exception:
            pass

        return self.chosen_preset

    def _create_handler(self):
        server_instance = self

        class StylePickerHTTPHandler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass  # Silence standard HTTP logs

            def do_GET(self):
                if self.path in ("/", "/index.html", "/style_picker.html"):
                    if STYLE_PICKER_HTML_PATH.exists():
                        with open(STYLE_PICKER_HTML_PATH, "rb") as f:
                            content = f.read()
                        self.send_response(200)
                        self.send_header("Content-Type", "text/html; charset=utf-8")
                        self.send_header("Content-Length", str(len(content)))
                        self.end_headers()
                        self.wfile.write(content)
                    else:
                        self.send_error(404, "style_picker.html not generated")
                else:
                    self.send_error(404)

            def do_POST(self):
                if self.path == "/select":
                    try:
                        content_len = int(self.headers.get("Content-Length", 0))
                        body = self.rfile.read(content_len).decode("utf-8")
                        data = json.loads(body)
                        preset = data.get("preset")
                        if preset:
                            server_instance.chosen_preset = preset
                            print(f"[StylePicker] ✓ User selected preset: '{preset}'")
                        self.send_response(200)
                        self.send_header("Content-Type", "application/json")
                        self.end_headers()
                        self.wfile.write(b'{"status":"ok"}')
                    except Exception as e:
                        self.send_error(500, str(e))
                    finally:
                        server_instance.done_event.set()
                else:
                    self.send_error(404)

        return StylePickerHTTPHandler


def prompt_style_selection(
    default_style: str = "bold_hook",
    auto_style: bool = False
) -> StudioPresetConfig:
    """
    Launches the interactive browser style picker unless auto_style or non-interactive environment.
    Returns the chosen StudioPresetConfig.
    """
    presets = list_all_presets()

    if auto_style or not sys.stdin.isatty():
        print(f"[StylePicker] Automated run: Using preset '{default_style}'.")
        return get_preset(default_style)

    generate_style_picker_html(presets, selected_id=default_style)
    port = find_free_port(8765)
    picker_server = StylePickerServer(port=port, default_preset=default_style)

    print(f"\n🎨 Opening Browser Style Picker at http://127.0.0.1:{port}...")
    chosen_id = picker_server.run()
    return get_preset(chosen_id)
