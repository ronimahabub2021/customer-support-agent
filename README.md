# ShopBD AI Support — AI Customer Support Agent
[![CI](https://github.com/ronimahabub2021/customer-support-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/ronimahabub2021/customer-support-agent/actions/workflows/ci.yml)


A full-stack AI customer support system for a demo e-commerce store ("ShopBD", Bangladesh): customers chat with a Gemini-powered assistant grounded in a written business knowledge base, and can hand off to a human support inbox that admins manage from a dashboard.

> **Demo project.** ShopBD is a demonstration business. All policies, prices and charges in `knowledge/business.md` are sample/demo data and must be approved by a real business owner before any production use. The assistant is prompted to label demo values as demo and never invent prices, stock, or order status.

**Live Demo:** https://shopbd-frontend.onrender.com (API https://shopbd-api-rg4c.onrender.com) (Render free tier — first load may take ~50s to wake)
 
## Features

**Customer side**
- AI chat (`POST /chat`) in English, Bengali and Banglish; replies in the customer's language
- Answers grounded in `knowledge/business.md` (delivery, returns, refunds, cancellation, FAQ) injected into the prompt — full-document grounding, no vector database
- Guest sessions (hashed session token) and registered-customer sessions (JWT); last 10 messages used as conversation context
- Human handoff (`POST /chat/handoff`) creates a support conversation for admins
- Order list + ownership verification (phone last-4 → short-lived, order-scoped JWT) before sensitive order details are shown
- Chat history retrieval with the same ownership checks

**Admin side**
- Admin auth with role-based access (super admin / admin / support), audit logs
- Support inbox: list, read, reply, assign, set status and priority (`/admin/support/...`)
- Customer management, order management, dashboard API
- Initial super admin auto-created from environment variables on startup (for hosts without shell/persistent disk)

**Engineering**
- Gemini model router: primary model with ordered fallbacks on retryable errors (404/408/409/429/5xx, timeouts)
- Rate limiting (slowapi), CORS allow-list, Argon2 password hashing, JWT (HS256)
- SQLite database, initialised on startup; Docker image (Python 3.12, single uvicorn worker)
- 26 pytest modules covering chat, handoff, auth, RBAC, orders, support, dashboard, security, model router and knowledge loading

## Architecture

Mermaid diagram and architecture notes: [docs/architecture/](docs/architecture/README.md) · Deployment: [docs/deployment.md](docs/deployment.md) · Demo script: [docs/demo-script.md](docs/demo-script.md)

```
React + Vite + Tailwind frontend (frontend/)
  Customer pages: chat, login, register, account
  Admin pages: dashboard, support inbox, orders, customers, admins, audit logs
        │  REST (VITE_API_BASE_URL)
FastAPI backend (main.py, app/)
  app/api/    chat, auth, orders, admin_auth, admin_management,
              dashboard, customer_management, order_management, support
  app/core/   config, prompts, knowledge loader, Gemini model router,
              security, rate limiting, admin bootstrap
  app/db/     SQLite data layer        app/schemas/  Pydantic schemas
        │
  knowledge/business.md  → loaded (cached) and injected into every chat prompt
  Google Gemini (google-genai SDK) via primary/fallback model chain
```

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11+ (Docker: 3.12), FastAPI, uvicorn |
| AI | Google Gemini via `google-genai`, primary + fallback model routing |
| Database | SQLite |
| Auth | JWT (PyJWT), Argon2 (`pwdlib`), RBAC, hashed guest session tokens |
| Frontend | React 19, Vite, Tailwind CSS 4, React Router, axios, lucide-react |
| Tests | pytest + httpx (backend), Vitest + Testing Library (frontend) |
| Deployment | Docker; Render blueprint (`render.yaml`): Docker web service + static frontend |

## Quick start (local)

Backend:
```bash
git clone https://github.com/ronimahabub2021/customer-support-agent.git
cd customer-support-agent
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
# create .env (see below), then:
uvicorn main:app --reload --port 8000
```
API docs at http://localhost:8000/docs · health check at http://localhost:8000/health

Frontend (separate terminal):
```bash
cd frontend
npm install
# set VITE_API_BASE_URL=http://localhost:8000 in frontend/.env
npm run dev
```
Opens on http://localhost:5173 (the default CORS allow-list).

### Environment variables (`.env`, names only — never commit real values)

```env
GEMINI_API_KEY=            # required
GEMINI_PRIMARY_MODEL=      # required by the model router, e.g. a current Gemini Flash model
GEMINI_FALLBACK_MODELS=    # optional, comma-separated fallback model names
JWT_SECRET_KEY=            # required for auth; use a long random value
INITIAL_ADMIN_EMAIL=       # optional: creates first super admin on startup
INITIAL_ADMIN_PASSWORD=    # optional: minimum 12 characters
INITIAL_ADMIN_NAME=Super Admin
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
APP_ENV=development
DEBUG=true
# optional with defaults: DB_PATH=chatbot.db, RATE_LIMIT_CHAT=60/minute
```

## API overview

| Endpoint | Purpose |
|---|---|
| `GET /`, `GET /health` | status / health check |
| `POST /chat` | AI chat (guest token or customer JWT), rate-limited |
| `POST /chat/handoff` | escalate chat to human support inbox |
| `GET /chat/history?session_id=...` | recent messages (ownership-checked) |
| `GET /orders` | authenticated customer's order summaries |
| `POST /orders/{order_id}/verify` | verify ownership → 5-minute order token |
| `GET /orders/{order_id}` | order details (JWT + order token required) |
| `/admin/support/conversations...` | admin inbox: list/read/reply/assign/status/priority |
| auth, admin, dashboard, customer & order management routers | see `/docs` |

## Tests

```bash
pytest            # backend suite (26 test modules in tests/)
cd frontend && npm test   # Vitest frontend tests
```

## Deployment

`render.yaml` is a Render blueprint (free plan): backend as a Docker web service with `/health` check, frontend as a static site (`npm ci && npm run build`, SPA rewrite). Secrets (`GEMINI_API_KEY`, model names, `CORS_ORIGINS`, initial admin, `VITE_API_BASE_URL`) are entered in the Render dashboard; `JWT_SECRET_KEY` is generated by Render.
Known free-plan limits, stated in the blueprint itself: no persistent disk (SQLite is wiped on restart/redeploy/wake), service sleeps after ~15 min idle, super admin is re-created from env vars on each start.
Docker locally: `docker build -t shopbd-api . && docker run -p 8000:8000 --env-file .env shopbd-api`

## Limitations & roadmap

- Knowledge grounding is full-document prompt injection — simple and transparent, but not retrieval/vector RAG; large knowledge bases would need chunking + embeddings.
- The chat prompt states no live price/stock/order lookup is available to the AI itself; dynamic data comes from the authenticated orders API, not from chat.
- SQLite + single worker + in-memory rate limiter: fine for demo/small scale, not horizontal scaling. PostgreSQL would be the next step.
- Demo business data only; policies need owner approval before real use.
- Roadmap: streaming chat responses, vector retrieval over the knowledge base, persistent database, CI workflow.

## Author

Md. Roni Mahabub — AI Engineer | AI Automation Engineer, Bangladesh
GitHub: https://github.com/ronimahabub2021 · LinkedIn: https://www.linkedin.com/in/ronimahabub · Email: ronimahabub2021@gmail.com
