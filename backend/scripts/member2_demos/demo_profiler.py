"""Offline fixture demo by default; --live sends only bundled synthetic text."""

import argparse
import asyncio
import json
from pathlib import Path
import sys

from app.agents.profiler_agent import profile_resume
from app.schemas.student_profile import StudentProfile

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "member2" / "fixtures"


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Call Gemini using bundled synthetic resume")
    args = parser.parse_args()
    if args.live:
        resume = (FIXTURES / "synthetic_resume.txt").read_text(encoding="utf-8")
        profile = await profile_resume(resume)
        print("LIVE Gemini output for synthetic input (not real student data):")
    else:
        profile = StudentProfile.model_validate_json(
            (FIXTURES / "synthetic_student_profile.json").read_text(encoding="utf-8")
        )
        print("OFFLINE synthetic fixture (not a live model response):")
    print(json.dumps(profile.model_dump(mode="json"), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except Exception as exc:
        print(f"Profiler demo failed: {type(exc).__name__}", file=sys.stderr)
        sys.exit(1)
