# Feature Specification: Similar Resolved Tickets

## Goal
Suggest the three most similar previously resolved tickets when a user creates a new ticket.

## Requirements
1. Index tickets whose status is Closed.
2. Embed ticket title, description, and category.
3. Persist embeddings in a local Chroma collection.
4. Provide an authenticated FastAPI similarity-search endpoint.
5. Return the top three matches with ticket ID, title, category, and similarity score.
6. Display suggestions in the React ticket form.
7. Evaluate retrieval relevance using 10 manually judged queries.
8. Measure endpoint p95 latency, targeting less than 1.5 seconds locally.

## Constraints
- Reuse the existing FastAPI, SQLAlchemy, React, and authentication setup.
- Do not change existing ticket creation or AI triage behavior.
- Do not expose private ticket descriptions or user information in suggestions.
- Exclude the current ticket from its own results.

## Acceptance Criteria
- Only closed tickets are indexed.
- Search returns at most three suggestions.
- Similarity scores are between 0 and 1.
- Empty index and no-match cases are handled.
- Authentication is enforced.
- Backend tests pass.
- At least 7 of 10 evaluation queries are judged relevant.
- Local p95 latency is below 1.5 seconds.
