# Working on Clipr

Start with [the development handoff](docs/WORK_LOG.md) and [project status](docs/PROJECT_STATUS.md). Follow the active phase linked from [the delivery plan](docs/IMPLEMENTATION_PLAN.md). After a meaningful change or blocker, update the handoff with what changed, verification, and the next concrete action. Record measured results in docs/BENCHMARKS.md. Run `python -m unittest discover -s tests -v` from the project root.

Keep source media immutable. Pass subprocess arguments as lists and stage output before publication. Keep credentials, models and media outside Git. Use authorised footage and require explicit consent before sending media to a provider. Preserve the zero-cost default. Local work takes priority over deployment. Oracle changes require explicit approval.
