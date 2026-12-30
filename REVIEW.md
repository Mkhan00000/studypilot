# Review of version 1

I reviewed StudyPilot twice at once: as a hiring manager reading the code, and as a security auditor trying to break it. Every problem marked **Proven** was reproduced with a script or in the browser before it was fixed.

## Problems found, most serious first

| # | Severity | Problem | Evidence |
|---|---|---|---|
| 1 | Critical | Two people uploading PDFs at the same moment crash the whole app for everyone. The PDF library cannot run in several threads at once. | Proven: 8 uploads at once ended the program with a memory error |
| 2 | High | A hostile PDF can make an answer show a picture from any website. The browser loads it by itself, so the answer can leak to a stranger. | Proven: two of four attack styles passed the filter |
| 3 | High | Refreshing the page during an exam loses every answer. A locked phone does the same. | Answers lived only in the browser session |
| 4 | High | Wrong page numbers when the lecture itself uses names such as S1 and S2, which are common in AI courses. They were read as citations. | Proven: two false citations in one sentence |
| 5 | High | No limit on pages or words, and a 0.4 MB file that unpacks to 400 MB was accepted. One upload could freeze a public site. | Proven |
| 6 | High | On a public site, one visitor could use up the owner's free AI allowance. | No limit existed |
| 7 | High | On a public site, uploads stayed forever, any made-up space code was accepted, and nothing told visitors about privacy. | Read in the code |
| 8 | Medium | Real content was deleted as "page numbers": a slide ending in 42, or a page ending in 1024. Slides that share a title lost the title. | Proven |
| 9 | Medium | Options are shuffled, but "Both A and B" and "option B is wrong because..." still pointed to the old letters. | Proven |
| 10 | Medium | An unfinished exam disappeared after another file was added. | Proven |
| 11 | Medium | Refreshing the page lost the whole chat. | Chat lived only in the browser session |
| 12 | Medium | If the AI failed, the student's question vanished and had to be typed again. | Seen in the browser |
| 13 | Medium | Testing a wrong key removed the working key. | Read in the code |
| 14 | Medium | On the Explain page, old typed text silently beat a newly chosen topic. | Read in the code |
| 15 | Medium | Nothing said that parts of a file are sent to Groq or Google when an AI model is connected. | Seen in the browser |
| 16 | Medium | The dashboard mixed one file's topics with every file's questions and exam scores. | Read in the code |
| 17 | Medium | Exam times used the server's clock, so they would be hours wrong online. | Read in the code |
| 18 | Medium | Text without spaces, such as Chinese or a badly made PDF, became one giant piece that search cannot use. | Proven: one piece of 9,600 characters |
| 19 | Medium | Text inside PowerPoint SmartArt was skipped without a warning. | Read in the code |
| 20 | Medium | A file added before an AI key was connected kept poor topics forever. | Read in the code |
| 21 | Medium | One wrong tap on "I know it" hid a card for days, with no undo. "Discard exam" also had no confirmation. | Seen in the browser |
| 22 | Low | The internal word NOT_FOUND could appear inside a long answer. | Proven |
| 23 | Low | A file or an exam answer could close the tags that separate it from the instructions to the AI. | Proven |
| 24 | Low | A student's own file with a sample's name got the sample's exam. Two files with the same name looked identical. | Proven |
| 25 | Low | "3. Text" lost its number, and code such as `a < b` showed as `a &lt; b`. | Proven |
| 26 | Low | Text of a deleted file stayed in memory. | Read in the code |
| 27 | Low | No automatic tests on GitHub, no licence, no code style check, and one package that was never used. | Seen in the project |

