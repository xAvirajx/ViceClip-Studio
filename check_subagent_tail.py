import json

with open(r'C:\Users\hp\.gemini\antigravity\brain\82a0dab8-17d4-481d-aa33-fa759020da7f\.system_generated\logs\transcript.jsonl', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for l in lines[-10:]:
    data = json.loads(l)
    print(f"=== STEP {data.get('step_index')} ({data.get('type')}) ===")
    if 'thinking' in data:
        print('THINKING:', data['thinking'][:400])
    if 'content' in data:
        print('CONTENT:', str(data['content'])[:400])
    if 'tool_calls' in data:
        for tc in data['tool_calls']:
            print('TOOL_CALL:', tc.get('name'), str(tc.get('args'))[:200])
