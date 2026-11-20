import os
import yaml

TARGET_BASE = os.path.abspath('.agents')
TARGET_AGENTS = os.path.join(TARGET_BASE, 'agents')
TARGET_WORKFLOWS = os.path.join(TARGET_BASE, 'workflows')
TARGET_RULES = os.path.join(TARGET_BASE, 'rules')
REPOS_BASE = os.path.abspath('workspace/repo_imports')

# 1. Install Specialist Agents
agents_to_install = [
    {
        'src': os.path.join(REPOS_BASE, 'wshobson-agents', 'plugins', 'python-development', 'agents', 'python-pro.md'),
        'dest': os.path.join(TARGET_AGENTS, 'python-pro.md'),
        'name': 'python-pro',
        'desc': 'Master Python 3.12+ with modern features, async programming, performance optimization, and production-ready practices. Expert in uv, ruff, pydantic, and FastAPI.'
    },
    {
        'src': os.path.join(REPOS_BASE, 'wshobson-agents', 'plugins', 'debugging-toolkit', 'agents', 'debugger.md'),
        'dest': os.path.join(TARGET_AGENTS, 'debugger.md'),
        'name': 'debugger',
        'desc': 'Debugging specialist for errors, test failures, root cause analysis, stack traces, and unexpected runtime behavior.'
    },
    {
        'src': os.path.join(REPOS_BASE, 'wshobson-agents', 'plugins', 'comprehensive-review', 'agents', 'code-reviewer.md'),
        'dest': os.path.join(TARGET_AGENTS, 'code-reviewer.md'),
        'name': 'code-reviewer',
        'desc': 'Comprehensive code review specialist for quality, maintainability, architectural consistency, and security patterns.'
    },
    {
        'src': os.path.join(REPOS_BASE, 'everything-antigravity', 'agents', 'architect.md'),
        'dest': os.path.join(TARGET_AGENTS, 'architect.md'),
        'name': 'architect',
        'desc': 'Software architecture specialist for system design, scalability, service boundaries, and technical trade-off decisions.'
    },
    {
        'src': os.path.join(REPOS_BASE, 'everything-antigravity', 'agents', 'planner.md'),
        'dest': os.path.join(TARGET_AGENTS, 'planner.md'),
        'name': 'planner',
        'desc': 'Expert planning specialist for complex features, dependency mapping, risk assessment, and step-by-step implementation roadmaps.'
    }
]

for item in agents_to_install:
    with open(item['src'], 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Strip existing frontmatter
    body = content
    if content.startswith('---'):
        parts = content.split('---', 2)
        if len(parts) >= 3:
            body = parts[2]
            
    fm = {
        'name': item['name'],
        'description': item['desc'],
        'subagent': True
    }
    fm_str = yaml.dump(fm, default_flow_style=False).strip()
    full_content = f"---\n{fm_str}\n---\n{body.lstrip()}"
    with open(item['dest'], 'w', encoding='utf-8') as f:
        f.write(full_content)
    print(f"Installed agent: {item['name']}")

# 2. Install Workflows
workflows_to_install = [
    {
        'src': os.path.join(REPOS_BASE, 'catyyy-everything-antigravity', 'workflows', 'plan.md'),
        'dest': os.path.join(TARGET_WORKFLOWS, 'plan.md'),
        'name': 'plan',
        'desc': 'Restate requirements, assess risks, and create step-by-step implementation plan. Wait for user confirmation before coding.'
    },
    {
        'src': os.path.join(REPOS_BASE, 'catyyy-everything-antigravity', 'workflows', 'tdd.md'),
        'dest': os.path.join(TARGET_WORKFLOWS, 'tdd.md'),
        'name': 'tdd',
        'desc': 'Enforce test-driven development workflow. Scaffold interfaces, generate tests first, then implement minimal code to pass.'
    },
    {
        'src': os.path.join(REPOS_BASE, 'catyyy-everything-antigravity', 'workflows', 'e2e.md'),
        'dest': os.path.join(TARGET_WORKFLOWS, 'e2e.md'),
        'name': 'e2e',
        'desc': 'Generate and run end-to-end tests with Playwright. Creates test journeys, runs tests, captures screenshots/traces.'
    },
    {
        'src': os.path.join(REPOS_BASE, 'catyyy-everything-antigravity', 'workflows', 'code-review.md'),
        'dest': os.path.join(TARGET_WORKFLOWS, 'code-review.md'),
        'name': 'code-review',
        'desc': 'Comprehensive security and quality review of uncommitted git changes.'
    },
    {
        'src': os.path.join(REPOS_BASE, 'catyyy-everything-antigravity', 'workflows', 'orchestrate.md'),
        'dest': os.path.join(TARGET_WORKFLOWS, 'orchestrate.md'),
        'name': 'orchestrate',
        'desc': 'Sequential agent workflow for complex multi-step tasks.'
    }
]

for item in workflows_to_install:
    with open(item['src'], 'r', encoding='utf-8') as f:
        content = f.read()
    
    body = content
    if content.startswith('---'):
        parts = content.split('---', 2)
        if len(parts) >= 3:
            body = parts[2]
            
    fm = {
        'name': item['name'],
        'description': item['desc']
    }
    fm_str = yaml.dump(fm, default_flow_style=False).strip()
    full_content = f"---\n{fm_str}\n---\n{body.lstrip()}"
    with open(item['dest'], 'w', encoding='utf-8') as f:
        f.write(full_content)
    print(f"Installed workflow: {item['name']}")

# 3. Install Modular Rules
rules_to_install = [
    # Python rules
    {
        'src': os.path.join(REPOS_BASE, 'everything-antigravity', 'docs', 'rules', 'python', 'coding-style.md'),
        'dest': os.path.join(TARGET_RULES, 'python-coding-style.md'),
        'name': 'python-coding-style',
        'desc': 'Python coding standards, PEP 8 conventions, type annotations, and immutability practices.'
    },
    {
        'src': os.path.join(REPOS_BASE, 'everything-antigravity', 'docs', 'rules', 'python', 'patterns.md'),
        'dest': os.path.join(TARGET_RULES, 'python-patterns.md'),
        'name': 'python-patterns',
        'desc': 'Python architecture patterns, Protocol/duck typing, and dependency injection.'
    },
    {
        'src': os.path.join(REPOS_BASE, 'everything-antigravity', 'docs', 'rules', 'python', 'security.md'),
        'dest': os.path.join(TARGET_RULES, 'python-security.md'),
        'name': 'python-security',
        'desc': 'Python security practices, secret management, safe deserialization, and injection defense.'
    },
    {
        'src': os.path.join(REPOS_BASE, 'everything-antigravity', 'docs', 'rules', 'python', 'testing.md'),
        'dest': os.path.join(TARGET_RULES, 'python-testing.md'),
        'name': 'python-testing',
        'desc': 'Python testing requirements, pytest fixtures, mocks, and coverage thresholds.'
    },
    # TypeScript rules
    {
        'src': os.path.join(REPOS_BASE, 'everything-antigravity', 'docs', 'rules', 'typescript', 'coding-style.md'),
        'dest': os.path.join(TARGET_RULES, 'typescript-coding-style.md'),
        'name': 'typescript-coding-style',
        'desc': 'TypeScript and JavaScript coding conventions, strict types, and immutable state updates.'
    },
    {
        'src': os.path.join(REPOS_BASE, 'everything-antigravity', 'docs', 'rules', 'typescript', 'patterns.md'),
        'dest': os.path.join(TARGET_RULES, 'typescript-patterns.md'),
        'name': 'typescript-patterns',
        'desc': 'TypeScript design patterns, standardized API response formats, and error handling.'
    },
    {
        'src': os.path.join(REPOS_BASE, 'everything-antigravity', 'docs', 'rules', 'typescript', 'security.md'),
        'dest': os.path.join(TARGET_RULES, 'typescript-security.md'),
        'name': 'typescript-security',
        'desc': 'TypeScript security requirements, credential safety, and XSS/injection mitigation.'
    },
    {
        'src': os.path.join(REPOS_BASE, 'everything-antigravity', 'docs', 'rules', 'typescript', 'testing.md'),
        'dest': os.path.join(TARGET_RULES, 'typescript-testing.md'),
        'name': 'typescript-testing',
        'desc': 'TypeScript testing guidelines, unit tests, and Playwright end-to-end testing.'
    },
    # Catyyy general rules
    {
        'src': os.path.join(REPOS_BASE, 'catyyy-everything-antigravity', 'rules', 'security.md'),
        'dest': os.path.join(TARGET_RULES, 'security.md'),
        'name': 'security',
        'desc': 'Core mandatory security guidelines, zero hardcoded secrets, and OWASP prevention.'
    },
    {
        'src': os.path.join(REPOS_BASE, 'catyyy-everything-antigravity', 'rules', 'testing.md'),
        'dest': os.path.join(TARGET_RULES, 'testing.md'),
        'name': 'testing',
        'desc': 'Core testing methodology, 80%+ test coverage, unit, integration, and E2E requirements.'
    },
    {
        'src': os.path.join(REPOS_BASE, 'catyyy-everything-antigravity', 'rules', 'performance.md'),
        'dest': os.path.join(TARGET_RULES, 'performance.md'),
        'name': 'performance',
        'desc': 'Performance optimization standards, resource profiling, and compute budget efficiency.'
    },
    {
        'src': os.path.join(REPOS_BASE, 'catyyy-everything-antigravity', 'rules', 'patterns.md'),
        'dest': os.path.join(TARGET_RULES, 'patterns.md'),
        'name': 'patterns',
        'desc': 'General software architecture patterns, domain boundaries, and data layer abstractions.'
    },
    {
        'src': os.path.join(REPOS_BASE, 'catyyy-everything-antigravity', 'rules', 'coding-style.md'),
        'dest': os.path.join(TARGET_RULES, 'coding-style.md'),
        'name': 'coding-style',
        'desc': 'General coding style, immutability, type safety, and clean architecture conventions.'
    }
]

for item in rules_to_install:
    with open(item['src'], 'r', encoding='utf-8') as f:
        content = f.read()
    
    body = content
    if content.startswith('---'):
        parts = content.split('---', 2)
        if len(parts) >= 3:
            body = parts[2]
            
    fm = {
        'name': item['name'],
        'description': item['desc']
    }
    fm_str = yaml.dump(fm, default_flow_style=False).strip()
    full_content = f"---\n{fm_str}\n---\n{body.lstrip()}"
    with open(item['dest'], 'w', encoding='utf-8') as f:
        f.write(full_content)
    print(f"Installed rule: {item['name']}")

print("\nAll specialist agents, workflows, and modular rules installed successfully.")
