# Schema migrations

`20261129_01_initial_schema` represents the SQLAlchemy models already used by
SignalScope. It is safe to run with `alembic upgrade head` only for a new,
empty database.

For an existing database, do **not** run the initial migration: first back up
the database, compare the actual PostgreSQL schema against the migration, and
only then record the baseline without changing tables or records:

```powershell
alembic stamp 20261129_01
```

Run future reviewed migrations with `alembic upgrade head`. The application no
longer calls `Base.metadata.create_all()`; deployment automation must perform
the reviewed migration or baseline step before starting the API.
