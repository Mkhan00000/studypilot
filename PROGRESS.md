# Progress

One line per feature: what is done, and what is next.

- **1. Extraction and chunking:** done. PDF and PPTX read page by page, cleaned and split into overlapping chunks, with sample notes and tests. Next: embeddings and retrieval.
- **2. Embeddings and retrieval:** done. Local embeddings, a NumPy vector store and hybrid search, measured on 42 questions (right page in the top 3 for all of them). Next: answers with citations.
- **3. Ask questions (RAG):** core done. Answers with citations checked in code, follow-ups and an honest not-found. Next: mock exam.
