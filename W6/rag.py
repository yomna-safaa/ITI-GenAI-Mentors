"""Document processing, retrieval, and local Hugging Face question answering."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any


EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
LLM_MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
DATA_DIR = Path(__file__).parent / "data" / "chroma"
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150
RESULT_COUNT = 5


@dataclass(frozen=True)
class RetrievedChunk:
    text: str
    source: str
    section: str
    distance: float


def split_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    if chunk_size < 1:
        raise ValueError("chunk_size must be greater than zero")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be between zero and chunk_size")

    normalized = re.sub(r"\s+", " ", text).strip()
    chunks: list[str] = []
    start = 0

    while start < len(normalized):
        end = min(start + chunk_size, len(normalized))
        if end < len(normalized):
            boundary = normalized.rfind(" ", start, end)
            if boundary > start + chunk_size // 2:
                end = boundary

        chunk = normalized[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end >= len(normalized):
            break
        start = max(end - overlap, start + 1)

    return chunks


def _document_fingerprint(file_bytes: bytes, file_name: str) -> str:
    return hashlib.sha256(file_name.encode("utf-8") + b"\0" + file_bytes).hexdigest()


def _extract_pdf(file_bytes: bytes) -> list[dict[str, str]]:
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(file_bytes))
    sections = [
        {"text": page.extract_text() or "", "source": f"Page {page_number}", "section": ""}
        for page_number, page in enumerate(reader.pages, start=1)
    ]
    return [section for section in sections if section["text"].strip()]


def _iter_docx_blocks(document: Any) -> Any:
    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    for child in document.element.body.iterchildren():
        if isinstance(child, CT_P):
            yield Paragraph(child, document)
        elif isinstance(child, CT_Tbl):
            yield Table(child, document)


def _extract_docx(file_bytes: bytes) -> list[dict[str, str]]:
    from docx import Document
    from docx.table import Table

    document = Document(BytesIO(file_bytes))
    sections: list[dict[str, str]] = []
    current_heading = ""
    paragraph_number = 0
    table_number = 0

    for block in _iter_docx_blocks(document):
        if isinstance(block, Table):
            table_number += 1
            for row_number, row in enumerate(block.rows, start=1):
                text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if text:
                    sections.append(
                        {
                            "text": text,
                            "source": f"Table {table_number}, row {row_number}",
                            "section": current_heading,
                        }
                    )
            continue

        paragraph_number += 1
        text = block.text.strip()
        if not text:
            continue
        if block.style and block.style.name.startswith("Heading"):
            current_heading = text
        sections.append(
            {
                "text": text,
                "source": f"Paragraph {paragraph_number}",
                "section": current_heading,
            }
        )

    return sections


def extract_document(file_bytes: bytes, file_name: str) -> list[dict[str, str]]:
    suffix = Path(file_name).suffix.lower()
    if suffix == ".pdf":
        sections = _extract_pdf(file_bytes)
    elif suffix == ".docx":
        sections = _extract_docx(file_bytes)
    else:
        raise ValueError("Upload a PDF or DOCX regulations document.")

    if not sections:
        raise ValueError(
            "No selectable text was found. Scanned PDFs need OCR before they can be indexed."
        )
    return sections


def prepare_chunks(file_bytes: bytes, file_name: str) -> list[dict[str, str]]:
    document_sections = extract_document(file_bytes, file_name)
    chunks: list[dict[str, str]] = []

    for section in document_sections:
        for text in split_text(section["text"]):
            chunks.append(
                {
                    "text": text,
                    "source": section["source"],
                    "section": section["section"],
                    "document_name": file_name,
                }
            )

    return chunks


def build_index(
    file_bytes: bytes,
    file_name: str,
    embedder: Any,
    client: Any,
) -> tuple[str, int]:
    fingerprint = _document_fingerprint(file_bytes, file_name)
    collection_name = f"regulations_{fingerprint[:32]}"
    collection = client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"},
    )

    if collection.count() == 0:
        chunks = prepare_chunks(file_bytes, file_name)
        for batch_start in range(0, len(chunks), 256):
            batch = chunks[batch_start : batch_start + 256]
            embeddings = embedder.encode(
                [chunk["text"] for chunk in batch],
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            collection.add(
                ids=[
                    f"{fingerprint[:16]}_{index}"
                    for index in range(batch_start, batch_start + len(batch))
                ],
                documents=[chunk["text"] for chunk in batch],
                metadatas=[
                    {
                        "source": chunk["source"],
                        "section": chunk["section"],
                        "document_name": chunk["document_name"],
                    }
                    for chunk in batch
                ],
                embeddings=embeddings.tolist(),
            )

    return collection_name, collection.count()


def retrieve(
    collection: Any,
    question: str,
    embedder: Any,
    result_count: int = RESULT_COUNT,
) -> list[RetrievedChunk]:
    if not question.strip():
        raise ValueError("Enter a question before searching the regulations.")
    count = collection.count()
    if count == 0:
        return []

    query_embedding = embedder.encode(
        [question],
        normalize_embeddings=True,
        show_progress_bar=False,
    )[0]
    matches = collection.query(
        query_embeddings=[query_embedding.tolist()],
        n_results=min(result_count, count),
        include=["documents", "metadatas", "distances"],
    )

    documents = matches["documents"][0]
    metadatas = matches["metadatas"][0]
    distances = matches["distances"][0]
    return [
        RetrievedChunk(
            text=text,
            source=metadata["source"],
            section=metadata["section"],
            distance=float(distance),
        )
        for text, metadata, distance in zip(documents, metadatas, distances)
    ]


def format_context(chunks: list[RetrievedChunk]) -> str:
    return "\n\n".join(
        f"[S{index}] {chunk.source}"
        f"{f' — {chunk.section}' if chunk.section else ''}\n{chunk.text}"
        for index, chunk in enumerate(chunks, start=1)
    )


def load_local_model() -> tuple[Any, Any, str]:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16
    tokenizer = AutoTokenizer.from_pretrained(LLM_MODEL)
    model = AutoModelForCausalLM.from_pretrained(
        LLM_MODEL,
        torch_dtype=dtype,
    )
    model.to(device)
    model.eval()
    return tokenizer, model, device


def generate_answer(
    question: str,
    chunks: list[RetrievedChunk],
    tokenizer: Any,
    model: Any,
    device: str,
) -> str:
    if not chunks:
        return "I couldn't find relevant text in the indexed regulations."

    import torch

    messages = [
        {
            "role": "system",
            "content": (
                "You answer student questions about university regulations. "
                "Use only the supplied excerpts. If they do not contain enough "
                "information to answer, say that you could not find the answer "
                "in the provided regulations. Do not guess or add outside "
                "knowledge. Cite each factual claim with its excerpt tag, such "
                "as [S1]. Explain conditions and exceptions precisely. "
                "Do not present your response as an official decision."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Regulation excerpts:\n{format_context(chunks)}\n\n"
                f"Student question: {question}"
            ),
        },
    ]
    encoded_inputs = tokenizer.apply_chat_template(
        messages,
        tokenize=True,
        add_generation_prompt=True,
        return_tensors="pt",
        return_dict=True,
    )
    inputs = {
        name: tensor.to(device)
        for name, tensor in encoded_inputs.items()
    }

    with torch.inference_mode():
        generated = model.generate(
            **inputs,
            max_new_tokens=400,
            do_sample=False,
        )

    prompt_length = inputs["input_ids"].shape[-1]
    answer = tokenizer.decode(
        generated[0][prompt_length:],
        skip_special_tokens=True,
    )
    if not answer or not answer.strip():
        raise RuntimeError("The local Hugging Face model returned an empty answer.")
    return answer.strip()
