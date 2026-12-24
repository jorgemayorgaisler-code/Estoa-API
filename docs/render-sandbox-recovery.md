# PostgreSQL recovery rehearsal for the Render sandbox

Source: [ESTOA sandbox database](https://dashboard.render.com/d/dpg-dc7j21m7bikc73ftf160-a). Destination: a fresh disposable local PostgreSQL cluster and an empty database inside it. Use tools matching the source PostgreSQL major version. Use an existing authorized runner in the same Render workspace, region and reachable environment for the export. Keep the external IP allowlist empty. If internal access or an approved encrypted transfer path is unavailable, stop before exporting. [Render private network](https://render.com/docs/private-network).

## Export from the sandbox

1. Match the internal hostname and database name against the sandbox dashboard. Configure libpq service `estoa_sandbox_ro` with that endpoint and a read-only role able to read the database. Supply the password via an authorized secret store or restricted `PGPASSFILE`. Disable shell tracing.
2. In a restricted, encrypted scratch directory, open `psql -X -v ON_ERROR_STOP=1 "service=estoa_sandbox_ro"`. Verify the server version and current database. Open a read-only snapshot and keep the transaction open until the dump completes.

   ```sql
   BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
   SHOW transaction_read_only;
   SELECT current_database(), current_setting('server_version');
   SELECT pg_export_snapshot();
   ```

3. From another shell using the same runner and credentials, substitute the exported snapshot ID and capture a custom archive. Compute the SHA-256 and transfer the archive by an approved encrypted channel. End the source transaction with `ROLLBACK` once the export finishes. [PostgreSQL pg_dump](https://www.postgresql.org/docs/16/app-pgdump.html).

   ```sh
   umask 077
   PGOPTIONS='-c default_transaction_read_only=on' pg_dump \
     --dbname='service=estoa_sandbox_ro' --snapshot="$SNAPSHOT_ID" \
     --format=custom --file=sandbox.dump
   sha256sum sandbox.dump
   ```

## Restore and compare

1. In a separate machine or local environment, verify the archive digest. Start a fresh PostgreSQL cluster bound to loopback with a new data directory and credentials. Use `estoa_recovery_local` as a libpq service pointing **only** to the new cluster. Verify the destination server address, port and database name before restore. Clear inherited `PG*` overrides that refer to the source.

   ```sh
   createdb --maintenance-db='service=estoa_recovery_local dbname=postgres' estoa_recovery
   pg_restore --list sandbox.dump
   pg_restore --dbname='service=estoa_recovery_local dbname=estoa_recovery' \
     --exit-on-error --single-transaction --no-owner --no-privileges sandbox.dump
   ```

   Use the newly created target without `--clean` or `--create`. PostgreSQL roles and ACLs are outside this rehearsal. ESTOA application grants are table data and must survive the copy. [PostgreSQL pg_restore](https://www.postgresql.org/docs/16/app-pgrestore.html).

2. On the source snapshot and restored copy, compare counts and a pre-existing synthetic account's joins across `accounts`, `free_station_entitlements`, `account_admin_grants`, `subscriptions`, `subscription_payments` and, when present, `subscription_invoices`. Compare ordered migration names and digests from `estoa_schema_history`. Save the source assertions before ending the source snapshot. Record equality and return codes without row identifiers, emails or tokens. Exercise sign-in and station access on synthetic accounts only, with all outbound delivery and payment features disabled.
3. Use the revision that matches the source schema and run `accounts_readiness.database_ready()` against the local copy. An upgrade test may then migrate that copy with `ESTOA_MIGRATION_PREVIEW=true` and rerun readiness. Use a separate **synthetic-only** local database for the destructive test suite.
4. Record the UTC timestamp, PostgreSQL versions, revision, archive integrity result and assertions. Stop the disposable cluster and dispose of sensitive archives and restored data per the approved retention policy. Keep Render service configuration and connection strings pointed at their original databases.
