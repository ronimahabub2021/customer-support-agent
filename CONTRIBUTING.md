# Contributing

Thanks for your interest in ShopBD AI Support.

## Local setup

Backend:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in your own Gemini key etc.
uvicorn main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm install
# set VITE_API_BASE_URL=http://localhost:8000 in frontend/.env
npm run dev
```

## Before opening a pull request

- Backend tests pass: `python -m pytest tests/ -q`
- Frontend builds and tests pass: `cd frontend && npm run build && npx vitest run`
- New behaviour has tests; bug fixes include a regression test
- No secrets, real customer data, or `.env` files in the diff
- Demo/sample data stays clearly labelled as demo

## Guidelines

- Keep changes focused; match the existing code style
- Document new environment variables in `.env.example` and
  `docs/deployment.md`
- Security issues: see `SECURITY.md` (report privately, not in public issues)
