# IT helpdesk ticket workflow (LangGraph)

A small LangGraph workflow that turns an employee's IT problem into a checked reply. It looks like an exercise built around a given specification (five categories, a 90-word limit, a revise loop); the repository does not say where the specification comes from.

```text
START -> classify_ticket -> create_reply -> validate_reply --(accepted, or 2 revisions used)--> END
                                                  ^   |
                                                  |   +--(needs improvement)--> improve_reply
                                                  +-------------------------------------+
```

| Node | What it does |
|---|---|
| `classify_ticket` | Finds a keyword from `HELP_DESK_DATA` in the ticket text and sets the category (network, software, hardware, security or general), the priority and the team. No keyword means general / low. This is plain keyword matching, not a model. |
| `create_reply` | Asks Gemini for a polite reply under 90 words that gives a next step. |
| `validate_reply` | Plain Python checks: at most 90 words, the words "security team" for a critical ticket, and some next-step word such as "will" or "please". It lists all problems in `review_notes`. |
| `improve_reply` | Asks Gemini to rewrite the reply using the review notes, then goes back to `validate_reply`. At most 2 revisions, after which the last reply is returned with `validation_status` set to `needs_improvement`. |

## Run it

```bash
python -m pip install -r requirements.txt
echo "GEMINI_API_KEY=your-key" > .env
python solution.py
```

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

The tests replace Gemini with a fake model, so they need no key. They cover classification, each validation rule, the revise loop and its limit, and reading Gemini's content blocks. They do not measure reply quality.

## Limits

- Classification is substring matching on a few phrases. "my wifi is down" is not caught (the keyword is "wifi not working"), so it becomes general.
- The word-based next-step check is crude: any reply containing "team" passes.
- The validation rules are the only judge of quality; no evaluation of real replies has been done.
