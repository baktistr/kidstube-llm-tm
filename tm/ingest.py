"""Load the KidsTube documentation, privacy policy and LINDDUN threat trees, redact secrets, chunk."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# Things that must never be sent to a third-party LLM. The KidsTube handout contains
# test account passwords and VM SSH credentials. Extend this list if you add source code.
REDACTIONS = [
    (re.compile(r"(?i)(password\s*[:=]\s*)\S+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(six\s*digit\s*code\s*[:=]\s*)\d{6}"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(sixDigitCode\s*:\s*)['\"]?\d{6}['\"]?"), r"\1'[REDACTED]'"),
    (re.compile(r"\$2[aby]\$\d{2}\$[./A-Za-z0-9]{53}"), "[REDACTED_BCRYPT_HASH]"),
    (re.compile(r"(?i)\b[\w.-]+\.andrew\.cmu\.edu\b"), "[REDACTED_HOST]"),
    (re.compile(r"(?i)(username\s*:\s*)epsclass\d+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(mongodb://)[^\s'\"]+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(api[_-]?key|secret|token)(\s*[:=]\s*)['\"]?[A-Za-z0-9_\-]{16,}"), r"\1\2[REDACTED]"),
    (re.compile(r"\b(?:sk-[A-Za-z0-9_\-]{16,}|AIza[A-Za-z0-9_\-]{30,}|AQ\.[A-Za-z0-9_\-]{20,})"), "[REDACTED_API_KEY]"),
]

# Files that hold credentials, not documentation. They are never read, even if a pattern in config.yaml matches.
CREDENTIAL_FILE = re.compile(r"(?i)(api[_-]?key|secret|credential|password|token)s?\.(txt|md|json|ya?ml|env)$")


def redact(text: str) -> tuple[str, int]:
    n = 0
    for pattern, repl in REDACTIONS:
        text, k = pattern.subn(repl, text)
        n += k
    return text, n


def read_any(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        pages = []
        for i, p in enumerate(reader.pages):
            t = p.extract_text() or ""
            # Google-Docs PDFs often extract as one word per line ("word\n \nword"); rejoin them.
            t = re.sub(r"\n \n \n", "\n", t)
            t = re.sub(r"\n \n", " ", t)
            pages.append(f"[page {i + 1}]\n{t}")
        return "\n".join(pages)
    return path.read_text(encoding="utf-8", errors="ignore")


@dataclass
class Chunk:
    source: str
    idx: int
    text: str

    @property
    def ref(self) -> str:
        return f"{self.source}#{self.idx}"


def chunk_text(text: str, source: str, size: int = 1200, overlap: int = 200) -> list[Chunk]:
    text = re.sub(r"[ \t]+", " ", text)
    chunks, start, i = [], 0, 0
    while start < len(text):
        end = min(len(text), start + size)
        # try not to cut mid-paragraph
        cut = text.rfind("\n", start + size // 2, end)
        if cut != -1 and end < len(text):
            end = cut
        chunks.append(Chunk(source, i, text[start:end].strip()))
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
        i += 1
    return [c for c in chunks if c.text]


def load_corpus(paths: list[Path], size: int, overlap: int, log=print) -> list[Chunk]:
    chunks: list[Chunk] = []
    for p in paths:
        raw = read_any(p)
        clean, n = redact(raw)
        if n:
            log(f"  redacted {n} secret(s) from {p.name}")
        chunks.extend(chunk_text(clean, p.name, size, overlap))
    return chunks


def expand(patterns: list[str], root: Path) -> list[Path]:
    out: list[Path] = []
    for pat in patterns:
        out.extend(sorted(root.glob(pat)))
    skipped = [p.name for p in out if CREDENTIAL_FILE.search(p.name)]
    if skipped:
        print(f"Skipped, looks like credentials: {skipped}")
    return [p for p in out if p.is_file() and not p.name.startswith(".") and p.name != "README.md"
            and p.name not in skipped]
