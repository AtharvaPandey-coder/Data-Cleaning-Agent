# 🩹 Self-Healing Data Cleaning Agent

An agentic AI system built with **LangGraph** that cleans messy CSV files by **writing its own Python cleaning code, running it, checking the result, and fixing its own mistakes** in a retry loop until the data passes review.

Upload a messy CSV, and the agent returns a cleaned file, the code it wrote, and a plain-English report of what was fixed.

![Agent workflow](graph.png)

---

