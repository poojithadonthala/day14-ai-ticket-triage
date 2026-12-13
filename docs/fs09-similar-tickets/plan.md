# Implementation Plan: Similar Resolved Tickets

1. Add Chroma and the selected embedding provider.
2. Create a persistent vector collection.
3. Implement indexing for closed tickets.
4. Implement an authenticated top-three similarity endpoint.
5. Add backend tests for indexing, relevance ordering, empty results, and authentication.
6. Add a similar-ticket panel to the React ticket form.
7. Prepare 10 evaluation queries and manually label relevance.
8. Run a latency benchmark and record p95.
9. Run backend tests and frontend typecheck/build.
10. Document evidence and create a focused Git commit and PR.

## Out of Scope
- Replacing the existing ticket database.
- Reworking AI triage.
- Introducing PostgreSQL or pgvector.
- Building a separate application.
