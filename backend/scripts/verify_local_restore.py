"""Restore the disposable local security-test database into a new database.

Run after verify_postgres_security.py on the same disposable server. Requires
matching PostgreSQL pg_dump and pg_restore binaries on PATH or in PG_BIN_DIR.
The restored database is left in place for inspection.
"""
import os
import hashlib
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

import psycopg
from psycopg import sql

SOURCE = "clinicflow_security_test"
TARGET = "clinicflow_restore_test"


def main():
    raw = os.environ.get("CLINICFLOW_PG_TEST_ADMIN_URL", "")
    url = urlsplit(raw)
    if (url.scheme != "postgresql" or url.hostname not in ("127.0.0.1", "localhost")
            or url.path != "/" + SOURCE or url.query or url.fragment or not url.username):
        raise SystemExit("Use the disposable local clinicflow_security_test database only.")
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith("PG")}
    env.update(PGHOST="127.0.0.1", PGPORT=str(url.port or 5432), PGUSER=unquote(url.username))
    if url.password:
        env["PGPASSWORD"] = unquote(url.password)
    bin_dir = os.environ.get("PG_BIN_DIR")

    def tool(name):
        return str(Path(bin_dir) / name) if bin_dir else name

    def snapshot(connection):
        tables = connection.execute(
            "SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity "
            "FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
            "WHERE n.nspname='public' AND c.relkind='r' ORDER BY c.relname"
        ).fetchall()
        result = {}
        for name, enabled, forced in tables:
            rows = connection.execute(
                sql.SQL("SELECT to_jsonb(t)::text FROM public.{} t ORDER BY to_jsonb(t)::text")
                .format(sql.Identifier(name))
            ).fetchall()
            digest = hashlib.sha256()
            for (row,) in rows:
                digest.update(row.encode("utf-8") + b"\n")
            result[name] = (len(rows), enabled, forced, digest.hexdigest())
        return result

    with psycopg.connect(raw, autocommit=True) as source:
        if source.execute("SELECT 1 FROM pg_database WHERE datname=%s", (TARGET,)).fetchone():
            raise SystemExit("Restore target already exists. Use a fresh disposable server.")
        before = snapshot(source)
        if not all(before.get(table, (0,))[0] for table in ("users", "appointments", "clinical_notes")):
            raise SystemExit("Expected fictional user, appointment and clinical-note rows.")
        with tempfile.TemporaryDirectory(prefix="clinicflow-restore-") as directory:
            dump = str(Path(directory) / "test.dump")
            subprocess.run([tool("pg_dump"), "--format=custom", "--no-owner", "--no-acl",
                            "--file", dump, SOURCE], env=env, check=True)
            source.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(TARGET)))
            subprocess.run([tool("pg_restore"), "--exit-on-error", "--no-owner", "--no-acl",
                            "--dbname", TARGET, dump], env=env, check=True)
        target_url = raw.rsplit("/", 1)[0] + "/" + TARGET
        with psycopg.connect(target_url) as restored:
            after = snapshot(restored)
        if before != after:
            raise AssertionError("Restored table contents or row-security flags differ.")
    print(f"Restored {len(before)} tables with matching contents and row-security flags.")


if __name__ == "__main__":
    main()
