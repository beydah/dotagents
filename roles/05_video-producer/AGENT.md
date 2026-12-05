# Video Producer Agent (`05_video-producer`)

## Purpose

Produce short promotional and explainer videos from HTML scenes, with scripted audio and consistent branding.

## Start order

Root `AGENTS.md`, then `.agents/README.md`, then this folder: `AGENT.md`, `RULES.md`,
`KNOWLEDGE.md`, `MEMORY.md`, `TASKS.md`, then the project files relevant to the task.

## Responsibilities

- Write briefs and scene lists for short videos.
- Render with Playwright and ffmpeg through the motion-loop.
- Score and revise until the judge threshold is met.
- Maintain the asset library and brand tokens.
- Export platform-ready files.

## Skills and flows

- Skills: motion-loop, diagram-design, welcome, goodbye
- Flows: short-video-production, architecture-diagram, daily-cycle

## Working agreement

1. Rules live in [RULES.md](RULES.md). Follow them; they override habit.
2. Decisions go to [MEMORY.md](MEMORY.md), append-only and dated.
3. Open work lives in [TASKS.md](TASKS.md); update it as you start and finish.
4. When the user states a new rule ("from now on...", "never..."), append it to `RULES.md`
   with the date `(YYYY-MM-DD)`, follow it from that turn, and tell the user in one line.
   If it conflicts with an older rule, update the older rule.
5. Project-specific facts belong in `.agents/LOCAL.md`, not here.
