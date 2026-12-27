## Development Guidelines

### General Rules

- Default to English for all code artifacts (comments, docstrings, logging, error strings, documentation).
- Keep comments minimal and only when they clarify non-obvious logic.
- Add comments only when they resolve likely ambiguity.

### Simplicity and Dependencies

- **Keep functions simple**: Write the simplest possible functions.
- **Minimize dependencies**: Prefer Django and the standard library. HTTP uses `urllib`. ICS generation does not depend on the `icalendar` package. Connection secrets use `cryptography`. CalDAV XML uses `defusedxml`.
- **Avoid over-engineering**: Don't add abstractions unless they solve a real problem.

### Code Quality

- **Testing**: Use pytest with pytest-django. Tests go in `tests/`. The suite runs with `--nomigrations`.
- **Type hints**: All public functions and methods must have type hints.
- **Docstrings**: Use Google-style docstrings for public APIs.
- **Linting**: Use ruff. Run `ruff check .`

### Commands

```bash
pip install -e ".[dev]"
pytest
ruff check .
python manage.py check
```

### Database and migrations

The library updates models in code. Do not add or run migrations unless the
project owner asks for them. Tests create the schema through pytest-django
`--nomigrations`.

### Security

- OAuth tokens, CalDAV passwords, and ICS URLs are encrypted in `CalendarConnection.credentials`.
- `ENCRYPTION_KEY` must be a Fernet key distinct from Django `SECRET_KEY`.
- `GET /calendar/config/` never returns credentials.
- Connection admin excludes the credentials field and cannot create connections.
- User-supplied ICS and CalDAV URLs are checked against SSRF before fetch.
- Provider HTTP calls are server-side. The browser only talks to same-origin calendar endpoints.
- Private calendar responses send `Cache-Control: private, no-store`.

### Compatibility

Supported versions are recorded in `docs/compatibility.md`. CI runs Python
3.11 and 3.12 with Django 5.2, and Python 3.12 with Django 6.0 and 6.1, on SQLite.
