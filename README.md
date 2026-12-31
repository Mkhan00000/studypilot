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
| **Revise in 10 minutes** | Puts the whole lecture on one page: key facts with page numbers, your weak areas marked, 3 questions and a timer. |
| **Dashboard** | Shows topics covered, questions asked, exam scores, flashcard mastery and a ranked list of weak areas with the pages to read again. |

Also included: dark mode, exam results and revision pages as PDF, and flashcards you can study with the keyboard (Space, arrow keys and U to undo).

Two sample lectures come with a ready-made exam, flashcards and revision page, so you can try most of the app without an API key.

## Screenshots

| | |
|---|---|
| ![Answer with page badges](docs/screenshots/ask.jpg) **Answers with page numbers** | ![Exam results](docs/screenshots/exam.jpg) **Marked exam with pages to revise** |
| ![Flashcard in dark mode](docs/screenshots/flashcards.jpg) **Flashcards, in dark mode** | ![Revision page](docs/screenshots/revise.jpg) **Revise in 10 minutes** |
| ![Simple explanation](docs/screenshots/explain.jpg) **Explain it simply** | |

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

Get a free key from [Groq](https://console.groq.com/keys), open `.env` and paste the key after `GROQ_API_KEY=`. You can also skip this step and paste a key in the app's sidebar. Without any key, the sample exam, flashcards and revision page still work, and so do page search and the dashboard.

**3. Start the app**

```powershell
streamlit run app.py --server.address localhost
```

The app opens at http://localhost:8501. The `localhost` part keeps it private: without it, others on the same Wi-Fi could open your app too. The first upload downloads a small search model (about 65 MB), once only.

If PowerShell blocks the activate line, run `Set-ExecutionPolicy -Scope Process RemoteSigned` first. It only affects that window.

## Record a 60-second demo

A short video is the fastest way to show this project to an employer. This script is about 140 words, which fits in 60 seconds at a calm speed.

**Prepare (10 minutes)**

1. Connect a free Groq key, so that answers appear quickly.
2. Open the sample *Machine Learning Foundations*.
3. On **Mock exam**, choose the ready-made exam and answer everything except the last question. Your answers are saved, so you can leave the page. Get two wrong on purpose: weak areas look better than a perfect score.
4. On **Flashcards**, answer three or four cards. Miss at least one.
5. Close other tabs, hide your bookmarks and set the browser zoom to 110%.

**Record**

| Time | Show | Say |
|---|---|---|
| 0:00 | The **Your material** page. Point at the page count and topics. | "Reading slides feels like studying, but most of it is forgotten. StudyPilot turns a lecture into practice. It reads every page and prepares the search on my own computer." |
| 0:10 | **Ask questions.** Type: *Why does my model do badly on new data?* Click the yellow page badge. | "I ask in my own words. The answer is about overfitting, a word I never used. It shows the page, and code checks that the page is real." |
| 0:22 | Type: *Who won the World Cup?* | "If the lecture does not cover something, it says so." |
| 0:28 | **Mock exam.** Answer the last question and submit. Scroll to one wrong answer. | "It writes mock exams and explains each mistake. The AI judges my words, but code calculates the score." |
| 0:38 | **Flashcards.** Press Space, then the right arrow, twice. | "Cards I miss come back sooner." |
| 0:43 | **Revise in 10 minutes.** Scroll slowly, then switch on dark mode. | "Before an exam, the whole lecture fits on one page." |
| 0:50 | **Dashboard.** Stop on the weak areas. | "And it tells me what to revise next. I measured the search, and more than 400 tests check the code. The link is below." |

**Tips**

- On Windows 11, press **Windows + Shift + R** to record part of the screen. Clipchamp, which comes with Windows, can cut the waiting time.
- Record the screen first and your voice second. It is much easier to match them that way.
- Add captions, because many people watch without sound.
- Read each answer before you record it, and compare it with the page it cites. Both questions in this script worked with Groq, but the wording changes a little each time. If an answer looks wrong, ask another question and do not hide the problem in an interview.
- Do not practise too often on the same day. The free Groq key I tested allowed 100 requests a day, and a question uses 1 to 4 of them.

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
     |  best 5 pieces (10 for "list all"), labelled [S1], [S2]...
     v
 llm.py             Groq, Gemini or Ollama writes the text
     |
     v
 checks in code     [S2] becomes a real page number, invalid citations are removed
     |
     +--> qa.py          answers
     +--> exam.py        questions   --> scoring.py  marks
     |      arithmetic.py  recalculates every sum
     +--> flashcards.py  cards       --> storage.py  progress (SQLite)
     +--> explain.py     explanations        |
     +--> revise.py      one-page summary    v
                                       progress.py   weak areas
```

The AI model is not trusted. It never writes a page number, never adds up a score and never names a topic for the dashboard. Code does those jobs, so they can be tested.

### Project structure

```
app.py                 starts the app
studypilot/            all the logic, with no interface code
ui/                    theme, sidebar, charts and shared pieces
views/                 one file per page
assets/fonts/          fonts for the PDF files
sample_data/           two sample lectures with an exam, cards and a revision page
scripts/               search and answer evaluation, sample file maker
tests/                 automatic tests
.github/workflows/     runs the tests on every push to GitHub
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
| PDF export | ReportLab | Works on any server, with no browser or Word needed |
| Tests | pytest, Streamlit AppTest and Ruff | Logic, pages and code style are all checked |

## Quality checks

Run the tests. There are more than 400, and they need no API key:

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

These questions were written for the two sample lectures. They show that adding keyword search helped, but they are too few to promise the same result on every lecture.

Measure finished answers, with the AI model you connected:

```powershell
python scripts/evaluate_answers.py
```

| Test set | Result |
|---|---|
| 24 direct questions, such as "What is data leakage?" | 24 answered, 24 with the right page |
| 8 questions in everyday words, such as "Why does my model do badly on new data?" | 7 answered, 7 with the right page (first version: 4) |
| 4 follow-ups, such as "How do I fix it?" | 4 answered, 4 with the right page |
| 4 follow-ups about something else, such as "Who won the World Cup?" | 4 refused |
| 10 trick questions about things the lectures never explain | 9 refused |

This result is from Qwen2.5-3B, a very small free model that runs on a laptop. The same questions were used to improve the app, so expect lower numbers on new ones. The script checks pages and refusals, not whether each sentence is true. One answer counted as right cited the correct page but said that overfitting gives a *high* training error, when it is low. 
**With Groq (`openai/gpt-oss-120b`, the default)** 19 different questions were asked on 31 December 2026, and every cited page was compared with the lecture:

| Checked one by one | Result |
|---|---|
| 15 questions the lectures answer | 15 answered, no wrong page |
| 4 questions they do not, such as "Who invented backpropagation?" | 4 refused |
| 10 flashcards | 10 right, with the right page |
| 30 exam questions written after the fix below | 30 right answer keys, with the right page |

The first live exam was not good: **2 of its 3 calculation questions had the wrong answer marked as right.** The model chose an answer before it did the calculation. Now it must show its working first, and Python recalculates every sum. This is still a small check on two short lectures, so read the page when an answer matters.

## Security and privacy

I reviewed the first version as an attacker would, found 27 problems and fixed them all. [REVIEW.md](REVIEW.md) lists each one, and the risks that remain. The main protections:

- **Files:** limits on size, unpacked size, pages and words. The original upload is never saved, only its text.
- **AI text:** images, links and HTML are removed before it is shown, so a hostile PDF cannot send data out through the page.
- **Prompt injection:** uploaded text is marked as material, and code checks every page number, quote and score.
- **Keys:** read from `.env`, or kept only in the browser session. They are never saved or committed.
- **Public sites:** a private space for each visitor, deleted after 7 unused days, and an hourly limit on the shared AI key.

When an AI model is connected, your questions and the matching parts of your files are sent to that company. With Ollama, everything stays on your computer.

## What I learned

- **Splitting text decides what search can find.** Keeping each piece on one page made exact citations simple.
- **Meaning search is weak on short terms.** I found this by measuring, then fixed it by adding keyword search.
- **Prompts are requests, not guarantees.** Models invented sources and got sums wrong, so every reply is checked in code.
- **"I don't know" has to be designed.** Too strict is also wrong: at first, a small model refused half of the questions asked in everyday words.
- **Free limits shape the design.** Small batches and saving partial results keep the app usable.

## Known limits

- Scanned pages and pictures have no text, so they are skipped. Use a free OCR tool first.
- The search model is made for English.
- AI-written questions can be wrong. Sums are recalculated, but wrong words cannot be caught this way. Each question shows its page so you can check it.
- Free AI limits are small. The Groq key I tested allowed 100 requests a day. A question uses 1 to 4, an exam about 3, ten flashcards 2 and a revision page about 3.
- The 50-question check has not been run on Groq, because it needs most of a day's free requests. Gemini has not been tested.
- Very long files are summarised from evenly spread samples. Topics that did not fit are named on the page.
- Marks for short answers are a guide, not an official grade.

## Future improvements

1. Read scanned pages and diagrams with OCR.
2. Show the original page image next to each citation.
3. Add a larger test set with real lectures and questions from other students.
4. Add accounts, so progress follows a student across devices.
5. Plan revision by exam date.

## More documents

- [LEARNING.md](LEARNING.md) teaches every idea in this project from zero.
- [INTERVIEW.md](INTERVIEW.md) answers the 20 hardest questions about it.
- [REVIEW.md](REVIEW.md) is the security and quality review, with every problem and fix.
- [DEPLOY.md](DEPLOY.md) shows how to put the app online for free.
- [DECISIONS.md](DECISIONS.md) records why things were built this way.
- [PROGRESS.md](PROGRESS.md) lists what was done, in order.

## Licence

[MIT](LICENSE). The fonts in `assets/fonts` have their own free licence, included in that folder.
