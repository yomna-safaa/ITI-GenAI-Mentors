import hashlib
from typing import Any

import streamlit as st

from rag import (
    DATA_DIR,
    EMBEDDING_MODEL,
    LLM_MODEL,
    build_index,
    generate_answer,
    load_local_model,
    retrieve,
)


@st.cache_resource
def load_embedder() -> Any:
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(EMBEDDING_MODEL)


@st.cache_resource
def load_vector_client() -> Any:
    import chromadb

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(DATA_DIR))


@st.cache_resource
def load_answer_model() -> tuple[Any, Any, str]:
    return load_local_model()


st.set_page_config(page_title="University Regulations Q&A", page_icon="🎓")
st.title("University Regulations Q&A")
st.write(
    "Ask a question about an indexed regulations document. Answers are generated "
    "from retrieved passages and include source references."
)

with st.sidebar:
    st.subheader("Models")
    st.caption(f"Embeddings (local): `{EMBEDDING_MODEL}`")
    st.caption(f"Question answering (local): `{LLM_MODEL}`")
    st.caption("Model downloads on first use; generation runs on this computer.")
    st.divider()
    uploaded_file = st.file_uploader(
        "Upload regulations",
        type=["pdf", "docx"],
        help="PDFs must contain selectable text; scanned PDFs need OCR first.",
    )
    index_button = st.button(
        "Index document",
        type="primary",
        disabled=uploaded_file is None,
        use_container_width=True,
    )

if uploaded_file is not None:
    file_bytes = uploaded_file.getvalue()
    document_key = hashlib.sha256(
        uploaded_file.name.encode("utf-8") + b"\0" + file_bytes
    ).hexdigest()

    if st.session_state.get("document_key") != document_key:
        st.session_state.document_key = document_key
        st.session_state.collection_name = None

    if index_button:
        with st.spinner("Extracting text, creating embeddings, and indexing..."):
            embedder = load_embedder()
            collection_name, chunk_count = build_index(
                file_bytes,
                uploaded_file.name,
                embedder,
                load_vector_client(),
            )
            st.session_state.collection_name = collection_name
        st.success(f"Indexed {chunk_count} text chunks from **{uploaded_file.name}**.")

    if st.session_state.get("collection_name"):
        st.subheader("Ask about the document")
        with st.form("question_form"):
            question = st.text_input(
                "Your question",
                placeholder="What are the requirements to repeat a course?",
            )
            submitted = st.form_submit_button("Get answer")

        if submitted:
            if not question.strip():
                st.warning("Enter a question first.")
            else:
                with st.spinner("Searching the regulations..."):
                    collection = load_vector_client().get_collection(
                        st.session_state.collection_name
                    )
                    chunks = retrieve(collection, question, load_embedder())

                if chunks:
                    with st.spinner(
                        "Loading the local model if needed and generating an answer..."
                    ):
                        tokenizer, model, device = load_answer_model()
                        answer = generate_answer(
                            question,
                            chunks,
                            tokenizer,
                            model,
                            device,
                        )
                else:
                    answer = "I couldn't find relevant text in the indexed regulations."
                st.markdown(answer)
                if chunks:
                    with st.expander("Retrieved source passages"):
                        for index, chunk in enumerate(chunks, start=1):
                            location = chunk.source
                            if chunk.section:
                                location += f" — {chunk.section}"
                            st.markdown(f"**[S{index}] {location}**")
                            st.write(chunk.text)
                            st.caption(f"Cosine distance: {chunk.distance:.3f}")
                            if index < len(chunks):
                                st.divider()
else:
    st.info("Upload a PDF or DOCX regulations document to get started.")

st.caption(
    "This is an informational assistant, not an official university decision. "
    "Check the cited regulation text for the authoritative wording."
)
