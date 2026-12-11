---
title: One policy that keeps tenants apart: Postgres row-level security
theme: arch
section: saas
type: problem
date: 2023-11-08
summary: In a multi-tenant SaaS, one forgotten WHERE clause can show one customer another customer's data. Row-level security moves that check into the database, where nobody can forget it.
tags: PostgreSQL, row-level security, multi-tenant, SaaS, security
---
In a multi-tenant SaaS, every query needs the same filter: `WHERE tenant_id = ...`. Hundreds of queries get it right. The one that does not shows a customer someone else's data.

Postgres can do that check itself. With **row-level security (RLS)**, the database adds the tenant filter to every query on a table, whether the developer remembered or not.

## The setup

```sql
ALTER TABLE readings ENABLE ROW LEVEL SECURITY;
ALTER TABLE readings FORCE ROW LEVEL SECURITY;   -- applies to the table owner too

CREATE POLICY tenant_isolation ON readings
  USING      (tenant_id = current_setting('app.tenant_id', true)::uuid)
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true)::uuid);
```

`USING` filters what a query can see. `WITH CHECK` stops a write from landing in another tenant's rows.

The application sets the tenant at the start of each transaction:

```sql
BEGIN;
SELECT set_config('app.tenant_id', '6f1c...', true);  -- true: only for this transaction
SELECT * FROM readings WHERE ts > now() - interval '1 hour';
COMMIT;
```

## The traps

- **Superusers and roles with BYPASSRLS skip every policy.** The application must connect as an ordinary role. Test with that role, not your admin login.
- **Set the tenant per transaction.** With a connection pool, a setting made for the whole session can carry over to the next request on that connection. The `true` in `set_config` keeps it inside the transaction.
- **Fail closed.** The `true` in `current_setting` returns nothing instead of an error when no tenant is set, so a query without a tenant sees no rows instead of all of them.
- **Views run as their owner.** A view can quietly skip RLS. From Postgres 15, create views with `security_invoker = true`.
- **Index for the policy.** Put `tenant_id` first in the indexes the common queries use, so the extra filter costs almost nothing.

## Prove it

Write one test that connects as the application role, sets tenant A, and counts tenant B's rows. The answer must be zero. Then run a query with no tenant set. That must be zero too. Run both on every release.
