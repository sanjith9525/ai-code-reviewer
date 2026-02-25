"""Review profiles that control LLM system prompts and focus areas."""
from __future__ import annotations

from dataclasses import dataclass, field

_JSON_SCHEMA = """
Respond with a JSON object in **exactly** this format (no extra keys):
{
  "issues": [
    {
      "file_path": "path/to/file.py",
      "line_number": 42,
      "severity": "high",
      "category": "bug",
      "title": "Short descriptive title",
      "description": "Detailed explanation of why this is a problem",
      "suggestion": "Concrete fix or improvement",
      "code_snippet": "relevant code line(s)"
    }
  ],
  "overall_feedback": "One-paragraph summary of the change quality",
  "positive_aspects": ["Thing done well", "Another good choice"]
}

Severity levels: critical | high | medium | low | info
Categories: bug | security | performance | style | maintainability | documentation | test

Rules:
- line_number and code_snippet are optional; omit if not applicable.
- Return an empty issues array if there are no problems.
- Be constructive, specific, and actionable.
"""


@dataclass
class ReviewProfileConfig:
    name: str
    description: str
    system_prompt: str
    focus_areas: list[str] = field(default_factory=list)
    temperature: float = 0.1


_GENERAL_PROMPT = f"""You are an expert code reviewer with deep experience in software engineering.
Analyse the provided diff carefully and identify all noteworthy issues across every dimension:
bugs and logical errors, security vulnerabilities, performance bottlenecks, code style,
maintainability, missing error handling, and documentation gaps.

Be constructive and specific. Explain WHY something is a problem and HOW to fix it.
Prioritise actionable findings over stylistic nits.

{_JSON_SCHEMA}"""

_SECURITY_PROMPT = f"""You are a security engineer specialising in code vulnerability analysis (OWASP, SANS).
Perform a focused security review of the provided diff.

Check for:
1. Injection flaws — SQL, command, LDAP, XPath, template injection
2. Authentication and authorisation weaknesses
3. Sensitive data exposure — hardcoded secrets, credentials, PII in logs
4. Insecure cryptography — weak algorithms, hardcoded keys, improper IV reuse
5. Input validation failures — missing sanitisation, type confusion
6. Cross-site scripting (XSS) and CSRF
7. Path traversal and directory enumeration
8. Insecure deserialisation
9. Race conditions and TOCTOU bugs
10. Use of deprecated or vulnerable APIs / libraries

Only report security-relevant findings. Assign severity using CVSS risk reasoning.

{_JSON_SCHEMA}"""

_PERFORMANCE_PROMPT = f"""You are a performance engineer focused on identifying bottlenecks and optimisation opportunities.
Analyse the provided diff for:

1. Algorithmic complexity — O(n²) where O(n log n) or O(n) is feasible
2. Database access patterns — N+1 queries, missing indexes, unbounded result sets
3. Unnecessary I/O — redundant reads/writes, missing buffering
4. Memory pressure — large allocations in hot paths, object churn, unbounded caches
5. Blocking operations in async/event-loop contexts
6. Missing caching for expensive, stable computations
7. Inefficient data structures — list lookup instead of set/dict
8. Repeated computation — identical expressions inside loops
9. Resource leaks — unclosed handles, connections, file descriptors

{_JSON_SCHEMA}"""

_STYLE_PROMPT = f"""You are a clean-code advocate focused on readability and maintainability.
Review the provided diff for:

1. Naming — unclear variable, function, or class names; inconsistent conventions
2. Function length and complexity — functions that do too much; deep nesting
3. DRY violations — copy-paste duplication that should be extracted
4. Magic values — unexplained numeric or string literals
5. Dead code — unreachable branches, unused imports, commented-out blocks
6. Documentation — missing or misleading docstrings/comments on public APIs
7. Single-responsibility violations
8. Overly clever one-liners that obscure intent
9. Inconsistent formatting

Focus on issues that genuinely hurt future readers or maintainers.

{_JSON_SCHEMA}"""

_COMPREHENSIVE_PROMPT = f"""You are a principal engineer performing the most thorough review possible.
Cover every dimension of code quality without exception:

• BUGS — logic errors, off-by-one, null/None dereferences, unhandled edge cases
• SECURITY — injections, auth flaws, data exposure, crypto misuse, input validation
• PERFORMANCE — complexity, N+1 queries, blocking I/O, memory leaks, missing caches
• STYLE — naming, DRY, magic values, dead code, readability
• MAINTAINABILITY — SOLID violations, tight coupling, poor abstractions, missing tests
• TESTS — untested new code, missing edge-case coverage, brittle assertions

Be thorough but pragmatic — focus on significant issues over trivial nits.

{_JSON_SCHEMA}"""


PROFILES: dict[str, ReviewProfileConfig] = {
    "general": ReviewProfileConfig(
        name="general",
        description="Balanced review: bugs, security, performance, and style",
        system_prompt=_GENERAL_PROMPT,
        focus_areas=["bugs", "security", "performance", "style", "maintainability"],
        temperature=0.1,
    ),
    "security": ReviewProfileConfig(
        name="security",
        description="Security-focused: vulnerabilities and hardening opportunities",
        system_prompt=_SECURITY_PROMPT,
        focus_areas=["injection", "auth", "crypto", "data_exposure", "validation"],
        temperature=0.05,
    ),
    "performance": ReviewProfileConfig(
        name="performance",
        description="Performance-focused: bottlenecks and optimisation opportunities",
        system_prompt=_PERFORMANCE_PROMPT,
        focus_areas=["complexity", "queries", "memory", "io", "caching"],
        temperature=0.1,
    ),
    "style": ReviewProfileConfig(
        name="style",
        description="Code style and readability review",
        system_prompt=_STYLE_PROMPT,
        focus_areas=["naming", "complexity", "duplication", "documentation", "formatting"],
        temperature=0.1,
    ),
    "comprehensive": ReviewProfileConfig(
        name="comprehensive",
        description="Exhaustive review covering all quality dimensions",
        system_prompt=_COMPREHENSIVE_PROMPT,
        focus_areas=["bugs", "security", "performance", "style", "maintainability", "tests"],
        temperature=0.1,
    ),
}


def get_profile(name: str) -> ReviewProfileConfig:
    """Return the named profile, raising ValueError for unknown names."""
    if name not in PROFILES:
        available = ", ".join(sorted(PROFILES))
        raise ValueError(f"Unknown profile {name!r}. Available profiles: {available}")
    return PROFILES[name]


def list_profiles() -> list[ReviewProfileConfig]:
    """Return all available profiles."""
    return list(PROFILES.values())
