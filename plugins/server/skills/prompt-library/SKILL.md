---
name: prompt-library
description: Browse copy-ready Naya prompts, learn what each Report & Dashboard Studio skill does, and pick a workflow for Excel dashboards, HTML templates, extracts, delivery or refresh. This help skill does not run the examples.
argument-hint: "[optional topic, e.g. Excel or OneDrive]"
---

# Find a Naya prompt

Read `${CLAUDE_SKILL_DIR}/examples.md`. When no topic is supplied, show the full catalog as a short table with the command, what it does, and a copy-ready prompt. If the user asks about a topic, show the related workflows with their exact commands and full example prompts. Give a brief note on what to replace in the example, including the data connection, period and destination when relevant.

Topic: $ARGUMENTS

Stay in help mode. Do not run a query, create files, publish, or schedule a job just because it appears in an example. If asked how to start, show `/dashboard-builder:naya` for the skill menu and `/dashboard-builder:prompt-library` for the examples.
