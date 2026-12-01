# Incidents (fabricated example)

An incident is a time a service did not do its job, written down with the cause and the change made.

## 2026-01-12: backup job skipped for three nights
Cause: the second disk was not mounted after a restart, and the job exited without an error.
Change made: the backup job now fails loudly when the second disk is missing.
