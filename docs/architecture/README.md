# Architecture — ShopBD AI Support

Diagram source: [`architecture.mmd`](architecture.mmd) (Mermaid — GitHub renders it
in Markdown when embedded, and it can be pasted into any Mermaid viewer).

## How it actually works

**Frontend** (`frontend/`) — React 19 + Vite + Tailwind CSS 4 single-page app.
Customer pages (chat, login, register, account) and admin pages (dashboard,
support inbox, orders, customers, admins, audit logs) talk to the backend over
REST; the API base URL comes from `VITE_API_BASE_URL` at build time.

**Backend** (`main.py`, `app/`) — FastAPI with one router per concern in
`app/api/` (chat, auth, orders, admin auth/management, dashboard, customer and
order management, support). Cross-cutting logic lives in `app/core/`: settings,
prompt building, the knowledge loader, the Gemini model router, security
(JWT HS256, Argon2 password hashing), slowapi rate limiting, and the initial
super-admin bootstrap. `app/db/` is the SQLite data layer; `app/schemas/` holds
the Pydantic request/response models.

**Knowledge grounding — honest description.** This is **not vector RAG**. The
whole of `knowledge/business.md` is loaded (cached) and injected into every chat
prompt (full-document prompt grounding). That is simple and transparent for a
small, stable policy document, and the prompt instructs the assistant to label
demo values as demo and never invent prices, stock, or order status. It does
not scale to large document collections — chunking + embeddings + retrieval
would be the next step (see README roadmap).

**Gemini model router** (`app/core/model_router.py`) — tries
`GEMINI_PRIMARY_MODEL` first, then each model in `GEMINI_FALLBACK_MODELS`
(comma-separated) when the error looks retryable (404/408/409/429/5xx,
timeouts). Non-retryable errors stop immediately.

**Data** — SQLite, initialised on startup. Fine for demo/small scale; a single
uvicorn worker and in-memory rate limiter mean it does not scale horizontally.
PostgreSQL is the documented next step.

**Trust boundaries**
- Guests chat with a hashed session token.
- Registered customers use JWT; sensitive order details additionally require an
  ownership check (phone last-4) that mints a short-lived, order-scoped JWT.
- Admins use JWT + role-based access (super admin / admin / support), with
  audit logs. The first super admin is created from `INITIAL_ADMIN_*`
  environment variables on startup (for hosts without shell/persistent disk).
- CORS is an allow-list (`CORS_ORIGINS`); chat is rate-limited.

**Demo data.** ShopBD is a demonstration business. Policies, prices and charges
in `knowledge/business.md` are sample/demo data and need a real business
owner's approval before any production use.
