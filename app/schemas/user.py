from datetime import datetime
from pydantic import BaseModel



class UserOut(BaseModel):
    id: str
    email: str
    name: str
    picture: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
