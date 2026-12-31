# How good is StudyPilot, and how do we know?

Every number here comes from the two short sample lectures. The same questions were used to improve the app, so expect lower numbers on your own lectures.

## Automatic tests

There are more than 400. They need no API key, because a fake model returns prepared replies, including broken ones.

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest
```

## Search

```powershell
.venv\Scripts\python scripts/evaluate_retrieval.py
```

| Test set | Right page first | Right page in top 3 |
|---|---|---|
| 24 full questions | 92% | 100% |
| 18 short queries, meaning only | 67% | 83% |
| 18 short queries, meaning and exact words | 94% | 100% |

## Finished answers, with a very small model

This was measured with Qwen2.5-3B, a free model that runs on a laptop. It needs an AI model, and about 75 requests:

```powershell
.venv\Scripts\python scripts/evaluate_answers.py
```

| Test set | Result |
|---|---|
| 24 direct questions, such as "What is data leakage?" | 24 answered, 24 with the right page |
| 8 questions in everyday words, such as "Why does my model do badly on new data?" | 7 answered, 7 with the right page (first version: 4) |
| 4 follow-ups, such as "How do I fix it?" | 4 answered, 4 with the right page |
| 4 follow-ups about something else, such as "Who won the World Cup?" | 4 refused |
| 10 trick questions about things the lectures never explain | 9 refused |

The script checks pages and refusals, not whether each sentence is true. One answer cited the correct page but said that overfitting gives a *high* training error, when it is low.

## Live results with Groq

On 31 December 2026, texts written by `openai/gpt-oss-120b`, the default model, were compared with the lectures one by one.

| Checked | Result |
|---|---|
| 15 questions the lectures answer | 15 answered, no wrong page |
| 4 questions they do not, such as "Who invented backpropagation?" | 4 refused |
| 10 flashcards | 10 right, with the right page |
| 30 exam questions, after the fix below | 30 right answer keys, with the right page |
| 12 explanations | 8 right, 4 with a mistake |

**What went wrong, and what changed**

- In the first live exam, 2 of 3 calculation questions had the wrong answer marked as right. The model chose an answer before it calculated. Now it shows its working first, and Python recalculates every sum.
- 2 of 18 facts on a revision page cited a page that did not contain them. Now a fact must share enough words with its page.
- 2 explanations gave a wrong number without showing the sum, such as "the average is about 240" for 300 and 250. Now every number needs its full sum, so that Python can check it.
- 2 explanations had wrong words, such as a comparison the wrong way round. **Code cannot catch this.** The page says that explanations can contain mistakes and links to the lecture.
- "Why does my model do badly on new data?" got a right answer that also blamed data leakage. That can happen in real life, but the lecture does not say it.

## Not tested yet

- Real lectures from real courses.
- Google Gemini.
- The 50-question script with Groq, because it needs most of a day's free requests.
