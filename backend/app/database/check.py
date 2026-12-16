from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from .session import get_engine


def main():
    try:
        with get_engine().connect() as connection:
            if connection.scalar(text("SELECT 1")) != 1:
                raise SystemExit("Database check failed")
    except ValueError as error:
        raise SystemExit(str(error)) from None
    except SQLAlchemyError:
        raise SystemExit("Database check failed. Check server, database, credentials and network.") from None
    print("Database connection OK")


if __name__ == "__main__":
    main()
