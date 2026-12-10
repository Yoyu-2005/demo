from datetime import timedelta

from app.core import clock

GOLDEN_ITEMS = [
    {"description": "Front bumper", "category": "PLASTIC", "amount_paise": 2_000_000},
    {"description": "Headlamp assembly", "category": "GLASS", "amount_paise": 1_500_000},
    {"description": "Bonnet", "category": "METAL", "amount_paise": 3_000_000},
    {"description": "Labour", "category": "LABOUR", "amount_paise": 2_000_000},
]

FORBIDDEN_FOR_CUSTOMERS = (
    "risk_score",
    "risk_level",
    "risk_breakdown",
    "consistency",
    "ai_recommendation",
    "ai_overridden",
    "ai_summary",
    "sha256",
    "storage_key",
)


def claim_payload(seeded, number="CC-MC-100001", days_ago=5, **overrides) -> dict:
    payload = {
        "policy_id": seeded["policies"][number],
        "type": "ACCIDENT",
        "cause": "COLLISION",
        "incident_date": (clock.today() - timedelta(days=days_ago)).isoformat(),
        "description": "Hit a divider",
        "line_items": GOLDEN_ITEMS,
    }
    return payload | overrides


def create_claim(client, headers, payload) -> dict:
    response = client.post("/api/v1/claims", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()
