# Working on Clipr

[The roadmap](docs/ROADMAP.md) is the single list of tasks, priorities, dependencies and acceptance criteria. [Project status](docs/PROJECT_STATUS.md) gives the current state in brief and [the work log](docs/WORK_LOG.md) holds the dated history. Architecture strategy is in [the delivery plan](docs/IMPLEMENTATION_PLAN.md). Measured results go in docs/BENCHMARKS.md. Everything needed to resume is in the repository. Do not rely on an earlier conversation.

## Before starting any task

1. Read docs/ROADMAP.md.
2. Read the current checkpoint in docs/PROJECT_STATUS.md.
3. Read the latest relevant entries in docs/WORK_LOG.md.
4. Inspect the code and the repository state: `git status`, `git log` and the files the task touches. Another session may have uncommitted work in the tree. Leave it alone and do not commit it.
5. Name the roadmap task IDs the work belongs to. If none fits, add one before starting and give it an MVP milestone.
6. Check the task's milestone in the roadmap's MVP classification. The first release targets podcasts, then lifestyle vlogs: take M0 work before M1, and leave M2 and M3 until the MVP ships unless the owner asks. [Release plan](docs/MVP_RELEASE_PLAN.md)
7. Check each task's dependencies, blockers and acceptance criteria.
8. Check which approvals the task needs (see Standing rules) and get them first.

## During development

- Stay inside the approved task. Do not widen the sprint without saying so.
- Record every new defect, limitation and piece of technical debt in the roadmap with a new ID.
- Do not mark anything complete that has not been verified. Implemented, offline verified, live verified, independently evaluated and production ready are different states. Use the one the evidence supports.
- Record blockers and limits as they are. Never invent a test result, a usage figure or a human rating.
- Keep existing behaviour and regression coverage working.

## After completing any task

1. Run the verification that fits the change: `python -m unittest discover -s tests -v` from the project root, `npx tsc --noEmit` in apps/web for frontend changes, and `python tests/run_browser_regression.py` for editor changes.
2. Update the status of every roadmap task the work affected.
3. Record which acceptance criteria were met and the commit, test or document that shows it.
4. Add newly found pending work to the roadmap.
5. Update docs/PROJECT_STATUS.md and add a dated entry to docs/WORK_LOG.md.
6. Record test results, and provider usage before and after where a provider could have been called.
7. Commit and push to `origin/main`. Keep unrelated changes in separate commits.
8. Name the next highest-priority unblocked task in the roadmap's Active sprint section.

The roadmap must be current at the end of every sprint.

## Standing rules

Keep source media immutable. Pass subprocess arguments as lists and stage output before publication. Keep credentials, models and media outside Git. Use authorised footage and require explicit consent before sending media to a provider. Preserve the zero-cost default: no paid service and no new AI model without a recorded decision. Local work takes priority over deployment.

These need explicit approval each time: any live Gemini experiment beyond normal Studio use, with its estimated tokens and YouTube seconds stated first; any Oracle change; restarting or interrupting the running Studio or its worker. The full planning schema stays the default and temporal evidence stays opt-in. Keep AI scores apart from human ratings, and autonomous results apart from human-assisted ones. The held-out Malayalam source named in the roadmap (EVL-006) must not be analysed, downloaded or used for prompt tuning.
