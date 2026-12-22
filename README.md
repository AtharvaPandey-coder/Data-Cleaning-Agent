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

