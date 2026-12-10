# ClaimClear

No-surprises motor insurance claims: **rules decide, AI explains, humans stay in the loop.**

## Quick start

Needs Python 3.12+, Node 22+ and GNU make (on Windows, `mingw32-make`).

```sh
make install   # virtualenv, dependencies, .env
make seed      # demo data
make dev       # API on :8000 (docs at /docs), web on :5173
```

## Checks

```sh
make lint
make test
```

## Demo accounts

| Role | Email | Password |
|---|---|---|
| Customer | `priya@demo.in` | `Demo@1234` |
| Adjuster | `arjun@demo.in` | `Demo@1234` |

See [DECISIONS.md](DECISIONS.md) for the design choices.
