import os
import shutil
import re
import yaml

TARGET_BASE = os.path.abspath('.agents')
TARGET_SKILLS = os.path.join(TARGET_BASE, 'skills')
TARGET_AGENTS = os.path.join(TARGET_BASE, 'agents')
TARGET_WORKFLOWS = os.path.join(TARGET_BASE, 'workflows')
TARGET_RULES = os.path.join(TARGET_BASE, 'rules')

os.makedirs(TARGET_SKILLS, exist_ok=True)
os.makedirs(TARGET_AGENTS, exist_ok=True)
os.makedirs(TARGET_WORKFLOWS, exist_ok=True)
os.makedirs(TARGET_RULES, exist_ok=True)

REPOS_BASE = os.path.abspath('workspace/repo_imports')

def copy_skill(src_dir, dest_name, repo_label):
    dest_dir = os.path.join(TARGET_SKILLS, dest_name)
    if os.path.exists(dest_dir):
        shutil.rmtree(dest_dir)
    shutil.copytree(src_dir, dest_dir)
    
    # Ensure SKILL.md has valid name and description in YAML frontmatter
    skill_md = os.path.join(dest_dir, 'SKILL.md')
    if os.path.exists(skill_md):
        with open(skill_md, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Check if frontmatter exists
        if content.startswith('---'):
            parts = content.split('---', 2)
            if len(parts) >= 3:
                fm_text = parts[1]
                body = parts[2]
                try:
                    data = yaml.safe_load(fm_text) or {}
                except Exception:
                    data = {}
                if 'name' not in data or not data['name']:
                    data['name'] = dest_name
                if 'description' not in data or not data['description']:
                    data['description'] = f"Specialized skill {dest_name} for engineering and media workflows."
                # Format clean frontmatter
                new_fm = yaml.dump(data, default_flow_style=False).strip()
                new_content = f"---\n{new_fm}\n---{body}"
                with open(skill_md, 'w', encoding='utf-8') as f:
                    f.write(new_content)
        else:
            # Add frontmatter
            desc = f"Specialized skill {dest_name} for engineering and media workflows."
            lines = content.splitlines()
            for l in lines[:5]:
                if l.startswith('# '):
                    desc = l.replace('# ', '').strip()
                    break
            new_content = f"---\nname: {dest_name}\ndescription: {desc}\n---\n\n{content}"
            with open(skill_md, 'w', encoding='utf-8') as f:
                f.write(new_content)
    print(f"Installed skill [{repo_label}]: {dest_name}")

installed_per_repo = {
    'addy-agent-skills': [],
    'antigravity-skills': [],
    'agentic-awesome-skills': [],
    'wshobson-agents': [],
    'everything-antigravity': []
}

# 1. Addy agent skills (8 skills)
addy_base = os.path.join(REPOS_BASE, 'addy-agent-skills', 'skills')
addy_targets = [
    'spec-driven-development',
    'test-driven-development',
    'code-review-and-quality',
    'incremental-implementation',
    'using-agent-skills',
    'planning-and-task-breakdown',
    'code-simplification',
    'debugging-and-error-recovery'
]
for s in addy_targets:
    p = os.path.join(addy_base, s)
    if os.path.exists(p):
        copy_skill(p, s, 'addy-agent-skills')
        installed_per_repo['addy-agent-skills'].append(s)

# 2. Antigravity skills (11 skills)
antigravity_base = os.path.join(REPOS_BASE, 'antigravity-skills', 'skills')
antigravity_targets = [
    'python-pro',
    'fastapi-pro',
    'async-python-patterns',
    'react-modernization',
    'typescript-pro',
    'code-review-ai-ai-review',
    'code-refactoring-refactor-clean',
    'unit-testing-test-generate',
    'e2e-testing-patterns',
    'full-stack-orchestration-full-stack-feature',
    'security-auditor'
]
for s in antigravity_targets:
    p = os.path.join(antigravity_base, s)
    if os.path.exists(p):
        copy_skill(p, s, 'antigravity-skills')
        installed_per_repo['antigravity-skills'].append(s)

# 3. Agentic awesome skills (12 skills)
aas_base = os.path.join(REPOS_BASE, 'agentic-awesome-skills', 'skills')
aas_targets = [
    'autonomous-agent-patterns',
    'systematic-debugging',
    'verification-before-completion',
    'playwright-skill',
    'browser-automation',
    'audio-transcriber',
    'video-content-extractor',
    'video-router',
    'viral-video-teardown-remake',
    'api-design-principles',
    'python-performance-optimization',
    'web-performance-optimization'
]
for s in aas_targets:
    p = os.path.join(aas_base, s)
    if os.path.exists(p):
        copy_skill(p, s, 'agentic-awesome-skills')
        installed_per_repo['agentic-awesome-skills'].append(s)

# 4. Wshobson agents plugins (12 skills)
wshobson_base = os.path.join(REPOS_BASE, 'wshobson-agents', 'plugins')
wshobson_targets = [
    ('python-development', 'python-anti-patterns', 'wshobson-python-anti-patterns'),
    ('python-development', 'python-background-jobs', 'wshobson-python-background-jobs'),
    ('python-development', 'python-code-style', 'wshobson-python-code-style'),
    ('python-development', 'python-design-patterns', 'wshobson-python-design-patterns'),
    ('python-development', 'python-error-handling', 'wshobson-python-error-handling'),
    ('python-development', 'python-resilience', 'wshobson-python-resilience'),
    ('python-development', 'python-type-safety', 'wshobson-python-type-safety'),
    ('python-development', 'uv-package-manager', 'wshobson-uv-package-manager'),
    ('backend-development', 'cqrs-implementation', 'wshobson-cqrs-implementation'),
    ('backend-development', 'event-store-design', 'wshobson-event-store-design'),
    ('backend-development', 'saga-orchestration', 'wshobson-saga-orchestration'),
    ('frontend-mobile-development', 'react-state-management', 'wshobson-react-state-management')
]
for plugin, s, dest in wshobson_targets:
    p = os.path.join(wshobson_base, plugin, 'skills', s)
    if os.path.exists(p):
        copy_skill(p, dest, 'wshobson-agents')
        installed_per_repo['wshobson-agents'].append(dest)

# 5. Everything-antigravity & Catyyy (7 skills)
ea_base = os.path.join(REPOS_BASE, 'everything-antigravity', 'skills')
ea_targets = [
    'backend-patterns',
    'eval-harness',
    'tdd-workflow',
    'security-review',
    'verification-loop',
    'continuous-learning',
    'coding-standards'
]
for s in ea_targets:
    p = os.path.join(ea_base, s)
    if not os.path.exists(p):
        p = os.path.join(REPOS_BASE, 'catyyy-everything-antigravity', 'skills', s)
    if os.path.exists(p):
        copy_skill(p, s, 'everything-antigravity')
        installed_per_repo['everything-antigravity'].append(s)

print(f"\nTotal newly installed skills: {sum(len(v) for v in installed_per_repo.values())}")
