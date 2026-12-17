from app import config  # Load backend/.env for the standalone diagnostic.
from .session import DatabaseUnavailable, connect


def main():
    try:
        client, _ = connect()
    except DatabaseUnavailable:
        raise SystemExit("MongoDB ping failed. Check backend settings and Atlas access.") from None
    client.close()
    print("MongoDB ping succeeded")


if __name__ == "__main__":
    main()
