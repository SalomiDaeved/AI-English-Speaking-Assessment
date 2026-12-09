from fastapi import APIRouter, Depends, Header, HTTPException
from app.core.security import current_user
from app.schemas.auth import to_public
import os
router=APIRouter(prefix="/internal",tags=["Internal"])
@router.get("/introspect")
def introspect(x_internal_key: str = Header(default=""), user:dict=Depends(current_user)):
    if not os.environ.get("INTERNAL_API_KEY") or x_internal_key != os.environ["INTERNAL_API_KEY"]:
        raise HTTPException(403,"Forbidden")
    return to_public(user)
