"""User-scoped immutable career reports and roadmap task progress."""
from datetime import datetime, timezone
from uuid import UUID, uuid4

from pymongo import ReturnDocument


class AnalysisRepository:
    def __init__(self, analyses, progress):
        self.analyses, self.progress = analyses, progress

    def ensure_indexes(self):
        self.analyses.create_index([("user_id", 1), ("created_at", -1)], name="ix_analysis_owner_created")
        self.progress.create_index([("user_id", 1), ("analysis_id", 1), ("roadmap_version", 1), ("task_key", 1)], unique=True, name="uq_analysis_task_progress")

    def save_live(self, user_id: UUID, report: dict, filename: str):
        market = report.get("market_research") or {}
        record = {"_id": uuid4(), "user_id": user_id, "report": report,
            "target_role": report["target_role"], "target_location": report.get("target_location"),
            "resume_filename": filename, "created_at": datetime.now(timezone.utc),
            "market_data_mode": market.get("data_mode", "unknown"),
            "market_retrieved_at": market.get("retrieved_at"), "report_schema_version": "CareerReport-v1"}
        self.analyses.insert_one(record)
        return record

    def history(self, user_id: UUID, limit: int = 25):
        return list(self.analyses.find({"user_id": user_id}).sort("created_at", -1).limit(limit))

    def latest(self, user_id: UUID):
        return self.analyses.find_one({"user_id": user_id}, sort=[("created_at", -1)])

    def get(self, user_id: UUID, analysis_id: UUID):
        return self.analyses.find_one({"_id": analysis_id, "user_id": user_id})

    def get_progress(self, user_id: UUID, analysis_id: UUID, version: str):
        return list(self.progress.find({"user_id": user_id, "analysis_id": analysis_id, "roadmap_version": version}, {"_id": 0}))

    def save_progress(self, user_id: UUID, analysis_id: UUID, version: str, completed_tasks: list[dict]):
        now = datetime.now(timezone.utc)
        task_states = {item["task_key"]: item["completed"] for item in completed_tasks}
        wanted = set(task_states)
        query = {"user_id": user_id, "analysis_id": analysis_id, "roadmap_version": version}
        self.progress.delete_many({**query, "task_key": {"$nin": list(wanted)}})
        for task_key, completed in task_states.items():
            self.progress.update_one({**query, "task_key": task_key},
                                     {"$set": {"completed": completed, "updated_at": now}}, upsert=True)
        return self.get_progress(user_id, analysis_id, version)
