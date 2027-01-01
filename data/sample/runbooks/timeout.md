# Runbook: worker timeout

## Symptoms
- Repeated `TimeoutError` entries from the worker pool
- Queue depth rising while the API health check stays green

## First checks
1. Confirm database connection pool size and active connections.
2. Check for a recent deploy or configuration change to pool limits.
3. Look for long-running queries holding connections.

## Mitigation
- Raise the pool limit temporarily if the database has headroom.
- Restart one worker at a time; never restart the whole pool at once.
- Record the change, the error rate before/after, and the follow-up ticket.
