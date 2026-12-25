from pathlib import Path

from database.database import engine


def main() -> None:
    migration_file = Path(__file__).resolve().parent / "migrations" / "001_assignment_service.sql"
    sql = migration_file.read_text(encoding="utf-8")

    # raw cursor: the % signs in the SQL are not treated as parameters
    connection = engine.raw_connection()
    try:
        connection.cursor().execute(sql)
        connection.commit()
    finally:
        connection.close()

    print("Assignment Service migration completed successfully.")


if __name__ == "__main__":
    main()
