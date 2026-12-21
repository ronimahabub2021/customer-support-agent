# Security Policy

## Reporting a vulnerability

Please report security issues privately by email to ronimahabub2021@gmail.com
instead of opening a public issue. Include steps to reproduce and the affected
endpoint/page. You should receive a response within a few days.

## Scope and expectations

ShopBD AI Support is a **demo project** with sample business data. It is not
hardened for production use with real customer data as-is. Known demo-grade
choices are documented in the README (SQLite with no persistent disk on the
free tier, single worker, in-memory rate limiting).

## Built-in protections

- JWT authentication (HS256) with Argon2 password hashing
- Role-based admin access (super admin / admin / support) with audit logs
- Order ownership verification before sensitive order details are shown
- Hashed guest session tokens
- CORS allow-list and chat rate limiting
- Secrets only via environment variables; `.env` is gitignored

## Please never

- Commit real API keys, passwords, or `.env` files
- Use real customer data in issues, screenshots, or demo recordings
