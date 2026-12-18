# University Regulations Q&A

A small retrieval-augmented generation (RAG) app for asking questions about one
university regulations document.

## What it uses

- **Embeddings:** `sentence-transformers/all-MiniLM-L6-v2`, downloaded and run locally.
- **Vector store:** ChromaDB, persisted in `data/chroma/`.
- **Question answering:** `Qwen/Qwen2.5-0.5B-Instruct`, downloaded from Hugging
  Face and run locally. No inference API token or provider credits are needed.
- **Interface:** Streamlit.
- **Documents:** text-based PDF and DOCX. PDF citations use page numbers; DOCX
  citations use paragraph or table-row labels and section headings where available.

The app does not send the regulations document or questions to an inference API.
The document, vector index, embeddings, and answer generation all stay on the
machine running the app. Model weights are downloaded from the Hugging Face Hub
on first use.

## Run on Windows

From this directory, create a virtual environment inside the project:

```powershell
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r .\requirements.txt
```

Run the app:

```powershell
& .\.venv\Scripts\python.exe -m streamlit run app.py
```

The first run downloads the embedding model. The first question also downloads
the language model (about 1 GB) and runs it locally in half precision. CPU-only
generation may be slow; a CUDA-capable GPU is used automatically when available.
In the browser, upload a regulations PDF or DOCX, select **Index document**, then
ask a question. The local index is reused for the same file on subsequent runs.

## Limitations

- Scanned/image-only PDFs are not OCR'd. Convert them to searchable PDFs before
  indexing.
- The app indexes one selected document per conversation. Different uploaded
  documents get separate local indexes.
- Generated answers can still be incomplete. Use the displayed source passages
  to verify important rules, exceptions, and dates.
