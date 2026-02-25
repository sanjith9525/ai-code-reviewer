"""Detect programming language from file paths."""
from __future__ import annotations

from pathlib import Path

_EXTENSION_MAP: dict[str, str] = {
    ".py": "Python",
    ".pyi": "Python",
    ".js": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".ts": "TypeScript",
    ".mts": "TypeScript",
    ".cts": "TypeScript",
    ".jsx": "JavaScript (React)",
    ".tsx": "TypeScript (React)",
    ".java": "Java",
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    ".go": "Go",
    ".rs": "Rust",
    ".cpp": "C++",
    ".cc": "C++",
    ".cxx": "C++",
    ".c": "C",
    ".h": "C/C++ Header",
    ".hpp": "C++ Header",
    ".hxx": "C++ Header",
    ".cs": "C#",
    ".rb": "Ruby",
    ".php": "PHP",
    ".swift": "Swift",
    ".scala": "Scala",
    ".r": "R",
    ".R": "R",
    ".sh": "Shell",
    ".bash": "Bash",
    ".zsh": "Zsh",
    ".fish": "Fish Shell",
    ".sql": "SQL",
    ".html": "HTML",
    ".htm": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".sass": "Sass",
    ".less": "Less",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".json": "JSON",
    ".jsonc": "JSON",
    ".toml": "TOML",
    ".xml": "XML",
    ".md": "Markdown",
    ".rst": "reStructuredText",
    ".tf": "Terraform",
    ".hcl": "HCL",
    ".lua": "Lua",
    ".ex": "Elixir",
    ".exs": "Elixir",
    ".clj": "Clojure",
    ".cljs": "ClojureScript",
    ".hs": "Haskell",
    ".elm": "Elm",
    ".dart": "Dart",
    ".vue": "Vue",
    ".svelte": "Svelte",
    ".graphql": "GraphQL",
    ".gql": "GraphQL",
    ".proto": "Protocol Buffers",
    ".gradle": "Gradle",
    ".groovy": "Groovy",
    ".perl": "Perl",
    ".pl": "Perl",
    ".pm": "Perl",
    ".m": "Objective-C",
    ".mm": "Objective-C++",
    ".zig": "Zig",
    ".nim": "Nim",
    ".cr": "Crystal",
    ".jl": "Julia",
    ".nix": "Nix",
}

_FILENAME_MAP: dict[str, str] = {
    "dockerfile": "Dockerfile",
    "makefile": "Makefile",
    "gemfile": "Ruby (Gemfile)",
    "rakefile": "Ruby (Rakefile)",
    "jenkinsfile": "Groovy (Jenkinsfile)",
    "vagrantfile": "Ruby (Vagrantfile)",
    "podfile": "Ruby (Podfile)",
    ".babelrc": "JSON (Babel)",
    ".eslintrc": "JSON (ESLint)",
    "cargo.toml": "TOML (Rust/Cargo)",
    "go.mod": "Go Module",
    "go.sum": "Go Checksums",
    "package.json": "JSON (Node.js)",
    "tsconfig.json": "JSON (TypeScript)",
    "pyproject.toml": "TOML (Python)",
    "requirements.txt": "Python Requirements",
    "setup.py": "Python",
    "setup.cfg": "INI (Python)",
}


def detect_language(file_path: str) -> str:
    """Detect the programming language for a given file path.

    Args:
        file_path: The path to the file (absolute or relative).

    Returns:
        A human-readable language name, or "Unknown" if unrecognised.
    """
    path = Path(file_path)

    # Check exact filename (case-insensitive)
    name_lower = path.name.lower()
    if name_lower in _FILENAME_MAP:
        return _FILENAME_MAP[name_lower]

    # Check suffix (try lowercase first, then original case for e.g. ".R")
    for suffix in (path.suffix.lower(), path.suffix):
        if suffix in _EXTENSION_MAP:
            return _EXTENSION_MAP[suffix]

    return "Unknown"


def get_languages_in_diff(file_paths: list[str]) -> list[str]:
    """Return a deduplicated, ordered list of languages found across a set of file paths."""
    seen: set[str] = set()
    languages: list[str] = []
    for path in file_paths:
        lang = detect_language(path)
        if lang not in seen:
            seen.add(lang)
            languages.append(lang)
    return languages
