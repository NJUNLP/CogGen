"""
Semantic text chunking.

Three-level degradation strategy:
1. Heuristic split (document-structure based)
2. Semantic chunking (embedding-model based, for oversized chunks)
3. Recursive chunking (final fallback)

Post-processing: fix broken chunks + merge small chunks.
"""

import os
import re
import logging
from typing import List, Optional

from chonkie import RecursiveChunker, SemanticChunker

logger = logging.getLogger(__name__)

CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "1024"))

CHUNK_MODEL_PATH = os.getenv(
    "COGGEN_CHUNK_MODEL",
    "minishlab/potion-base-8M",
)


def _fix_text_encoding(text: str) -> str:
    """Best-effort encoding repair (simplified, no external dependency)."""
    if not text or not isinstance(text, str):
        return text or ""
    try:
        extended_chars = sum(1 for c in text if 128 <= ord(c) <= 255)
        if extended_chars <= len(text) * 0.2:
            return text
        bytes_list = []
        for ch in text:
            code = ord(ch)
            if code > 255:
                return text
            bytes_list.append(code)
        decoded = bytes(bytes_list).decode("utf-8")
        if any("\u4e00" <= c <= "\u9fff" for c in decoded) or len(decoded) < len(text) * 0.7:
            return decoded
    except Exception:
        pass
    return text


# ---------------------------------------------------------------------------
# Format detection
# ---------------------------------------------------------------------------

def _detect_text_format(text: str) -> str:
    """Return 'markdown' or 'general'."""
    markdown_patterns = [
        r'^#{1,6}\s+',
        r'```[\s\S]*?```',
        r'^\|[^\n]+\|[^\n]+\|',
        r'^\s*[-*+]\s+',
        r'^\s*\d+\.\s+',
        r'^\s*>\s+',
        r'\[([^\]]+)\]\(([^)]+)\)',
        r'!\[([^\]]*)\]\(([^)]+)\)',
    ]
    markdown_score = sum(1 for p in markdown_patterns if re.search(p, text, re.MULTILINE))
    return 'markdown' if markdown_score >= 4 else 'general'


# ---------------------------------------------------------------------------
# Heuristic split
# ---------------------------------------------------------------------------

def heuristic_split(text: str) -> List[str]:
    """Structure-aware initial split (handles single-line PDF dumps too)."""
    text_format = _detect_text_format(text)

    if text_format == 'markdown':
        split_patterns = [
            (r'(^|\n)(#{1,3}\s+[^\n]+)', 1),
            (r'(^|\n)(\s*(?:---+|___+|\*\*\*+)\s*)', 1),
            (r'(^|\n)(```[^\n]*)', 2),
        ]
    else:
        split_patterns = [
            (r'(\s)([IVX]+[、.]\s*\S)', 1),
            (r'(\s)(\d+\s*[、.]\s*\S)', 2),
        ]

    split_points: list[int] = []
    for pattern, _priority in split_patterns:
        for match in re.finditer(pattern, text):
            split_point = match.start() + len(match.group(1)) if match.groups() else match.start()
            split_points.append(split_point)

    split_points = sorted(set([0] + split_points + [len(text)]))

    chunks: List[str] = []
    for i in range(len(split_points) - 1):
        chunk = text[split_points[i]:split_points[i + 1]].strip()
        chunk = re.sub(r'^\s*[、，]\s*', '', chunk)
        if chunk and len(chunk) > 10:
            chunks.append(chunk)

    return chunks if chunks else ([text.strip()] if text.strip() else [])


# ---------------------------------------------------------------------------
# Semantic & recursive chunking
# ---------------------------------------------------------------------------

def apply_semantic_chunking(chunks: List[str], target_chunk_size: int) -> List[str]:
    """Apply SemanticChunker to oversized chunks."""
    result_chunks: List[str] = []
    try:
        semantic_chunker = SemanticChunker(
            embedding_model=CHUNK_MODEL_PATH,
            threshold=0.5,
            chunk_size=target_chunk_size,
            min_sentences=2,
        )
        for chunk in chunks:
            if len(chunk) > target_chunk_size * 1.5:
                sub_chunks = semantic_chunker.chunk(chunk)
                result_chunks.extend([sc.text.strip() for sc in sub_chunks if sc.text.strip()])
            else:
                result_chunks.append(chunk)
    except Exception as e:
        logger.warning("Semantic chunking failed, returning original chunks: %s", e)
        return chunks
    return result_chunks


def apply_recursive_chunking(chunks: List[str], target_chunk_size: int) -> List[str]:
    """Apply RecursiveChunker as final fallback for still-oversized chunks."""
    result_chunks: List[str] = []
    try:
        recursive_chunker = RecursiveChunker(chunk_size=target_chunk_size)
        for chunk in chunks:
            if len(chunk) > target_chunk_size * 1.5:
                sub_chunks = recursive_chunker.chunk(chunk)
                result_chunks.extend([sc.text.strip() for sc in sub_chunks if sc.text.strip()])
            else:
                result_chunks.append(chunk)
    except Exception as e:
        logger.warning("Recursive chunking failed, returning original chunks: %s", e)
        return chunks
    return result_chunks


# ---------------------------------------------------------------------------
# Post-processing
# ---------------------------------------------------------------------------

def fix_broken_chunks(chunks: List[str]) -> List[str]:
    """Repair content broken across chunk boundaries."""
    fixed_chunks: List[str] = []
    for i in range(len(chunks)):
        chunk = chunks[i]
        if i < len(chunks) - 1:
            next_chunk = chunks[i + 1]
            if re.search(r'\d+[,，]\s*$', chunk) and re.match(r'^\s*\d+', next_chunk):
                match = re.search(r'(\d+[,，]\s*)$', chunk)
                if match:
                    broken_part = match.group(1)
                    chunk = chunk[:-len(broken_part)].rstrip()
                    chunks[i + 1] = broken_part + next_chunk
            elif not re.search(r'[。！？.!?；;：:）)】]$', chunk.strip()):
                sentence_end = re.search(r'^[^。！？.!?；;：:）)】]*[。！？.!?；;：:）)】]', next_chunk)
                if sentence_end and len(sentence_end.group(0)) < 100:
                    chunk_lines = chunk.split('\n')
                    if chunk_lines:
                        last_line = chunk_lines[-1]
                        if len(last_line) < 80 and not last_line.strip().endswith(('。', '！', '？', '.', '!', '?')):
                            chunk = '\n'.join(chunk_lines[:-1])
                            chunks[i + 1] = last_line + ' ' + next_chunk
        if chunk.strip():
            fixed_chunks.append(chunk.strip())
    return fixed_chunks


def merge_small_chunks(chunks: List[str], min_chunk_size: int = 200, max_chunk_size: int = 1200) -> List[str]:
    """Merge undersized chunks into neighbours."""
    if not chunks:
        return chunks
    merged: List[str] = []
    current = chunks[0]
    for i in range(1, len(chunks)):
        nxt = chunks[i]
        if (len(current) < min_chunk_size or
                (len(nxt) < min_chunk_size and len(current) + len(nxt) <= max_chunk_size)):
            current = current + "\n\n" + nxt
        else:
            if current.strip():
                merged.append(current)
            current = nxt
    if current.strip():
        if len(current) < min_chunk_size and merged:
            if len(merged[-1]) + len(current) <= max_chunk_size:
                merged[-1] = merged[-1] + "\n\n" + current
            else:
                merged.append(current)
        else:
            merged.append(current)
    return merged


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def get_text_chunks(
    text: str,
    min_chunk_size: int = 200,
    max_chunk_size: Optional[int] = None,
) -> List[str]:
    """
    Multi-level text chunking pipeline:
    1. Heuristic split (document structure)
    2. Semantic chunking (embedding-model, for oversized chunks)
    3. Recursive chunking (final fallback)
    Then fix broken chunks and merge small ones.
    """
    if not text or not text.strip():
        return []

    text = _fix_text_encoding(text)

    target = CHUNK_SIZE
    if max_chunk_size is None:
        max_chunk_size = int(target * 1.5)

    logger.debug("Step 1: heuristic split")
    chunks = heuristic_split(text)
    logger.debug("Heuristic split -> %d chunks", len(chunks))

    large = [i for i, c in enumerate(chunks) if len(c) > target * 1.5]
    if large:
        logger.debug("Step 2: semantic chunking on %d large chunks", len(large))
        chunks = apply_semantic_chunking(chunks, target)

        large = [i for i, c in enumerate(chunks) if len(c) > target * 1.5]
        if large:
            logger.debug("Step 3: recursive chunking on %d remaining large chunks", len(large))
            chunks = apply_recursive_chunking(chunks, target)

    chunks = [c for c in chunks if c.strip()]
    chunks = fix_broken_chunks(chunks)
    chunks = merge_small_chunks(chunks, min_chunk_size, max_chunk_size)

    logger.debug("Final result: %d chunks", len(chunks))
    return chunks
