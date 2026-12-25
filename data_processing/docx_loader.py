# data_processing/docx_loader.py

from pathlib import Path

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

from docx.oxml.ns import qn


class DOCXLoader:
    """
    Microsoft Word Document Extraction Service.

    Responsibilities:
    - Validate DOCX documents
    - Extract paragraphs
    - Extract tables
    - Identify headings
    - Preserve document hierarchy
    - Extract document metadata
    - Prepare structured output for chunking
    """

    # =====================================
    # VALIDATE DOCUMENT
    # =====================================

    @staticmethod
    def validate_docx(file_path):
        """
        Validate DOCX file path and extension.
        """

        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(
                f"DOCX file not found: {file_path}"
            )

        if not path.is_file():
            raise ValueError(
                "Provided path is not a file."
            )

        if path.suffix.lower() != ".docx":
            raise ValueError(
                "Invalid document format. Expected DOCX."
            )

        return path

    # =====================================
    # IDENTIFY HEADING LEVEL
    # =====================================

    @staticmethod
    def get_heading_level(paragraph):
        """
        Identify Word heading levels.

        Heading 1 -> Chapter
        Heading 2 -> Section
        Heading 3 -> Subsection
        """

        style_name = paragraph.style.name

        if style_name.startswith("Heading"):

            parts = style_name.split()

            if len(parts) > 1:

                try:
                    return int(parts[1])

                except ValueError:
                    return None

        return None

    # =====================================
    # EXTRACT PARAGRAPHS
    # =====================================

    @staticmethod
    def extract_paragraphs(file_path):
        """
        Extract paragraphs with heading metadata.
        """

        path = DOCXLoader.validate_docx(file_path)

        document = Document(str(path))

        paragraphs = []

        chapter = None
        section = None
        subsection = None

        for index, paragraph in enumerate(
            document.paragraphs,
            start=1
        ):

            text = paragraph.text.strip()

            if not text:
                continue

            heading_level = (
                DOCXLoader.get_heading_level(
                    paragraph
                )
            )

            if heading_level == 1:

                chapter = text
                section = None
                subsection = None

            elif heading_level == 2:

                section = text
                subsection = None

            elif heading_level == 3:

                subsection = text

            paragraph_data = {
                "document_name": path.name,
                "paragraph_id": index,
                "text": text,
                "element_type": (
                    "heading"
                    if heading_level is not None
                    else "paragraph"
                ),
                "heading_level": heading_level,
                "chapter": chapter,
                "section": section,
                "subsection": subsection,
                "page": None
            }

            paragraphs.append(
                paragraph_data
            )

        return paragraphs

    # =====================================
    # EXTRACT TABLES
    # =====================================

    @staticmethod
    def extract_tables(file_path):
        """
        Extract tables from Word documents.

        Each table is represented as rows
        containing cell text.
        """

        path = DOCXLoader.validate_docx(file_path)

        document = Document(str(path))

        tables = []

        for table_index, table in enumerate(
            document.tables,
            start=1
        ):

            rows = []

            for row in table.rows:

                cells = [
                    cell.text.strip()
                    for cell in row.cells
                ]

                rows.append(cells)

            table_data = {
                "document_name": path.name,
                "table_id": table_index,
                "rows": rows,
                "row_count": len(rows),
                "column_count": max(
                    (len(row) for row in rows),
                    default=0
                )
            }

            tables.append(table_data)

        return tables

    # =====================================
    # EXTRACT COMPLETE DOCUMENT
    # =====================================

    @staticmethod
    def extract_text(file_path):
        """
        Extract paragraphs and tables
        in document reading order.

        Returns structured document elements.
        """

        path = DOCXLoader.validate_docx(file_path)

        document = Document(str(path))

        elements = []

        chapter = None
        section = None
        subsection = None

        element_id = 0

        for child in document.element.body.iterchildren():

            # -----------------------------
            # PARAGRAPH
            # -----------------------------

            if child.tag == qn("w:p"):

                paragraph = Paragraph(
                    child,
                    document
                )

                text = paragraph.text.strip()

                if not text:
                    continue

                heading_level = (
                    DOCXLoader.get_heading_level(
                        paragraph
                    )
                )

                if heading_level == 1:

                    chapter = text
                    section = None
                    subsection = None

                elif heading_level == 2:

                    section = text
                    subsection = None

                elif heading_level == 3:

                    subsection = text

                element_id += 1

                elements.append({
                    "element_id": element_id,
                    "document_name": path.name,
                    "element_type": (
                        "heading"
                        if heading_level is not None
                        else "paragraph"
                    ),
                    "heading_level": heading_level,
                    "text": text,
                    "chapter": chapter,
                    "section": section,
                    "subsection": subsection,
                    "page": None
                })

            # -----------------------------
            # TABLE
            # -----------------------------

            elif child.tag == qn("w:tbl"):

                table = Table(
                    child,
                    document
                )

                table_rows = []

                for row in table.rows:

                    row_data = [
                        cell.text.strip()
                        for cell in row.cells
                    ]

                    table_rows.append(row_data)

                table_text = "\n".join(
                    " | ".join(row)
                    for row in table_rows
                )

                element_id += 1

                elements.append({
                    "element_id": element_id,
                    "document_name": path.name,
                    "element_type": "table",
                    "heading_level": None,
                    "text": table_text,
                    "rows": table_rows,
                    "chapter": chapter,
                    "section": section,
                    "subsection": subsection,
                    "page": None
                })

        return elements

    # =====================================
    # DOCUMENT METADATA
    # =====================================

    @staticmethod
    def get_document_metadata(file_path):
        """
        Extract Microsoft Word document metadata.
        """

        path = DOCXLoader.validate_docx(file_path)

        document = Document(str(path))

        properties = document.core_properties

        return {
            "document_name": path.name,
            "file_type": "DOCX",
            "title": properties.title or "",
            "author": properties.author or "",
            "subject": properties.subject or "",
            "created": (
                properties.created.isoformat()
                if properties.created
                else None
            ),
            "modified": (
                properties.modified.isoformat()
                if properties.modified
                else None
            ),
            "paragraph_count": len(
                document.paragraphs
            ),
            "table_count": len(
                document.tables
            )
        }

    # =====================================
    # EXTRACTION SUMMARY
    # =====================================

    @staticmethod
    def get_extraction_summary(file_path):
        """
        Return document extraction statistics.
        """

        elements = DOCXLoader.extract_text(
            file_path
        )

        heading_count = sum(
            1
            for element in elements
            if element["element_type"] == "heading"
        )

        paragraph_count = sum(
            1
            for element in elements
            if element["element_type"] == "paragraph"
        )

        table_count = sum(
            1
            for element in elements
            if element["element_type"] == "table"
        )

        total_characters = sum(
            len(element["text"])
            for element in elements
        )

        return {
            "document_name": Path(file_path).name,
            "total_elements": len(elements),
            "heading_count": heading_count,
            "paragraph_count": paragraph_count,
            "table_count": table_count,
            "total_characters": total_characters
        }