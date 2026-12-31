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
- **12. Hard review:** done. 27 problems found and ranked in REVIEW.md, from a crash that affected every user to small text errors. Next: fix them.
- **13. Fixes:** done. All 27 fixed, tested and committed one by one. Next: the new features.
- **14. Dark mode and exam PDF:** done. The switch keeps your place on the page, and exam results download as a PDF. Next: the revision page.
- **15. Revise in 10 minutes:** done. One page per lecture with facts, pages, weak areas, questions, a timer and a one-page PDF. Code checks that no topic is forgotten. Next: keyboard shortcuts.
- **16. Flashcard shortcuts:** done. Space, arrow keys and U, checked with real key presses. Next: a full check with a real model.
- **17. Checks with a real model:** done. Finished answers are measured with 50 questions. This found and fixed refused fair questions, wrong page numbers and a new question answered with the old answer. Next: the documents.
- **18. Documents:** done. A 60-second video script in the README, INTERVIEW.md, and updated guides. A clean copy installs and passes every test. Next: add a real Groq key, check some answers by hand, deploy, and record the video.
- **19. Live check with Groq:** done. 19 questions, an exam, flashcards, an explanation and a revision page were compared with the notes one by one. Answers had no wrong page. Wrong exam sums, two wrong revision pages, a lost key point and short lists were found and fixed, with 411 tests passing. Next: try your own lecture, deploy, and record the video.
- **20. Ready to publish:** done. A demo of all six features without a key, new screenshots, a new README, a check of the whole Git history and a fresh-clone test. Next: change the email address in the commits, publish, deploy.
