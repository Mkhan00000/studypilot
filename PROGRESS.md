# Progress

One line per feature: what is done, and what is next.

- **1. Extraction and chunking:** done. PDF and PPTX read page by page, cleaned and split into overlapping chunks, with sample notes and tests. Next: embeddings and retrieval.
- **2. Embeddings and retrieval:** done. Local embeddings, a NumPy vector store and hybrid search, measured on 42 questions (right page in the top 3 for all of them). Next: answers with citations.
- **3. Ask questions (RAG):** core done. Answers with citations checked in code, follow-ups and an honest not-found. Next: mock exam.
- **4. Mock exam:** core done. Multiple-choice and short-answer questions at three levels, marked in code, with weak topics saved. Next: flashcards.
- **5. Flashcards and Explain it simply:** core done. Spaced repetition, Anki export, analogy, worked example and 3 check questions. Next: progress and a ready-made demo bank.
- **6. Progress and demo bank:** done. Topic mastery, weak areas and a sample exam that needs no AI key. Next: tests against a real AI model.
- **7. Fixes from a real model:** done. Questions now come from different pages, and marks need evidence from the student's own words. Next: the interface.
- **8. Interface:** done. Six pages, custom theme and automatic tests that open every page. Next: full check in the browser.
- **9. Browser check with a real model:** done. Every page was used by hand, and the bugs found were fixed and covered by tests. Next: documents.
- **10. Documents:** done. README, LEARNING, DECISIONS and DEPLOY. Next: a fresh install check.
- **11. Fresh install check:** done. A clean copy installed with the README steps, and all 229 tests passed. Next: try a real Groq key, then deploy (see DEPLOY.md).
