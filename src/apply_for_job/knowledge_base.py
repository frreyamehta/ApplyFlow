"""A small local retrieval index with extractive, source-cited answers."""

import hashlib
import math
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from .langsmith_tracing import traced_operation

PROJECT_ROOT = Path(__file__).resolve().parents[2]
INDEX_PATH = PROJECT_ROOT / ".apply-flow" / "knowledge.db"
INDEX_VERSION = "2"
STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "did", "do",
    "does", "for", "from", "how", "i", "in", "is", "it", "me", "my", "of",
    "on", "or", "the", "this", "to", "was", "what", "when", "where", "which",
    "who", "why", "with", "would", "you", "your", "candidate", "profile",
    "listed", "listing",
}


def _sources():
    paths = sorted((PROJECT_ROOT / "docs").glob("*.md"))
    profile = PROJECT_ROOT / "about_me.md"
    if profile.is_file():
        paths.append(profile)
    return paths


def _tokens(text):
    return [token for token in re.findall(r"[a-z0-9][a-z0-9+#.]*", text.lower()) if token not in STOP_WORDS]


def _chunks(path, text):
    lines = text.splitlines()
    parts = []
    current = []
    start = 1
    for number, line in enumerate(lines, 1):
        if not line.strip() and current:
            parts.append((start, number - 1, "\n".join(current).strip()))
            current = []
            continue
        if not current:
            start = number
        current.append(line)
        if len(current) >= 10 or sum(map(len, current)) >= 900:
            parts.append((start, number, "\n".join(current).strip()))
            current = []
    if current:
        parts.append((start, len(lines), "\n".join(current).strip()))
    return [(start_line, end_line, text) for start_line, end_line, text in parts if _tokens(text)]


def _connect():
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(INDEX_PATH)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript("""
        CREATE TABLE IF NOT EXISTS sources (
            path TEXT PRIMARY KEY,
            digest TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS chunks (
            id INTEGER PRIMARY KEY,
            path TEXT NOT NULL,
            start_line INTEGER NOT NULL,
            end_line INTEGER NOT NULL,
            content TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS terms (
            term TEXT NOT NULL,
            chunk_id INTEGER NOT NULL REFERENCES chunks(id) ON DELETE CASCADE,
            frequency INTEGER NOT NULL,
            PRIMARY KEY (term, chunk_id)
        );
        CREATE INDEX IF NOT EXISTS terms_lookup ON terms(term);
    """)
    return connection


def _ensure_index(connection):
    sources = {}
    for path in _sources():
        content = path.read_text(encoding="utf-8")
        digest = hashlib.sha256((INDEX_VERSION + content).encode("utf-8")).hexdigest()
        sources[path.relative_to(PROJECT_ROOT).as_posix()] = (content, digest)
    indexed = dict(connection.execute("SELECT path, digest FROM sources"))
    if indexed == {path: digest for path, (_, digest) in sources.items()}:
        return

    with connection:
        connection.execute("DELETE FROM terms")
        connection.execute("DELETE FROM chunks")
        connection.execute("DELETE FROM sources")
        for relative_path, (content, digest) in sources.items():
            connection.execute("INSERT INTO sources(path, digest) VALUES (?, ?)", (relative_path, digest))
            for start_line, end_line, chunk in _chunks(relative_path, content):
                cursor = connection.execute(
                    "INSERT INTO chunks(path, start_line, end_line, content) VALUES (?, ?, ?, ?)",
                    (relative_path, start_line, end_line, chunk),
                )
                frequencies = {}
                for token in _tokens(chunk):
                    frequencies[token] = frequencies.get(token, 0) + 1
                connection.executemany(
                    "INSERT INTO terms(term, chunk_id, frequency) VALUES (?, ?, ?)",
                    [(term, cursor.lastrowid, count) for term, count in frequencies.items()],
                )


@traced_operation("Local knowledge retrieval")
def answer_question(question):
    """Return short extractive evidence with citations, or explicitly abstain."""
    query_terms = list(dict.fromkeys(_tokens(question)))
    if not query_terms:
        return "I don't know based on the indexed sources."

    with closing(_connect()) as connection:
        _ensure_index(connection)
        placeholders = ",".join("?" for _ in query_terms)
        rows = connection.execute(
            f"""SELECT c.id, c.path, c.start_line, c.end_line, c.content,
                       t.term, t.frequency
                FROM chunks c JOIN terms t ON t.chunk_id = c.id
                WHERE t.term IN ({placeholders})""",
            query_terms,
        ).fetchall()
        document_count = max(1, connection.execute("SELECT COUNT(*) FROM chunks").fetchone()[0])

    scored = {}
    document_frequency = {
        term: len({row[0] for row in rows if row[5] == term})
        for term in query_terms
    }
    for chunk_id, path, start, end, content, term, frequency in rows:
        key = (chunk_id, path, start, end, content)
        score, matched = scored.get(key, (0.0, set()))
        df = document_frequency[term]
        score += (1 + math.log(frequency)) * math.log(1 + document_count / (1 + df))
        matched.add(term)
        scored[key] = (score, matched)

    minimum_matches = 1 if len(query_terms) <= 2 else 2
    candidates = [
        (score, key, matched)
        for key, (score, matched) in scored.items()
        if len(matched) >= minimum_matches
    ]
    if not candidates:
        return "I don't know based on the indexed sources."
    candidates.sort(key=lambda candidate: candidate[0], reverse=True)

    answer_lines = ["Based on the indexed sources:"]
    for _, (_, path, start, end, content), _ in candidates[:3]:
        excerpt = " ".join(content.split())
        if len(excerpt) > 440:
            excerpt = excerpt[:437].rsplit(" ", 1)[0] + "..."
        answer_lines.append(f"- {excerpt} [ {path}, lines {start}–{end} ]")
    return "\n".join(answer_lines)
