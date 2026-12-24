# Architecture

**One idea: the AI understands language, our code makes the decisions.**

```
 plan (PDF/image) ──> read on our server ──> questions ──> student confirms ──┐
 catalog, timetable, guide ──> checked, then stored ──────────────────────────┤
                                                                              v
 request ──> name/number removed ──> Gemini ──> wishes ──> checked ──> schedule builder
                                                                              │
             student <── reasons + exact quotes <── all nine rules again <────┘
```

## Parts

| Part | Choice | Why |
|---|---|---|
| Website | React | Arabic (right to left) and English. The server sends codes, the website writes the sentences |
| Server | Python, FastAPI | Good tools for PDFs and images |
| Database | SQLite, one file | Nothing to install |
| Image reading | RapidOCR, on our own machine | A plan never leaves the server |
| Language | Gemini, called from one file only (`ai/llm.py`) | One place to control and log what goes out |

## Decisions

**The rules are plain code.** The engine uses no AI, no randomness and no clock, so the same request gives the same schedules. "Ignore the rules" has nothing to act on.

**Every schedule is checked twice.** The builder follows the rules while searching. A separate function then tests all nine again before a student sees the result, and once more when the student confirms.

**We do not trust the AI's answer.** Each wish must point to words the student wrote and be one of eight known kinds, otherwise it is dropped. For guide questions Gemini only names a sentence, and our code copies it from the guide. If its answer has a number that is not in that sentence or in the question, we show only the quote.

**Doubt becomes a question.** We calculate the GPA and hours ourselves and compare them with the printed ones. A picture is read in up to four ways until they match. What stays unclear is asked, and nothing is used before the student confirms.

**Conditions and preferences are different.** A condition is never broken: if nothing fits, we name the condition in the way. A preference can be missed, and we say why and how many hours would be possible with it.

**A bad upload changes nothing.** A new file is checked together with the other two, and replaces the old one only if everything fits.

**It works without the AI.** If Gemini fails, a small parser of our own reads common requests, and guide results are marked as "closest text".

## The six conditions

| Condition | Where it is enforced |
|---|---|
| 1. Nothing invented | Courses come only from the uploaded files, quotes only from the guide |
| 2. Say so when there is no answer | `ai/guide_qa.py` refers to Admission and Registration (article 19) |
| 3. Own data only | Every query is limited to the logged-in user. Another student's link answers "not found" |
| 4. No name or number to the AI | Plans are never sent, `ai/redact.py` cleans typed text, and `ai_log` keeps what was sent |
| 5. Text is data | Only checked wishes reach the engine |
| 6. Arabic and English | One path for both. Spelling variants such as الإنذار / الانذار are treated as equal |

## Known limits

- Only the limits of a main term are applied, not the 9-hour summer limit.
- A bad photo can take around 15 seconds to read, because it is read several times.
- A course with the same name in another department is mentioned, never scheduled.
- A name the student did not register with cannot be recognised in typed text.
