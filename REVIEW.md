# Review of version 1

I reviewed StudyPilot twice at once: as a hiring manager reading the code, and as a security auditor trying to break it. Every problem marked **Proven** was reproduced with a script or in the browser before it was fixed.

**Result: all 27 problems are fixed.** Fixes were committed one by one, and the tests passed before each commit.

## Problems found, most serious first

| # | Severity | Problem | Evidence | Fix |
|---|---|---|---|---|
| 1 | Critical | Two people uploading PDFs at the same moment crash the whole app for everyone. The PDF library cannot run in several threads at once. | Proven: 8 uploads at once ended the program with a memory error | One PDF is read at a time, behind a lock. The same attack now runs without a failure |
| 2 | High | A hostile PDF can make an answer show a picture from any website. The browser loads it by itself, so the answer can leak to a stranger. | Proven: two of four attack styles passed the filter | Images, links and HTML are removed from AI text before it is shown |
| 3 | High | Refreshing the page during an exam loses every answer. A locked phone does the same. | Answers lived only in the browser session | Every answer is saved as it is given, and is still there after a refresh |
| 4 | High | Wrong page numbers when the lecture itself uses names such as S1 and S2, which are common in AI courses. They were read as citations. | Proven: two false citations in one sentence | Names such as S1 inside a lecture are hidden from the model and restored later |
| 5 | High | No limit on pages or words, and a 0.4 MB file that unpacks to 400 MB was accepted. One upload could freeze a public site. | Proven | Limits on pages, words, files and unpacked size, all checked before reading |
| 6 | High | On a public site, one visitor could use up the owner's free AI allowance. | No limit existed | 40 AI requests per visitor and 200 in total each hour. Visitors can add their own key |
| 7 | High | On a public site, uploads stayed forever, any made-up space code was accepted, and nothing told visitors about privacy. | Read in the code | Only codes made by the server work, unused spaces are deleted after 7 days, and a notice explains privacy |
| 8 | Medium | Real content was deleted as "page numbers": a slide ending in 42, or a page ending in 1024. Slides that share a title lost the title. | Proven | A number is removed only when it counts up with the pages. Shared slide titles stay |
| 9 | Medium | Options are shuffled, but "Both A and B" and "option B is wrong because..." still pointed to the old letters. | Proven | Letters in options and explanations are changed along with the shuffle |
| 10 | Medium | An unfinished exam disappeared after another file was added. | Proven | An unfinished exam stays until it is submitted or discarded |
| 11 | Medium | Refreshing the page lost the whole chat. | Chat lived only in the browser session | The chat is saved, with a button to clear it |
| 12 | Medium | If the AI failed, the student's question vanished and had to be typed again. | Seen in the browser | The question stays on screen with a button to try again |
| 13 | Medium | Testing a wrong key removed the working key. | Read in the code | A new key is tested first and replaces the old one only if it works |
| 14 | Medium | On the Explain page, old typed text silently beat a newly chosen topic. | Read in the code | Choosing a topic empties the text box, and typing clears the topic, so only one can be active |
| 15 | Medium | Nothing said that parts of a file are sent to Groq or Google when an AI model is connected. | Seen in the browser | The AI model menu says what is sent and to whom, and so does the notice on a public site |
| 16 | Medium | The dashboard mixed one file's topics with every file's questions and exam scores. | Read in the code | One filter now applies to the whole dashboard |
| 17 | Medium | Exam times used the server's clock, so they would be hours wrong online. | Read in the code | Times use the visitor's own time zone |
| 18 | Medium | Text without spaces, such as Chinese or a badly made PDF, became one giant piece that search cannot use. | Proven: one piece of 9,600 characters | Very long runs of text without spaces are now split too |
| 19 | Medium | Text inside PowerPoint SmartArt was skipped without a warning. | Read in the code | SmartArt text is now read |
| 20 | Medium | A file added before an AI key was connected kept poor topics forever. | Read in the code | A button improves the topics once a model is connected |
| 21 | Medium | One wrong tap on "I know it" hid a card for days, with no undo. "Discard exam" also had no confirmation. | Seen in the browser | An undo button for flashcards, and a confirmation before an exam is discarded |
| 22 | Low | The internal word NOT_FOUND could appear inside a long answer. | Proven | It is replaced with normal words |
| 23 | Low | A file or an exam answer could close the tags that separate it from the instructions to the AI. | Proven | Tag characters in files and answers are made harmless |
| 24 | Low | A student's own file with a sample's name got the sample's exam. Two files with the same name looked identical. | Proven | Samples are recognised by their content, and a repeated name gets a number |
| 25 | Low | "3. Text" lost its number, and code such as `a < b` showed as `a &lt; b`. | Proven | Numbered lines and code are shown as they are |
| 26 | Low | Text of a deleted file stayed in memory. | Read in the code | A deleted file is also removed from memory |
| 27 | Low | No automatic tests on GitHub, no licence, no code style check, and one package that was never used. | Seen in the project | Tests run on every GitHub push, with a licence and a style check. The unused package is gone |

## Found later, while testing the new features

| Severity | Problem | Fix |
|---|---|---|
| High | The new revision page skipped 4 of 8 pages without a word, when tested with a real small model. | Code checks that every topic has a fact, asks again about forgotten ones, and names any that are still missing |
| High | A small model refused 4 of 8 fair questions asked in everyday words, such as "Why does my model do badly on new data?" | Before saying "not found", the app restates the question in the lecture's terms and tries once more |
| High | After one answer, "Who won the World Cup?" got the same answer again. The model had turned the new question back into the old one. | A rewritten follow-up must keep the student's words and must not repeat an earlier question |
| High | A right fact could show the wrong page, because the model wrote the wrong source number. | Code compares the words with every source and corrects clear mistakes |
| Medium | The AI's comment on an exam answer mixed up two questions and praised a point that was marked as missing. | The comment is gone. The list of key points and the model answer already show what to improve |
| Medium | The dark mode switch reloaded the page, which reset the open flashcard. | It now changes the colours without a reload |

## Found with the live Groq model

| Severity | Problem | Fix |
|---|---|---|
| Critical | 2 of 3 calculation questions in the first live exam had a wrong answer marked as right. One explanation even said "The correct answer is 0.82, not 0.78", and 0.78 was marked. | The model works the answer out before it writes options. Python recalculates every sum in exams, cards, explanations and revision pages, and refuses wrong ones |
| High | 2 of 18 facts on a revision page cited a slide that does not contain them. Asked for a fact from a title or summary slide, the model wrote one from memory. | A fact must share enough words with its page, or it is refused |
| Medium | A question about precision and recall lost its recall point, because code kept only the first 4 key points. | No key point is dropped |
| Medium | "List all the ways to..." missed a page that ranked 7th, because only 5 pieces were read. | Questions that ask for a full list read 10 |
| High | 2 of 12 explanations gave a wrong number without its sum, such as "the average is about 240" for 300 and 250. | Every number now needs its full sum, so that Python can check it. The page also says that explanations can contain mistakes |
| Low | When the daily limit was used up, the app said to wait a minute. | It now says that today's allowance is used up, and what to do |

## Known risks that remain

Nothing here is hidden, and each one has a reason.

| Risk | Why it is accepted for now |
|---|---|
| Uploaded files are read inside the main program. A new bug in the PDF library could still stop it. | A separate, locked-down process is the right answer for a real product, and too much for a demo. |
| Anyone with the full `?space=...` link can open that private space. | It works like a secret link. Real accounts would fix it. |
| A visitor can open the site again to get a new hourly share of the AI. | The total limit for the whole site still holds. |
| A file can still try to influence the AI's words (prompt injection). | No prompt can fully stop this. The model has no tools, and code checks pages, quotes and scores. |
| Pillow 13.0.0 has a published weakness (CVE-2026-137940) in its ImageMath part, with no fixed version yet. | StudyPilot never uses that part. Update Pillow when a fix is released. |
| Fonts load from Google, which therefore sees the visitor's IP address. | It is normal for web pages. Self-hosted fonts would avoid it. |
| A flashcard that starts with `=` could act as a formula if the Anki file is opened in Excel. | The file is made for Anki, which shows it as text. |

## Check before publishing

On 31 December 2026, every version of every file in the Git history was searched for keys, passwords, email addresses, names and computer paths.

- `.env` was never committed, and no key is in any commit.
- The sample slides carried the name of a library author. It was removed.
- Commits contained a private email address. It was replaced with GitHub's no-reply address before the first push. [DEPLOY.md](DEPLOY.md) shows how to do the same.

## Limits of this review

- One reviewer built the app and also reviewed it. A second pair of eyes will find more.
- The AI features were tested with a small free model, and with Groq on the two sample lectures. Gemini has not been tested. `scripts/evaluate_answers.py` measures any model you connect.
- **A right page does not prove a right sentence.** With the small test model, one answer cited the correct page but described overfitting wrongly. Groq got the same question right, but wrong sentences are only caught when they contain a sum. Students should open the original text for anything important.
- The GitHub workflow has not run yet, because the project is not on GitHub.
