# Runtime maintenance

The deployment does not bundle a LangGraph graph UI. Its empty static root at
`/app/.langgraph_api/ui/public` allows unused `/ui/...` paths to return 404;
it does not enable public registration. Compose mounts the versioned empty
directory, and the entrypoint creates it for an image-only deployment.

Before ingestion recreates the agent, `archive_runtime_logs.py` preserves the
available previous 24 hours as timestamped log metadata outside the container.
It records line hashes, severity, exception classes and source locations, never
message bodies, chat text, request data or credentials. Retention is at most
eight generated gzip snapshots and 20 MiB in `/var/lib/aiagent-log-evidence`.
Unrelated incident evidence is not eligible for cleanup. A failed capture stops
the recreation step. This cannot recover already lost native logs, and metadata
is not a replacement for complete raw forensic logs.

## Existing ClickHouse database

`docker-compose.least-privilege.yml` adds the reviewed analytics grants without
changing credentials. Enable it only after the schema has been initialized or
restored by a trusted administrator. Keep the deployment's existing Compose
files and exact image overrides. The runtime account reads the application
tables/views and limited driver metadata, and inserts into the four event
tables. It cannot manage users, grant privileges, change/drop schema, execute
SYSTEM operations or use external data sources.
Existing security inspection retains SELECT only for the required query-log
columns and user name/storage/authentication type/network metadata. Authentication
parameters and other user-secret columns are excluded. This is read-only audit
visibility, without access-management privileges.

For a fresh installation, initialize the schema using the normal bootstrap
configuration first; then add this override before allowing application access.
The restricted runtime account deliberately cannot perform schema migrations.
An OS administrator can repair the XML configuration locally; do not restore
administrative database grants to the network-facing application account.

The XML is watched by ClickHouse. A reviewed runtime copy can activate without
restarting the server; the Compose mount preserves it on later recreation.
Test on a disposable container using the identical image and initialized schema:
`python backend/scripts/test_analytics_permissions.py codex-clickhouse-minpriv-...`.
These tests attempt only harmless fixture operations, never production queries.
