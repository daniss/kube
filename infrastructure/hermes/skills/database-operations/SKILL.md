---
name: personal-cluster-database-operations
description: Discover, inspect, query and administer databases used by applications in the personal K3s cluster.
---
# Database operations

Read `/opt/data/workspace/AGENTS.md` and inspect the relevant namespace, Services, workloads, storage and application configuration. PostgreSQL, MySQL/MariaDB, Redis and SQLite clients are available. Discover the correct engine, endpoint and credential reference from the workload. Do not display or commit credential values.

Use in-cluster DNS or `kubectl port-forward` as appropriate. Run queries and migrations relevant to the requested task, then verify the result through the database and application. Kubernetes Secrets can contain credentials, but values should remain in process memory or protected files rather than command histories and logs. Report important data and operational consequences accurately. No off-node backup destination is currently configured.
