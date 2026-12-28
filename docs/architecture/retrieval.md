# Evidence retrieval

Open a library document with edit access. Import a text-based PDF (up to 5 MiB and 40 pages), UTF-8 .txt or .md, or paste up to
12,000 characters. Indexing publishes the whole revision in one transaction.
PDF.js extracts text in the browser and adds page markers. Review reading order before indexing. Files with textless pages are rejected. The database stores the edited text in overlapping passages, without the original file.
Return to the library to ask a question across visible documents. Expand a
citation to read the exact excerpt. Each revision remains readable under
current document permissions until the document becomes inaccessible.

All routes below require a bearer token under /api/v1/workspaces/{wid}.

- PUT /documents/{did}/content accepts {"content":"..."} and returns revision and passage count.
- POST /ask accepts {"question":"..."} and returns answer and citations.
- GET /documents/{did}/sources/{revision}/{position} resolves an immutable passage.
  Positions are zero based. Titles reflect the current document.

The backend splits text into at most 1,000 characters with 120 characters of
overlap and prefers spaces. RLS filters passages by current workspace and
document access before exact cosine and English full-text ranking. Reciprocal
rank fusion selects 12 candidates. Term coverage reranks to three. Local mode
uses hashed word features, so synonyms can be missed. The answer quotes a
sentence from the first result. Check the full passage before relying on it.

By default document text stays in the application database. Setting RR_OPENAI_KEY
on the backend enables paid external processing for all workspaces. Enable only
with authorization to send document text, questions and retrieved passages to
OpenAI. text-embedding-3-small returns 384 dimensions. gpt-4o-mini may select a
passage or abstain. It cannot write the quote. Reindex after switching models.
Older vectors are excluded from cosine ranking across model boundaries.

This path targets small libraries. No OCR, durable file store or worker is
configured. Indexing and questions use the existing workspace write lock, so
slow providers can delay edits. Revisions consume storage even after soft
deletion. Plan retention and asynchronous processing before larger deployments.
Run make test-db for real pgvector, citation history and isolation tests.
