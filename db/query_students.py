from db.postgres_connection import postgres_connection


def print_all_students() -> None:
    query = "SELECT * FROM students;"

    with postgres_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query)
            rows = cur.fetchall()

    if not rows:
        print("No records found in table: students")
        return

    print(f"Total records: {len(rows)}")
    for idx, row in enumerate(rows, start=1):
        print(f"{idx}: {row}")


if __name__ == "__main__":
    print_all_students()
