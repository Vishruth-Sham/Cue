# Core Layer

Product orchestration belongs here.

Examples:

- session start flow
- feedback flow
- source ingestion coordination
- DJ queue selection

Core code can call services and DAL, but should not know FastAPI details.
