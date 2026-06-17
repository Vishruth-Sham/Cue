# API Layer

FastAPI route modules belong here.

Keep route handlers thin:

- parse request models
- call `backend.core` orchestration functions
- return response dictionaries

The current routes still live in `backend.main` and should be moved here after provider/DAL extraction.
