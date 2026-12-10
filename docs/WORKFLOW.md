# Workflow notes

State (`HelpdeskState` in `solution.py`): `ticket`, `category`, `priority`, `assigned_team`, `reply`, `validation_status` (`accepted` or `needs_improvement`), `review_notes`, `revision_count`.

Routing after `validate_reply` (`route_after_validation`): go to `improve_reply` while the status is `needs_improvement` and `revision_count < MAX_REVISIONS` (2). Otherwise end.

Do not paste passwords, tokens or private logs into a ticket: the text is sent to an external model.
