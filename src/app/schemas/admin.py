from typing import Literal

from pydantic import BaseModel


class AdminStatusRead(BaseModel):
    status: Literal["ok"]
