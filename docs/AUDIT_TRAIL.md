# Audit trail – production notes

## Is it production-ready?

**Yes, with caveats.** The current implementation is suitable for production at low–medium traffic and standard compliance needs. For high scale or strict retention rules, apply the improvements below.

### What’s in good shape

- **Indexes**: `created_at`, `resource`, `user_id` support admin filters and “recent activity” queries.
- **Small rows**: Fixed-size columns + optional `details` (text); one insert per mutation is cheap.
- **FK**: `user_id` with `ON DELETE SET NULL` so deleting a user doesn’t delete or break history.
- **Correlation**: `request_id` ties log lines to API requests.

### Gaps and tradeoffs

| Concern | Current behavior | Impact |
|--------|------------------|--------|
| **DB growth** | No retention; table grows forever. | Long-term: more storage, slower admin queries and backups. |
| **Performance** | One extra `INSERT` + `COMMIT` per mutation, in the request path. | Usually &lt;5 ms; can matter at very high write throughput. |
| **Atomicity** | Audit is committed after the business commit (two commits). | If audit write fails, the change is already committed; you lose that audit row, not the change. |

---

## DB “pollution” and retention

Without retention, `audit_log` grows without bound. That “pollutes” the DB in the sense of:

- More disk and backup size.
- Slower full-table scans if someone queries without filters.
- Indexes and vacuum cost over time.

**Recommendation:** Add a retention policy. Retention is configured in `.env` as `AUDIT_RETENTION_DAYS=30` (default 30 days). Options:

1. **Scheduled job** (recommended): Run the retention script from cron. It uses `AUDIT_RETENTION_DAYS` from `.env` by default, e.g. `python -m scripts.audit_retention`. Override with `--days N` if needed. See `scripts/audit_retention.py`.
2. **Partitioning** (for very large volumes): Partition `audit_log` by month and drop or archive old partitions.
3. **External log store**: Write audit events to a log/event system (e.g. S3, BigQuery) and keep only a short window in the DB.

---

## Performance

- **Cost per mutation**: One extra insert and commit per audited action. For typical row size this is on the order of 1–5 ms per request.
- **When it matters**: At hundreds of writes per second, this can add up. Mitigations:
  - **Same-transaction audit**: Put the audit row in the same transaction as the business change (single commit). Requires refactoring so the route (or a service layer) commits once after both business + audit.
  - **Async write**: Push audit to a queue and have a worker write to the DB. Lowers latency but adds complexity and a small risk of losing audit on crash before flush.
- **Read path**: Admin list uses `ORDER BY created_at DESC` with `LIMIT` and optional filters; indexes are adequate for normal admin usage.

---

## Summary

- **Production-ready**: Yes for typical apps; add retention and monitor table size.
- **DB pollution**: Add a retention policy (e.g. 90 days) to avoid unbounded growth.
- **Performance**: Impact is small for most workloads; optimize (single transaction or async) only if you see write latency or DB load from audit.
