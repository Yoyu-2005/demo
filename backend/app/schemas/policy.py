from datetime import date

from app.schemas.common import ORMModel


class PolicyOut(ORMModel):
    id: int
    policy_number: str
    vehicle_reg: str
    make_model: str
    manufacture_date: date
    idv_paise: int
    deductible_paise: int
    addons: list[str]
    start_date: date
    end_date: date
    is_active: bool = False
