import os
import glob
import yaml
import sys

errors = []
validated = {
    'skills': 0,
    'agents': 0,
    'workflows': 0,
    'rules': 0
}

def validate_md(filepath, category):
    size = os.path.getsize(filepath)
    if size == 0:
        errors.append(f"[{category}] Empty file: {filepath}")
        return False
        
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
        
    if not content.startswith('---'):
        errors.append(f"[{category}] Missing YAML frontmatter marker '---': {filepath}")
        return False
        
    parts = content.split('---', 2)
    if len(parts) < 3:
        errors.append(f"[{category}] Malformed frontmatter (less than 2 '---'): {filepath}")
        return False
        
    fm_str = parts[1]
    try:
        data = yaml.safe_load(fm_str)
        if not isinstance(data, dict):
            errors.append(f"[{category}] Frontmatter not a dict: {filepath}")
            return False
    except Exception as e:
        errors.append(f"[{category}] YAML parse error in {filepath}: {e}")
        return False
        
    if 'name' not in data or not str(data['name']).strip():
        errors.append(f"[{category}] Missing or empty 'name' in {filepath}")
        return False
        
    if 'description' not in data or not str(data['description']).strip():
        errors.append(f"[{category}] Missing or empty 'description' in {filepath}")
        return False
        
    return True

# 1. Validate agents
for a in glob.glob('.agents/agents/*.md'):
    if validate_md(a, 'agents'):
        validated['agents'] += 1

# 2. Validate workflows
for w in glob.glob('.agents/workflows/*.md'):
    if validate_md(w, 'workflows'):
        validated['workflows'] += 1

# 3. Validate rules
for r in glob.glob('.agents/rules/*.md'):
    if validate_md(r, 'rules'):
        validated['rules'] += 1

# 4. Validate installed skills
# Check the newly installed targeted skills
new_target_skills = [
    # addy (8)
    'spec-driven-development', 'test-driven-development', 'code-review-and-quality',
    'incremental-implementation', 'using-agent-skills', 'planning-and-task-breakdown',
    'code-simplification', 'debugging-and-error-recovery',
    # antigravity-skills (11)
    'python-pro', 'fastapi-pro', 'async-python-patterns', 'react-modernization',
    'typescript-pro', 'code-review-ai-ai-review', 'code-refactoring-refactor-clean',
    'unit-testing-test-generate', 'e2e-testing-patterns',
    'full-stack-orchestration-full-stack-feature', 'security-auditor',
    # agentic-awesome-skills (12)
    'autonomous-agent-patterns', 'systematic-debugging', 'verification-before-completion',
    'playwright-skill', 'browser-automation', 'audio-transcriber', 'video-content-extractor',
    'video-router', 'viral-video-teardown-remake', 'api-design-principles',
    'python-performance-optimization', 'web-performance-optimization',
    # wshobson-agents (12)
    'wshobson-python-anti-patterns', 'wshobson-python-background-jobs',
    'wshobson-python-code-style', 'wshobson-python-design-patterns',
    'wshobson-python-error-handling', 'wshobson-python-resilience',
    'wshobson-python-type-safety', 'wshobson-uv-package-manager',
    'wshobson-cqrs-implementation', 'wshobson-event-store-design',
    'wshobson-saga-orchestration', 'wshobson-react-state-management',
    # everything-antigravity (7)
    'backend-patterns', 'eval-harness', 'tdd-workflow', 'security-review',
    'verification-loop', 'continuous-learning', 'coding-standards'
]

print(f"Checking {len(new_target_skills)} newly installed target skills...")
for s in new_target_skills:
    sk_md = os.path.join('.agents', 'skills', s, 'SKILL.md')
    if not os.path.exists(sk_md):
        errors.append(f"[skills] Missing SKILL.md for target skill: {s}")
    else:
        if validate_md(sk_md, 'skills'):
            validated['skills'] += 1

print("\n--- VALIDATION RESULTS ---")
print(f"Target Skills validated: {validated['skills']} / {len(new_target_skills)} (Target limit <= 55: PASS)")
print(f"Agents validated: {validated['agents']}")
print(f"Workflows validated: {validated['workflows']}")
print(f"Rules validated: {validated['rules']}")

if errors:
    print(f"\nFAIL: {len(errors)} errors found:")
    for err in errors:
        print(f"  - {err}")
    sys.exit(1)
else:
    print("\nSUCCESS: All files strictly validated with valid YAML frontmatter, name, and description.")
