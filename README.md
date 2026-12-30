# StudyPilot

StudyPilot turns lecture slides into active practice. Upload a PDF or PowerPoint file, and you can ask it questions, take a mock exam, study flashcards and see what to revise next. Every answer shows the exact page or slide it came from. If your lecture does not cover something, StudyPilot says so instead of guessing.

It runs on free tools. The search part works fully on your own computer.

![Dashboard with weak areas, exam scores and topic mastery](docs/screenshots/dashboard.jpg)

## Features

| Feature | What it does |
|---|---|
| **Upload** | Reads PDF and PPTX files page by page, with live progress. Shows pages, words, reading time and topics found. |
| **Ask questions** | Answers only from your material, with badges that show the exact pages. Follow-up questions such as "why is that?" work too. |
| **Mock exam** | Writes multiple-choice and short-answer questions at three levels. Answers, explanations and pages appear only after you submit. |
| **Flashcards** | Makes flip cards. Cards you miss come back in about a minute, and cards you know come back after 1, 3, 7, then 16 days. Exports to Anki. |
| **Explain it simply** | Explains a topic or a pasted paragraph from zero, with an analogy, a worked example and 3 check questions. |
| **Dashboard** | Shows topics covered, questions asked, exam scores, flashcard mastery and a ranked list of weak areas with the pages to read again. |

Two sample lectures are included, with a ready-made exam and flashcards, so you can try most of the app without an API key.

## Screenshots

| | |
|---|---|
| ![Answer with page badges](docs/screenshots/ask.jpg) **Answers with page numbers** | ![Exam results](docs/screenshots/exam.jpg) **Marked exam with pages to revise** |
| ![Flashcard](docs/screenshots/flashcards.jpg) **Flashcards** | ![Simple explanation](docs/screenshots/explain.jpg) **Explain it simply** |

## Run it in 3 steps

You need [Python 3.12](https://www.python.org/downloads/) and [Git](https://git-scm.com/downloads). The commands are for Windows PowerShell. On Mac or Linux, use `python3` in place of `python`, `source .venv/bin/activate` in place of the activate line, and `cp` in place of `copy`.

**1. Get the code and install it**

```powershell
git clone https://github.com/YOUR-USERNAME/studypilot.git
cd studypilot
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**2. Add a free AI key (optional)**

```powershell
copy .env.example .env
```

Get a free key from [Groq](https://console.groq.com/keys), open `.env` and paste the key after `GROQ_API_KEY=`. You can also skip this step and paste a key in the app's sidebar. Without any key, the sample exam, the sample flashcards, page search and the dashboard still work.

**3. Start the app**

```powershell
streamlit run app.py --server.address localhost
```

The app opens at http://localhost:8501. The `localhost` part keeps it private: without it, others on the same Wi-Fi could open your app too. The first upload downloads a small search model (about 65 MB), once only.

If PowerShell blocks the activate line, run `Set-ExecutionPolicy -Scope Process RemoteSigned` first. It only affects that window.

## How it works

```
 PDF / PPTX
     |
     v
 extraction.py      text of each page, with its page number
     |
     v
 chunking.py        overlapping pieces of up to 160 words, never crossing a page
     |
     v
 embeddings.py      each piece becomes 384 numbers (local model, free)
     |
     v
 vector_store.py    saved on disk with NumPy
     |
     |        question
     |           |
     v           v
 retrieval.py       search by meaning + search by exact words, merged
     |
     |  best 5 pieces, labelled [S1] to [S5]
     v
 llm.py             Groq, Gemini or Ollama writes the text
     |
     v
 checks in code     [S2] becomes a real page number, invalid citations are removed
     |
     +--> qa.py          answers
     +--> exam.py        questions   --> scoring.py  marks
     +--> flashcards.py  cards       --> storage.py  progress (SQLite)
     +--> explain.py     explanations        |
                                             v
                                       progress.py   weak areas
```

The AI model is not trusted. It never writes a page number, never adds up a score and never names a topic for the dashboard. Code does those jobs, so they can be tested.

### Project structure

```
app.py                 starts the app
studypilot/            all the logic, with no interface code
ui/                    theme, sidebar, charts and shared pieces
views/                 one file per page
sample_data/           two sample lectures, one exam, one set of cards
scripts/               search evaluation and sample file maker
tests/                 automatic tests
```

## Tech stack

| Part | Tool | Why |
|---|---|---|
| Interface | Streamlit | A complete web app in Python |
| PDF and PPTX reading | pypdfium2, python-pptx | Accurate, with permissive licences |
| Embeddings | fastembed with `BAAI/bge-small-en-v1.5` | Runs on a normal CPU, without the large PyTorch install |
| Vector search | NumPy | Exact and simple. Fast enough for thousands of pieces |
| Keyword search | BM25, written from scratch | Finds short exact terms such as "gini" |
| Language model | Groq, Google Gemini or Ollama | All have a free option and share one chat format |
| Progress | SQLite | One file, no server |
| Tests | pytest and Streamlit AppTest | Logic and pages are both tested |

## Quality checks

Run the tests:

```powershell
pip install -r requirements-dev.txt
python -m pytest
```

Measure the search quality:

```powershell
python scripts/evaluate_retrieval.py
```

| Test set | Right page first | Right page in top 3 |
|---|---|---|
| 24 full questions | 92% | 100% |
| 18 short queries, meaning only | 67% | 83% |
| 18 short queries, meaning + keywords | 94% | 100% |

I wrote these questions for the two sample lectures. They show that adding keyword search helped, but they are too few to promise the same result on every lecture.

## What I learned

- **Splitting text decides what search can find.** Keeping each piece on one page made exact citations simple.
- **Meaning search is weak on short terms.** I found this by measuring, then fixed it by adding keyword search.
- **Prompts are requests, not guarantees.** Models invented sources and miscounted, so every reply is checked in code.
- **"I don't know" has to be designed.** One check runs before the model is called, and another uses the model's own judgement.
- **Free limits shape the design.** Small batches and saving partial results keep the app usable.

## Known limits

- Scanned pages and pictures have no text, so they are skipped. Use a free OCR tool first.
- The search model is made for English.
- AI-written questions can be wrong. Each one shows its page so you can check it.
- Marks for short answers are a guide, not an official grade.

## Future improvements

1. Read scanned pages and diagrams with OCR.
2. Show the original page image next to each citation.
3. Add a larger test set with real lectures, and score answer quality as well as search.
4. Add accounts, so progress follows a student across devices.
5. Plan revision by exam date.

## More documents

- [LEARNING.md](LEARNING.md) teaches every idea in this project from zero.
- [DEPLOY.md](DEPLOY.md) shows how to put the app online for free.
- [DECISIONS.md](DECISIONS.md) records why things were built this way.
- [PROGRESS.md](PROGRESS.md) lists what was done, in order.
