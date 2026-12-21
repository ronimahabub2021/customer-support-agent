# Demo Video Script — ShopBD AI Support

**Status: PENDING — video not yet recorded.** This file is the script and
storyboard only; do not claim a demo video exists until it is recorded and the
link is added here.

- Target length: 2–3 minutes, 16:9, screen recording + voiceover (Bangla or English)
- Suggested title: "ShopBD AI Support — AI Customer Support Agent with Human Handoff (FastAPI + React + Gemini)"
- Thumbnail text: "AI Support Agent · Human Handoff · Admin Dashboard"
- Recording setup: backend + frontend running locally (or the deployed demo if
  live), seeded demo data only, no real customer data, no secrets on screen

## Storyboard

| Time | Screen | Voiceover (key points) |
|---|---|---|
| 0:00–0:20 | Title card / repo README | Problem: small e-commerce shops answer the same delivery/return questions all day, in Bangla, Banglish and English. |
| 0:20–0:50 | Customer chat UI | Ask in Bangla: delivery charge + return policy. Show the answer coming from the business knowledge base; point out demo-data labelling. |
| 0:50–1:15 | Chat continues | Ask something outside the knowledge base / ask for a human. Click handoff — conversation goes to the support inbox. |
| 1:15–1:45 | Admin dashboard | Log in as admin, open support inbox, reply to the handed-off conversation, set status/priority. Show orders + customers pages briefly. |
| 1:45–2:05 | Customer account | Order list, ownership verification (phone last-4) before order details are shown. |
| 2:05–2:30 | Architecture diagram (`docs/architecture/`) | React → FastAPI → SQLite + Gemini model router with fallbacks; full-document knowledge grounding (honest: not vector RAG); JWT/RBAC; rate limiting. |
| 2:30–2:50 | Terminal / GitHub | `pytest` green, CI badge, README. Result: one person can run support with AI first response + human escalation. Link in description. |

## Recording checklist

- [ ] Fresh demo database with sample orders/customers (labelled demo)
- [ ] Browser zoom ~110%, notifications off, `.env` never opened on screen
- [ ] Captions/subtitles added (Bangla + English if possible)
- [ ] Description includes repo link, tech stack, demo-data disclaimer
- [ ] After upload: add video URL here and to README
