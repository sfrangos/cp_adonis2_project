import os
from contextlib import contextmanager
from typing import Any, Generator, Optional

try:
    import psycopg  # psycopg v3
    _DRIVER = "psycopg"
except ImportError:  # pragma: no cover
    psycopg = None
    _DRIVER = None

if _DRIVER is None:
    try:
        import psycopg2 as psycopg  # psycopg2 fallback
        _DRIVER = "psycopg2"
    except ImportError as exc:  # pragma: no cover
        raise ImportError(
            "No PostgreSQL driver found. Install one with:\n"
            "  pip install psycopg[binary]\n"
            "or\n"
            "  pip install psycopg2-binary"
        ) from exc


def build_connection_kwargs() -> dict:
    """
    Build PostgreSQL connection settings from environment variables.

    Supported environment variables:
      - PGHOST (default: localhost)
      - PGPORT (default: 5432)
      - PGDATABASE (default: postgres)
      - PGUSER (default: postgres)
      - PGPASSWORD (default: empty string)
      - PGSSLMODE (optional, e.g. disable, prefer, require)
    """
    kwargs = {
        "host": os.getenv("PGHOST", "localhost"),
        "port": int(os.getenv("PGPORT", "5432")),
        "dbname": os.getenv("PGDATABASE", "postgres"),
        "user": os.getenv("PGUSER", "postgres"),
        "password": os.getenv("PGPASSWORD", ""),
    }
    sslmode = os.getenv("PGSSLMODE")
    if sslmode:
        kwargs["sslmode"] = sslmode
    return kwargs


def connect_to_postgres() -> Any:
    """
    Return a live PostgreSQL connection using env-configured credentials.
    """
    conn_kwargs = build_connection_kwargs()
    return psycopg.connect(**conn_kwargs)


@contextmanager
def postgres_connection() -> Generator[Any, None, None]:
    """
    Context manager that opens and closes a PostgreSQL connection safely.
    """
    conn = connect_to_postgres()
    try:
        yield conn
    finally:
        conn.close()


def test_connection() -> Optional[str]:
    """
    Test connectivity and return the server version string.
    """
    with postgres_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT version();")
            row = cur.fetchone()
            return row[0] if row else None


if __name__ == "__main__":
    version = test_connection()
    print("Connected to PostgreSQL successfully.")
    print(f"Server version: {version}")
