# AGENTS.md

## Project Goal
Build `flow-lab`, a declarative YAML/JSON dynamic workflow engine compiled onto LangGraph `StateGraph` with Pydantic AI node executors, over 21 daily iterations.

## Daily Iteration Workflow (Mandatory)
1. **Branch per day**: Create `feat/day-XX-<topic>` for each day's work.
2. **Detailed daily doc**: Every day MUST include `docs/days/day-XX.md` documenting:
   - 本日目标与具体实现了什么
   - 新增/修改了哪些文件，以及每个文件的职责和关键代码说明
   - 核心概念与 LangGraph / Pydantic AI 设计解析
   - 单元测试与 `deepseek-v4-flash` 实测结果
3. **Default live-test model**: Use `deepseek-v4-flash` (`https://api.deepseek.com`, `DEEPSEEK_API_KEY`) for live integration tests, plus `TestModel` for offline unit tests.
4. **Quality gate**: `uv run ruff check .` and `uv run pytest -v` must pass with zero warnings/errors.
