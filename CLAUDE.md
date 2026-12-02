# Notes for Claude

This is Haidar Saleh's DSC 620 (Data Engineering) course project, working alone, due
**8 December 2026, 9:00 AM**.

- **Read `docs/PLAN.md` first.** It is the settled plan: question, sources, profiling results,
  every design decision, the exact tests, the schedule and the current status (section 0).
- **Decisions in the plan are settled with the student.** Do not change one (sources, chained
  index, 5 data tests, 4 unit tests, DuckDB, CI, the two dashboard tabs) without asking first.
- **The student must explain every line of code in the oral questions.** Write plain, readable,
  well-commented code, and explain what you wrote in plain words after each step.
- Follow the course methods named in the plan (Weeks 1 to 7, Labs 1 to 3).
- Never edit files under `data/raw/`. Never commit `.env`, `data/` or `logs/`.
- After finishing a step, update the "Status" section of `docs/PLAN.md`.

Run the extraction: `python -m src.extract.run --run-date YYYY-MM-DD`
