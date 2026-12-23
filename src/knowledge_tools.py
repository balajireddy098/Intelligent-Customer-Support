import json
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]

POLICY_PATH = (
    BASE_DIR
    / "data"
    / "knowledge_base"
    / "policies.json"
)


def get_policy(topic):

    topic = topic.strip().lower()

    try:

        with open(
            POLICY_PATH,
            "r",
            encoding="utf-8"
        ) as file:

            knowledge_base = json.load(file)

        policies = knowledge_base["policies"]

        if not isinstance(policies, dict):
            raise ValueError("Invalid policy structure")

        if topic not in policies:
            return {
                "success": False,
                "error": "Policy topic not found",
                "available_topics": list(policies.keys())
            }

        return {
            "success": True,
            "topic": topic,
            "data": policies[topic]
        }

    except (OSError, ValueError, KeyError, TypeError):

        return {
            "success": False,
            "error": "Knowledge base unavailable"
        }