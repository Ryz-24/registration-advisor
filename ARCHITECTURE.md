# Architecture

The system follows one principle: **the AI model interprets language, and deterministic code makes every decision.** The model never sees a study plan, never evaluates a rule and never selects a course.

```mermaid
flowchart LR
    A[Catalog, timetable, guide] --> B[Validation]
    P[Study plan] --> Q[Local reading] --> R[Student confirms]
    T[Student request] --> S[Personal data removed] --> G[Gemini] --> V[Checked wishes]
    B --> E[Schedule builder]
    R --> E
    V --> E
    E --> C[Nine-rule check] --> O[Schedules, reasons, quotes]
```

## Components

| Component | Technology | Reason |
|---|---|---|
| Frontend | React | Supports Arabic (right to left) and English. The API returns codes, and the interface turns them into sentences |
| Backend | Python, FastAPI | Strong libraries for PDF and image processing |
| Database | SQLite | A single file with no installation |
| Image reading | RapidOCR, run locally | Study plans never leave the server |
| Language model | Gemini, called from a single module | One point to control and log outgoing data |

## Design decisions

**Rules as code.** The engine uses no AI and no randomness, so the same request on the same data gives the same schedules. Instructions such as "ignore the rules" have nothing to act on.

**Independent verification.** The builder applies the rules while searching. A separate function checks all nine again before a schedule is displayed, and once more when it is confirmed.

**Untrusted AI output.** Each extracted wish must refer to words present in the student's message and match one of eight supported types; otherwise it is discarded. For questions, the model only identifies sentences in the guide, and the backend copies the quotes. An answer containing a number found in neither the quotes nor the question is withheld, and only the quotes are shown.

**Uncertainty becomes a question.** GPA and completed hours are calculated and compared with the printed values. An image is read in several ways until the totals match. Anything still unclear is put to the student, and no data is used before the student confirms it.

**Conditions and preferences.** A condition is never relaxed. If no schedule satisfies it, the system names the condition responsible. An unmet preference is reported with the number of hours that would be possible if it were met.

**Safe uploads.** A new file is validated together with the existing ones and replaces the previous version only if it is valid.

**Graceful degradation.** Several Gemini models are tried in turn. If none responds, a built-in parser handles common requests, and guide results are marked as approximate.

## Compliance with the brief

| Condition | Implementation |
|---|---|
| 1. No invented information | Courses come only from the uploaded files, and quotes only from the guide |
| 2. No guessing | Questions the guide does not cover are referred to Admission and Registration (article 19) |
| 3. Data isolation | Every query is restricted to the authenticated user on the server. Requests for another student's schedule return "not found" |
| 4. Privacy | Plans are never sent to the model. The student's registered name and number are removed from typed text, and outgoing requests are logged |
| 5. Input as data | Only validated wishes reach the engine |
| 6. Arabic and English | Both follow the same path, and spelling variants such as الإنذار and الانذار are treated as equal |

## Known limitations

- Only main-term limits are applied, not the nine-hour summer limit.
- Low-quality images are read several times and can take around 15 seconds.
- Courses with the same name in another department are mentioned but not scheduled.
- Names other than the one a student registered with are not detected in typed text.
