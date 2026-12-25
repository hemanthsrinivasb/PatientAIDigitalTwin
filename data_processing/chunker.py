# data_processing/chunker.py

"""
Document Chunking Engine
AI Patient Digital Twin Platform - Sprint 2

Features:
1. Structural semantic chunking
2. Sliding window chunking
3. Configurable chunk size
4. Configurable overlap
5. Document hierarchy preservation
6. Page-level metadata
7. JSON-compatible output

No third-party dependencies required.
"""

import json
import re

from pathlib import Path
from typing import Any


class DocumentChunker:
    """
    Creates meaningful document chunks while preserving
    source information and document hierarchy.
    """

    DEFAULT_CHUNK_SIZE = 1000
    DEFAULT_OVERLAP = 200

    # A section shorter than this (usually a bare heading) is joined to its
    # neighbour: quality validation would otherwise leave it out.
    MIN_SECTION_SIZE = 30

    # =====================================
    # VALIDATE CONFIGURATION
    # =====================================

    @staticmethod
    def validate_config(
        chunk_size: int,
        overlap: int
    ) -> None:
        """
        Validate chunking parameters.
        """

        if (
            not isinstance(chunk_size, int)
            or isinstance(chunk_size, bool)
            or chunk_size <= 0
        ):
            raise ValueError(
                "chunk_size must be a positive integer."
            )

        if (
            not isinstance(overlap, int)
            or isinstance(overlap, bool)
            or overlap < 0
        ):
            raise ValueError(
                "overlap must be a non-negative integer."
            )

        if overlap >= chunk_size:
            raise ValueError(
                "overlap must be smaller than chunk_size."
            )

    # =====================================
    # SPLIT TEXT INTO SENTENCES
    # =====================================

    @staticmethod
    def split_sentences(text: str) -> list[str]:
        """
        Split text into sentences using lightweight rules.

        Preserve common medical abbreviations and
        decimal values where possible.
        """

        if not isinstance(text, str):
            raise TypeError(
                "Text must be a string."
            )

        text = text.strip()

        if not text:
            return []

        # Split on sentence-ending punctuation followed
        # by whitespace and an uppercase letter or digit.
        # Avoid splitting common medical abbreviations.
        protected = {
            "Dr.": "Dr<DOT>",
            "Mr.": "Mr<DOT>",
            "Mrs.": "Mrs<DOT>",
            "Ms.": "Ms<DOT>",
            "Prof.": "Prof<DOT>",
            "vs.": "vs<DOT>",
            "e.g.": "e<DOT>g<DOT>",
            "i.e.": "i<DOT>e<DOT>"
        }

        for original, replacement in protected.items():
            text = text.replace(
                original,
                replacement
            )

        sentences = re.split(
            r"(?<=[.!?])\s+(?=[A-Z0-9])",
            text
        )

        result = []

        for sentence in sentences:

            for original, replacement in protected.items():
                sentence = sentence.replace(
                    replacement,
                    original
                )

            sentence = sentence.strip()

            if sentence:
                result.append(sentence)

        return result

    # =====================================
    # SPLIT LONG TEXT
    # =====================================

    @staticmethod
    def split_long_text(
        text: str,
        max_size: int
    ) -> list[str]:
        """
        Split oversized text into bounded segments.

        Prefer word boundaries. Extremely long words
        are split only when unavoidable.
        """

        if not text:
            return []

        if len(text) <= max_size:
            return [text]

        pieces = []
        remaining = text.strip()

        while remaining:

            if len(remaining) <= max_size:
                pieces.append(remaining)
                break

            boundary = remaining.rfind(
                " ",
                0,
                max_size + 1
            )

            if boundary <= 0:
                boundary = max_size

            piece = remaining[:boundary].strip()

            if piece:
                pieces.append(piece)

            remaining = remaining[boundary:].strip()

        return pieces

    # =====================================
    # CREATE SLIDING WINDOWS
    # =====================================

    @staticmethod
    def sliding_window_chunking(
        text: str,
        chunk_size: int = 1000,
        overlap: int = 200
    ) -> list[str]:
        """
        Split text into overlapping chunks.

        Args:
            text: Input text
            chunk_size: Maximum characters per chunk
            overlap: Number of overlapping characters

        Returns:
            List of text chunks
        """

        DocumentChunker.validate_config(
            chunk_size,
            overlap
        )

        if not isinstance(text, str):
            raise TypeError(
                "Text must be a string."
            )

        text = text.strip()

        if not text:
            return []

        if len(text) <= chunk_size:
            return [text]

        chunks = []
        start = 0

        while start < len(text):

            end = min(
                start + chunk_size,
                len(text)
            )

            if end < len(text):

                boundary = text.rfind(
                    " ",
                    start + 1,
                    end + 1
                )

                if boundary > start:
                    end = boundary

            chunk = text[start:end].strip()

            if chunk:
                chunks.append(chunk)

            if end >= len(text):
                break

            # Ensure progress even if the overlap
            # exceeds the actual chunk length.
            next_start = max(
                start + 1,
                end - overlap
            )

            # Prefer beginning at a word boundary.
            if (
                next_start > 0
                and next_start < len(text)
                and not text[next_start - 1].isspace()
                and not text[next_start].isspace()
            ):

                next_space = text.find(
                    " ",
                    next_start,
                    end
                )

                if next_space != -1:
                    next_start = next_space + 1

            start = next_start

        return chunks

    # =====================================
    # GENERATE SEMANTIC GROUP KEY
    # =====================================

    @staticmethod
    def get_semantic_key(
        element: dict[str, Any]
    ) -> tuple:
        """
        Group related content by document hierarchy.

        Different subsections become different groups.
        """

        return (
            element.get("document_name"),
            element.get("chapter"),
            element.get("section"),
            element.get("subsection")
        )

    # =====================================
    # SEMANTIC GROUPING
    # =====================================

    @staticmethod
    def semantic_chunking(
        elements: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """
        Group consecutive elements with the same hierarchy.

        Each group contains:
        - document_name
        - chapter
        - section
        - subsection
        - page
        - text
        - source_pages

        The original document order is preserved.
        """

        if not isinstance(elements, list):
            raise TypeError(
                "Elements must be a list."
            )

        groups = []
        current_group = None
        current_key = None

        for element in elements:

            if not isinstance(element, dict):
                raise TypeError(
                    "Each element must be a dictionary."
                )

            text = element.get(
                "text",
                ""
            )

            if not isinstance(text, str):
                raise TypeError(
                    "Element text must be a string."
                )

            text = text.strip()

            if not text:
                continue

            key = DocumentChunker.get_semantic_key(
                element
            )

            if key != current_key:

                current_group = {
                    "document_name": element.get(
                        "document_name",
                        "unknown"
                    ),
                    "chapter": element.get("chapter"),
                    "section": element.get("section"),
                    "subsection": element.get(
                        "subsection"
                    ),
                    "page": element.get("page"),
                    "source_pages": [],
                    "text_parts": [],
                    "part_pages": []
                }

                groups.append(current_group)

                current_key = key

            current_group["text_parts"].append(
                text
            )

            page = element.get("page")
            current_group["part_pages"].append(page)

            if (
                page is not None
                and page not in current_group["source_pages"]
            ):
                current_group["source_pages"].append(
                    page
                )

        for group in groups:

            group["text"] = "\n".join(
                group.pop("text_parts")
            )

        return groups

    # =====================================
    # JOIN VERY SHORT SECTIONS
    # =====================================

    @classmethod
    def merge_short_groups(cls, groups):
        """Join a very short section to the one that follows it."""

        def join(first, second, hierarchy):
            pages = first["source_pages"] + [
                page for page in second["source_pages"]
                if page not in first["source_pages"]]
            return {
                **hierarchy,
                "page": first["page"],
                "source_pages": pages,
                "part_pages": first["part_pages"] + second["part_pages"],
                "text": f"{first['text']}\n{second['text']}"}

        merged, pending = [], None
        for group in groups:
            if pending:
                if pending["document_name"] == group["document_name"]:
                    group = join(pending, group, group)
                else:
                    merged.append(pending)
                pending = None
            if len(group["text"]) < cls.MIN_SECTION_SIZE:
                pending = group
            else:
                merged.append(group)

        if pending:
            if merged and merged[-1]["document_name"] == pending["document_name"]:
                merged[-1] = join(merged[-1], pending, merged[-1])
            else:
                merged.append(pending)
        return merged

    # =====================================
    # PAGES COVERED BY EACH WINDOW
    # =====================================

    @staticmethod
    def window_pages(group, windows):
        """The pages each window's text really comes from."""
        spans, position = [], 0
        for part, page in zip(group["text"].split("\n"), group["part_pages"]):
            spans.append((position, position + len(part), page))
            position += len(part) + 1

        # An element may itself contain newlines (a table); then the lines
        # cannot be matched to elements, so every window keeps all pages.
        exact = len(group["text"].split("\n")) == len(group["part_pages"])

        results, search_from = [], 0
        for window in windows:
            start = group["text"].find(window, search_from)
            if start < 0 or not exact:
                results.append(list(group["source_pages"]))
                continue
            end = start + len(window)
            search_from = start + 1
            pages = []
            for first, last, page in spans:
                if page is not None and first < end and last > start and page not in pages:
                    pages.append(page)
            results.append(pages)
        return results

    # =====================================
    # CREATE CHUNKS
    # =====================================

    @staticmethod
    def create_chunks(
        elements: list[dict[str, Any]],
        chunk_size: int = 1000,
        overlap: int = 200
    ) -> list[dict[str, Any]]:
        """
        Create semantic chunks with sliding overlap.

        Process:
        1. Group elements by document hierarchy
        2. Apply sliding windows to long groups
        3. Attach metadata
        4. Generate unique chunk IDs
        """

        DocumentChunker.validate_config(
            chunk_size,
            overlap
        )

        semantic_groups = DocumentChunker.merge_short_groups(
            DocumentChunker.semantic_chunking(
                elements
            )
        )

        chunks = []
        chunk_counter = 0

        for group in semantic_groups:

            text_chunks = (
                DocumentChunker.sliding_window_chunking(
                    group["text"],
                    chunk_size,
                    overlap
                )
            )

            pages_per_window = DocumentChunker.window_pages(
                group,
                text_chunks
            )

            for index, chunk_text in enumerate(
                text_chunks,
                start=1
            ):
                pages = pages_per_window[index - 1]

                chunk_counter += 1

                chunk = {
                    "chunk_id": chunk_counter,
                    "document_name": group[
                        "document_name"
                    ],
                    "chapter": group["chapter"],
                    "section": group["section"],
                    "subsection": group["subsection"],
                    "page": pages[0] if pages else group["page"],
                    "source_pages": pages,
                    "chunk_index": index,
                    "chunk_text": chunk_text,
                    "character_count": len(
                        chunk_text
                    )
                }

                chunks.append(chunk)

        return chunks

    # =====================================
    # SAVE CHUNKS AS JSON
    # =====================================

        # =====================================
    # SAVE CHUNKS AS JSON
    # =====================================

    @staticmethod
    def save_chunks(
        chunks: list[dict],
        output_path: str
    ) -> str:
        """
        Save generated document chunks into JSON.
        """

        import json
        from pathlib import Path

        path = Path(output_path)

        path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        with path.open(
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                chunks,
                file,
                ensure_ascii=False,
                indent=4
            )

        return str(path.resolve())
    # =====================================
    # CHUNKING SUMMARY
    # =====================================

    @staticmethod
    def get_chunking_summary(
        chunks: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """
        Generate chunking statistics.
        """

        if not chunks:

            return {
                "total_chunks": 0,
                "total_characters": 0,
                "average_chunk_size": 0,
                "largest_chunk": 0,
                "smallest_chunk": 0
            }

        sizes = [
            len(chunk["chunk_text"])
            for chunk in chunks
        ]

        return {
            "total_chunks": len(chunks),
            "total_characters": sum(sizes),
            "average_chunk_size": round(
                sum(sizes) / len(sizes),
                2
            ),
            "largest_chunk": max(sizes),
            "smallest_chunk": min(sizes)
        }


# Compatibility alias for integrations that use Chunker.
Chunker = DocumentChunker