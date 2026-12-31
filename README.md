# StudyPilot

**Turn your lecture slides into practice: ask questions, take mock exams and see what to revise next, with a page number on every answer.**

**[Try the live demo](https://studypilot-mkhan.streamlit.app/?demo=1)**: no upload, no account, about 30 seconds.

![An answer with yellow page badges, and an honest "I could not find this in your material"](docs/screenshots/ask.jpg)

Reading slides again feels like studying, but testing yourself works better. StudyPilot reads a PDF or PowerPoint file and turns it into questions, flashcards and a revision plan. It answers only from your lecture, and when the lecture does not cover something, it says so.

## Features

| | |
|---|---|
| **Mock exams that explain your mistakes.** Multiple choice and short answers at three levels. Marks, explanations and pages appear after you submit. | ![A marked exam with topics to revise](docs/screenshots/exam.jpg) |
| **Flashcards that come back at the right time.** Missed cards return in a minute, known ones after 1, 3, 7 and 16 days. Study with the keyboard, or export to Anki. | ![A flashcard in dark mode](docs/screenshots/flashcards.jpg) |
| **Revise in 10 minutes.** The whole lecture on one page, with your weak areas marked, three questions and a timer. | ![The one-page revision sheet](docs/screenshots/revise.jpg) |
| **Explain it simply.** Any topic from zero, with an everyday comparison, a worked example and three check questions. | ![A simple explanation of gradient descent](docs/screenshots/explain.jpg) |
| **A dashboard that says what to do next.** Exam scores, flashcard progress, and weak topics with the pages to read again. | ![The dashboard with weak areas](docs/screenshots/dashboard.jpg) |

Also included: dark mode, and exam results and revision pages as PDF.

## Try it in 30 seconds

Open the [live demo](https://studypilot-mkhan.streamlit.app/?demo=1), or start the app yourself and click **Try the demo**. It opens a sample lecture with example progress and guides you through all six features. There is nothing to upload and no API key to get. If the live demo is asleep, click the button on the page to wake it, which takes about a minute.

![The first page of the demo](docs/screenshots/material.jpg)

The demo's answers and explanations were recorded from the real app. Its exam, flashcards and revision page were prepared in advance, and its scores are examples.

## How it works

```mermaid
flowchart LR
    A["PDF or PowerPoint"] --> B["Text of each page,<br>in small pieces"]
    B --> C["Search by meaning<br>and by exact words"]
    Q["Your question"] --> C
    C --> D["An AI model writes,<br>using only the best pieces"]
    D --> E["Code checks pages,<br>quotes and sums"]
    E --> F["Answers, exams,<br>cards, revision page"]
```

This pattern is called RAG (retrieval-augmented generation). The important part is the last check. **The AI model never writes a page number and never adds up a score.** Code does both, and code can be tested.

## Tech stack

| Part | Tool | Why |
|---|---|---|
| Interface | Streamlit | A complete web app in Python |
| Reading files | pypdfium2, python-pptx | Accurate, with permissive licences |
| Search by meaning | fastembed (`bge-small-en-v1.5`) and NumPy | Runs on a normal computer, free |
| Search by words | BM25, written from scratch | Finds short exact terms such as "gini" |
| AI model | Groq, Google Gemini or Ollama | All have a free option |
| Progress | SQLite | One file, no server |
| Quality | pytest and Ruff | More than 400 tests, and none needs an API key |

## Run it yourself

You need [Python 3.12](https://www.python.org/downloads/) and [Git](https://git-scm.com/downloads). These commands are for Windows PowerShell. On Mac or Linux, write `python3` for `python`, and `.venv/bin/python` for `.venv\Scripts\python`.

**1. Get the code**

```powershell
git clone https://github.com/Mkhan00000/studypilot.git
cd studypilot
```

**2. Install it** (a few minutes, once)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

**3. Start it**

```powershell
.venv\Scripts\python -m streamlit run app.py --server.address localhost
```

The app opens at http://localhost:8501. Click **Try the demo**, or add your own lecture. The first upload downloads a small search model (about 65 MB), once.

**To get AI answers about your own lectures**, get a free key from [Groq](https://console.groq.com/keys) and paste it under **AI model** in the sidebar. To keep it for next time, copy `.env.example` to `.env` and paste the key there. Git ignores that file.

To put the app online for free, follow [DEPLOY.md](DEPLOY.md).

## How good is it?

| Measured on the two sample lectures | Result |
|---|---|
| Search finds the right page first, 24 full questions | 92% |
| The same for 18 short queries, by meaning only | 67% |
| The same for 18 short queries, meaning and exact words together | 94% |
| Live AI (Groq): questions the lectures answer | 15 of 15 answered, no wrong page |
| Live AI (Groq): questions they do not | 4 of 4 refused |

**A right page does not make every sentence right.** While recording the demo, 4 of 12 explanations contained a mistake. Wrong sums are now caught by code, but wrong words are not. These are small tests on short lectures. [docs/QUALITY.md](docs/QUALITY.md) has every number, the failures and how to repeat the tests.

## Privacy and security

- Search runs on your computer. When an AI model is connected, your questions and the matching parts of your files are sent to that company. With Ollama, nothing leaves your computer.
- API keys stay in `.env` or in the browser session. They are never saved anywhere else.
- Uploaded files are treated as hostile. [REVIEW.md](REVIEW.md) lists the 27 problems found in the first version, how each was fixed, and the risks that remain.

## What I learned

- **How text is split decides what search can find.** Keeping each piece on one page made exact page numbers simple.
- **Search by meaning is weak on short terms.** Measuring showed it, and adding search by exact words fixed it.
- **A prompt is a request, not a guarantee.** In the first live exam, 2 of 3 calculation questions had the wrong answer marked as right. Now code recalculates every sum.
- **"I don't know" has to be designed.** Too strict is also wrong: at first, the app refused half of the questions asked in everyday words.
- **Free limits shape the design.** Small requests, saved partial results and a demo without any AI keep the app usable.

## Roadmap

1. Test with real lectures and questions from other students.
2. Read scanned pages and diagrams.
3. Show the original page next to each citation.
4. Accounts, so progress follows a student to every device.
5. A revision plan that works back from the exam date.

**Known limits:** scanned pages are skipped, search works best in English, marks for short answers are a guide, and free AI plans are small. The Groq key used for testing allowed 100 requests a day, about 45 questions.

## How it was built

I built StudyPilot as a Year 3 Data Science and AI student, with an AI coding assistant that wrote most of the code. I set the idea, the requirements and the quality rules. [DECISIONS.md](DECISIONS.md) explains why it works the way it does, and [LEARNING.md](LEARNING.md) teaches every idea in it from zero.

## Licence

[MIT](LICENSE). The fonts in `assets/fonts` have their own free licence, included in that folder.
