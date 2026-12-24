# 🩹 Self-Healing Data Cleaning Agent

An agentic AI system built with **LangGraph** that cleans messy CSV files by **writing its own Python cleaning code, running it, checking the result, and fixing its own mistakes** in a retry loop until the data passes review.

Upload a messy CSV, and the agent returns a cleaned file, the code it wrote, and a plain-English report of what was fixed.

![Agent workflow](graph.png)

---

## Why this project

Cleaning a messy dataset by hand takes hours. A single LLM call that writes cleaning code is fragile: if the code crashes or leaves the data dirty, you are stuck. This agent closes that gap. It treats every crash or quality problem as feedback and tries again.

## How it works

```text
START → profile_data → write_code → run_code → validate_data → router
                           ↑                                      │
                           └────────────── retry ─────────────────┤
                                                                  ├─ success → make_report → END
                                                                  └─ give_up (max attempts) → END
```
| Node | Type | What it does |
|---|---|---|
| `profile_data` | Code | Summarizes the messy data: shape, duplicates, and per-column dtype, nulls, unique count and sample values |
| `write_code` | LLM | Gemini writes a `clean(df)` function from the profile. On a retry it also sees its previous code and the error |
| `run_code` | Code | Executes the generated code with `exec()` on a **copy** of the data and catches any crash |
| `validate_data` | Code + LLM | Hard checks first, then an LLM reviewer compares the before and after profiles |
| `router` | Code | Decides: success, retry, or give up after `MAX_ATTEMPTS` |
| `make_report` | Code + LLM | Code computes exact numbers; the LLM explains what was fixed |

## Key techniques

### 1. Self-healing retry loop (cycles in LangGraph)
The graph is not a straight line. When validation fails, a conditional edge sends the error back to `write_code`, so the LLM sees what went wrong and fixes it. An `attempts` counter in the state stops the loop after `MAX_ATTEMPTS` so it can never run forever.

### 2. Structured output with Pydantic
Instead of parsing free text with regex, Gemini fills Pydantic "forms" (`Cleaningcode`, `Review`, `Report`). The code is read directly from `result.code`, and the report parts always exist in a fixed shape.

### 3. LLM-as-a-judge validation
A second LLM call acts as a strict data quality reviewer. It receives the profile **before** and **after** cleaning, compares them, and returns a list of real remaining problems. An empty list means the data is clean. This catches problems that are hard to hard-code, such as fake missing values (`'ERROR'`, `'UNKNOWN'`), damaged columns, or over-cleaning.

### 4. Hybrid validation (deterministic guardrails + LLM judgment)
Two exact checks run in plain code before the judge, because a summary cannot reveal them reliably:
- the result has 0 rows
- more than 50% of the rows were deleted

### 5. Trustworthy reports
The report numbers (rows, missing values, duplicates, attempts) are computed by code and never by the LLM. The LLM only writes the explanation, and it is told to describe only what the code really does.

### 6. Safe-by-copy execution
The generated function runs on `df.copy()`, so the original upload is never modified, and a crash becomes feedback instead of stopping the app.

## Tech stack

- **LangGraph**: stateful graph with conditional edges and cycles
- **Gemini 2.5 Flash** (`langchain-google-genai`): code writing, review and report
- **Pydantic**: structured LLM output
- **pandas / numpy**: profiling and cleaning
- **Streamlit**: web UI
## Setup

**1. Clone the repo**
```bash
git clone https://github.com/<your-username>/<your-repo-name>.git
cd <your-repo-name>
```

**2. Create a virtual environment and install dependencies**
```bash
python -m venv venv
venv\Scripts\activate        # Windows
pip install langgraph langchain-google-genai pandas numpy streamlit python-dotenv pydantic
```

**3. Add your API key.** Create a `.env` file in the project folder:
```text
GEMINI_API_KEY=your_key_here
```
Get a free key from Google AI Studio.

**4. Run the app**
```bash
streamlit run app.py
```
## Usage

1. Run `streamlit run app.py`.
2. Upload a messy CSV (for example, a Kaggle dataset tagged "data cleaning").
3. Check the original data preview.
4. Click **Clean my Data** and watch the agent work step by step.
5. Read the report, check the cleaned data, review the code the agent wrote.
6. Click **Download cleaned CSV**.
## Project structure

```text
├── app.py          # the agent (LangGraph) and the Streamlit UI
├── graph.png       # workflow diagram
├── .env            # API key (not committed)
├── .gitignore
└── README.md
```
## Known limitations

- The LLM reviewer sees a **profile** of the data (counts and 5 sample values per column), not every row, so rare problems can be missed.
- The explanation of fixes in the report is written by the LLM from the code and the profiles, so it can occasionally be imprecise. The numbers are always exact.
- Each attempt uses extra LLM calls, which can hit free-tier rate limits on large retry runs.

## ⚠️ Safety note

The agent runs LLM-written code with Python's `exec()`. This is **not a real sandbox**. Run it only on your own machine with your own data, and never with untrusted users or files. A production version should run the generated code in an isolated environment such as a Docker container or a restricted service.

## Future improvements

- Run generated code in a Docker sandbox
- Compute per-column change facts with code and pass them to the report
- Add a human-in-the-loop approval step before the cleaned file is finalized
- Support Excel and JSON inputs
- Evaluate on several Kaggle datasets and track success rate and average attempts

## Author

**Atharva Pandey**: B.Tech Computer Science student building toward an AI/ML engineering career.
