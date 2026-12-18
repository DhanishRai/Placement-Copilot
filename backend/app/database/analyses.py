"""User-scoped immutable career reports and roadmap task progress."""
from datetime import datetime, timezone
from uuid import UUID, uuid4

from pymongo import ReturnDocument
from app.learning.plan import build_learning_plan


class AnalysisRepository:
    def __init__(self, analyses, progress, journeys=None, assessment_attempts=None):
        self.analyses, self.progress = analyses, progress
        self.journeys, self.assessment_attempts = journeys, assessment_attempts

    def ensure_indexes(self):
        self.analyses.create_index([("user_id", 1), ("created_at", -1)], name="ix_analysis_owner_created")
        self.progress.create_index([("user_id", 1), ("analysis_id", 1), ("roadmap_version", 1), ("task_key", 1)], unique=True, name="uq_analysis_task_progress")
        if self.journeys is not None:
            self.journeys.create_index([("user_id", 1), ("analysis_id", 1), ("plan_version", 1)], unique=True, name="uq_learning_journey")
        if self.assessment_attempts is not None:
            self.assessment_attempts.create_index([("user_id", 1), ("analysis_id", 1), ("plan_version", 1), ("week_number", 1), ("attempt_number", 1)], name="ix_learning_attempts")

    def save_live(self, user_id: UUID, report: dict, filename: str):
        market = report.get("market_research") or {}
        record = {"_id": uuid4(), "user_id": user_id, "report": report,
            "learning_plan": build_learning_plan(report),
            "target_role": report["target_role"], "target_location": report.get("target_location"),
            "resume_filename": filename, "created_at": datetime.now(timezone.utc),
            "market_data_mode": market.get("data_mode", "unknown"),
            "market_retrieved_at": market.get("retrieved_at"), "report_schema_version": "CareerReport-v1"}
        self.analyses.insert_one(record)
        return record

    def ensure_learning_plan(self, user_id: UUID, analysis_id: UUID):
        row = self.get(user_id, analysis_id)
        if row is None:
            return None
        if row.get("learning_plan") is None:
            plan = build_learning_plan(row["report"])
            self.analyses.update_one({"_id": analysis_id, "user_id": user_id,
                                      "$or": [{"learning_plan": {"$exists": False}}, {"learning_plan": None}]},
                                     {"$set": {"learning_plan": plan}})
            row = self.get(user_id, analysis_id)
        return row

    def update_last_accessed(self, user_id: UUID, analysis_id: UUID, version: str, module_id: str):
        if self.journeys is None:
            return
        query = {"user_id": user_id, "analysis_id": analysis_id, "plan_version": version}
        self.journeys.update_one(query, {"$set": {"last_accessed_module": module_id,
                                                   "updated_at": datetime.now(timezone.utc)}}, upsert=True)

    def get_journey(self, user_id: UUID, analysis_id: UUID, version: str):
        if self.journeys is None:
            return None
        return self.journeys.find_one({"user_id": user_id, "analysis_id": analysis_id, "plan_version": version})

    def save_assessment_attempt(self, user_id: UUID, analysis_id: UUID, version: str,
                                week_number: int, result: dict):
        if self.journeys is None or self.assessment_attempts is None:
            raise RuntimeError("Assessment persistence is unavailable")
        query = {"user_id": user_id, "analysis_id": analysis_id, "plan_version": version}
        sequence = self.journeys.find_one_and_update(query,
            {"$inc": {f"assessment_attempt_counts.{week_number}": 1},
             "$set": {"updated_at": datetime.now(timezone.utc)}},
            upsert=True, return_document=ReturnDocument.AFTER)
        attempt_number = sequence.get("assessment_attempt_counts", {}).get(str(week_number), 1)
        attempt = {"_id": uuid4(), **query, "week_number": week_number,
                   "attempt_number": attempt_number, "created_at": datetime.now(timezone.utc), **result}
        self.assessment_attempts.insert_one(attempt)
        return attempt

    def assessment_history(self, user_id: UUID, analysis_id: UUID, version: str, week_number: int):
        if self.assessment_attempts is None:
            return []
        return list(self.assessment_attempts.find({"user_id": user_id, "analysis_id": analysis_id,
            "plan_version": version, "week_number": week_number}).sort("attempt_number", -1).limit(50))

    def get_assessment_attempt(self, user_id: UUID, analysis_id: UUID, version: str,
                               week_number: int, attempt_id: UUID):
        if self.assessment_attempts is None:
            return None
        return self.assessment_attempts.find_one({"_id": attempt_id, "user_id": user_id,
            "analysis_id": analysis_id, "plan_version": version, "week_number": week_number})

    def assessment_stats(self, user_id: UUID, analysis_id: UUID, version: str, week_number: int):
        if self.assessment_attempts is None:
            return {"attempt_count": 0, "average_percentage": None}
        match = {"user_id": user_id, "analysis_id": analysis_id,
                 "plan_version": version, "week_number": week_number}
        rows = list(self.assessment_attempts.aggregate([
            {"$match": match},
            {"$group": {"_id": None, "attempt_count": {"$sum": 1},
                        "average_percentage": {"$avg": "$percentage"}}},
        ]))
        if not rows:
            return {"attempt_count": 0, "average_percentage": None}
        return {"attempt_count": rows[0]["attempt_count"],
                "average_percentage": rows[0]["average_percentage"]}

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
