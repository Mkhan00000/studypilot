# Decisions

Each entry says what was chosen, why, and what was given up.

## Reading files

**pypdfium2 for PDFs.** PyMuPDF is popular, but its AGPL licence puts conditions on public web apps. pypdfium2 has a permissive licence and reads text well. The cost: headers and page numbers had to be removed with our own code.

**Repeated headers and footers are removed.** Otherwise every piece of text contains the course name, and search results look more alike than they are.

**No OCR.** It needs a large extra install. A file with no text gets a clear message that suggests an OCR tool.

## Chunking

**160 words with 35 words of overlap.** Small enough to be about one idea, large enough to answer a question. It also fits the embedding model's limit of 512 tokens.

**A chunk never crosses a page.** Each chunk then has exactly one page number, so a citation cannot point to the wrong page. The cost: an idea that continues on the next page is split in two.

## Search

**Local embeddings with `bge-small-en-v1.5`.** It is free, private and runs on a CPU. The model file is about 65 MB. fastembed runs it without PyTorch, which matters on a free server with little memory.

**NumPy instead of a vector database.** A lecture has tens of chunks, not millions. Comparing with all of them is exact and takes milliseconds. A database such as FAISS or Chroma would add an install without a benefit at this size.

**Meaning search and keyword search together.** Meaning search alone put the right page first for only 67% of short queries such as "gini". With keyword search added, it was 94%. Rankings are merged by position (Reciprocal Rank Fusion), because the two raw scores use different scales.

**Two checks for "not in your material".** If nothing is similar enough (0.48), the model is not called at all. This blocked 6 of 10 unrelated test questions and no real ones. The rest are close enough to need judgement, so the language model makes the final check. No single cut-off can do both jobs: "How does a support vector machine work?" is not in the lectures, but it scores 0.74, higher than many real questions.

**A second look before saying "not found".** A small model refused 4 of 8 questions asked in everyday words, although search had found the right page. Now it restates the question in the lecture's terms and tries once more. This costs up to 2 extra requests, only when the first reply is a refusal.

## The AI model

**Groq by default, with Gemini and Ollama as options.** All have a free way to use them, and all accept the same chat format, so one class covers them. Paid models such as Claude and GPT were left out because the project must be free. `LLM_PROVIDER=custom` connects any other compatible server.

**The model cites source numbers, never page numbers.** It writes `[S2]`, and code looks up the page. An invalid number is removed. An answer with no valid citation is not shown.

**A wrong source number is corrected when the words are clear.** Models sometimes write a right fact with the wrong number. Code compares the words with every source, and changes the page only if another source fits much better. On 64 sample items it moved no correct page, and it repaired 707 of 756 numbers that were made wrong on purpose.

**Replies are checked before use.** Questions, cards and marks arrive as JSON. If something is wrong, the reason is sent back once for a correction. Broken items are dropped, and good ones are kept.

**Python recalculates every sum.** In the first live exam, 2 of 3 calculation questions had a wrong answer marked as right. Asking a second model to check would cost requests and could make the same mistake. Python is free and exact. Only plain numbers are checked, and a question with a wrong sum is replaced.

**"List all" questions read 10 pieces, others read 5.** More text costs tokens and can distract the model, so only questions that need many pages get it.

**Small batches.** Groq's free plan allows only a few thousand tokens per minute. Five questions at a time stay under it. If the limit is reached halfway, the student gets the questions that are ready.

## Exams

**Every question comes from a different part of the lecture where possible.** A test with a real small model showed why: it wrote all its questions from one slide.

**The model finds key points, and code gives the marks.** The model must quote the student's own words as evidence, and code checks that the quote is real. This came from a real failure: the model gave credit using words the student never wrote. The model's own comments were removed, because they mixed up questions and contradicted the marks.

**A marked exam always works.** Without an AI model, short answers are marked by key words, and the result is labelled as an estimate.

**Topics come from page numbers.** If the model named a topic for each question, one topic would soon have three names, and progress could not be tracked.

**Answers are saved after every click.** An exam lives in the database, not only in the browser, so a refresh or a locked phone loses nothing.

## Revise in 10 minutes

**Two steps: facts first, then the big picture.** Free AI plans cannot take a long lecture in one request. Each part gives its key facts, and a last request reads only those facts.

**Code checks that every topic is there.** A real small model skipped 4 of 8 pages without saying so. Forgotten topics are asked for once more, and any that are still missing are named. The cost is up to one extra request per part.

**A fact must be on its page.** Pushed for a fact from a summary slide, the live model wrote one from memory. Wrong facts shared 10% and 20% of their words with the slide, right ones 30% to 100%, so the limit is 25%. It comes from one lecture, and it is low on purpose.

**The PDF always fits on one page.** The text gets smaller, step by step, until it fits. The number and length of facts are limited, so it stays readable.

## Demo

**The demo has its own space.** Its example scores would otherwise mix with a student's real ones. Starting it again resets it, and leaving it changes nothing else.

**Real recorded answers, not invented ones.** The page says that they were recorded. Each one was compared with the lecture, and wrong ones were recorded again. Typed questions still search the lecture for real.

**Nothing to download.** The search vectors of the samples (about 37 KB) are part of the project. Without them, the first visitor after each restart would wait for a 65 MB model.

## Flashcards and progress

**Leitner boxes instead of SM-2.** The rule is simple to explain: know a card and it moves up a box, miss it and it goes back to the start. The waits are 1, 3, 7 and 16 days.

**Mastery counts exams more than cards.** Saying "I know it" is weaker evidence than answering a question, so a card counts half. Only the last 3 exams on a topic count, so improvement shows quickly.

**Keyboard: Space, arrow keys and U.** The hands stay in one place. Undo exists because one wrong key would otherwise hide a card for days.

## Interface

**Dark mode uses Streamlit's own theme.** Our switch presses Streamlit's hidden menu, so charts and menus change too, and nothing on the page is lost. The risk: a new Streamlit version may rename that menu. Then the switch falls back to reloading the page.

**Yellow is used only for page citations.** It looks like a highlighter, and it always means "this is where it came from".

**Fonts load from Google Fonts.** Atkinson Hyperlegible is designed to be easy to read. Without internet access, the app uses a system font.

**Text from files and from the AI is escaped.** A lecture that contains HTML or formatting cannot change the page. Images and links are removed too, because a browser would load a hostile image by itself and send data out in its address.

**ReportLab makes the PDF files.** It works on a small server without a browser. DejaVu fonts are included, because the built-in PDF fonts cannot show many symbols. Chinese and Arabic text is not supported in these files.

## Data

**Data is saved in `.studypilot` in your home folder, outside the project.** Uploads can then never be committed to Git by accident, and folder sync tools do not lock the database.

**The original upload is not kept.** Only its text, chunks and vectors are saved.

**Public mode gives each visitor a private space.** `STUDYPILOT_MULTIUSER=1` adds a long random code to the page address. This keeps visitors apart without accounts, but anyone with the full address can open that space. Only the server can create codes, and a space is deleted after 7 days without a visit.

**The owner's AI key is shared fairly.** On a public site, each visitor gets 40 requests an hour and everyone together gets 200. A visitor who connects their own key has no limit from us.

**One PDF is read at a time.** The PDF library crashes the whole program if two threads use it at once. A lock is simple and safe. The cost is that uploads wait for each other for a moment.

**A key pasted in the sidebar is never saved.** It lives only in that browser session.
