from datetime import datetime, timezone
from uuid import UUID, uuid4

from pymongo import ReturnDocument

from .models import User, normalize_email


class UserRepository:
    def __init__(self, collection):
        self.collection = collection

    def ensure_indexes(self):
        self.collection.create_index("email", unique=True, name="uq_users_email")

    def create_user(self, full_name: str, email: str, password_hash: str) -> User:
        now = datetime.now(timezone.utc)
        user = User(id=uuid4(), full_name=full_name, email=email, password_hash=password_hash,
                    is_active=True, created_at=now, updated_at=now)
        self.collection.insert_one(user.model_dump(by_alias=True))
        return user

    def get_user_by_email(self, email: str) -> User | None:
        document = self.collection.find_one({"email": normalize_email(email)})
        return User.model_validate(document) if document is not None else None

    def get_user_by_id(self, identity: UUID) -> User | None:
        document = self.collection.find_one({"_id": identity})
        return User.model_validate(document) if document is not None else None

    def update_user(self, identity: UUID, **changes) -> User | None:
        if not changes or changes.keys() - {"full_name", "email", "password_hash", "is_active"}:
            raise ValueError("Invalid user update")
        current = self.get_user_by_id(identity)
        if current is None:
            return None
        updated = User.model_validate({**current.model_dump(), **changes, "updated_at": datetime.now(timezone.utc)})
        fields = updated.model_dump(include=set(changes) | {"updated_at"})
        document = self.collection.find_one_and_update({"_id": identity}, {"$set": fields},
                                                      return_document=ReturnDocument.AFTER)
        return User.model_validate(document) if document is not None else None
