from typing import Annotated

from fastapi import APIRouter, Form
from pydantic import BaseModel

class LoginFormData(BaseModel):
    username: str
    password: str

router = APIRouter()


@router.post("/login/")
async def login(userinfo: Annotated[LoginFormData, Form()]):
    return {"userinfo": userinfo}
