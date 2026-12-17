from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query
from app.core.security import require_role
from app.db.mongo import get_users_collection
from app.schemas.auth import UserResponse, RoleUpdate, ActiveUpdate, to_public

router = APIRouter(prefix="/users", tags=["Admin - Users"], dependencies=[Depends(require_role("admin"))])

@router.get("", response_model=list[UserResponse])
def list_users(skip: int = Query(0, ge=0), limit: int = Query(30, ge=1, le=100), users=Depends(get_users_collection)):
    return [to_public(u) for u in users.find().sort("created_at", -1).skip(skip).limit(limit)]

def find_user(users, user_id):
    if not ObjectId.is_valid(user_id):
        raise HTTPException(404, "User not found")
    u = users.find_one({"_id": ObjectId(user_id)})
    if not u:
        raise HTTPException(404, "User not found")
    return u

@router.patch("/{user_id}/role", response_model=UserResponse)
def change_role(user_id: str, payload: RoleUpdate, admin=Depends(require_role("admin")), users=Depends(get_users_collection)):
    u = find_user(users, user_id)
    if admin["_id"] == u["_id"] and payload.role != "admin":
        raise HTTPException(400, "Cannot demote your own admin account")
    users.update_one({"_id": u["_id"]}, {"$set": {"role": payload.role}})
    u["role"] = payload.role
    return to_public(u)

@router.patch("/{user_id}/status", response_model=UserResponse)
def change_status(user_id: str, payload: ActiveUpdate, admin=Depends(require_role("admin")), users=Depends(get_users_collection)):
    u = find_user(users, user_id)
    if admin["_id"] == u["_id"] and not payload.is_active:
        raise HTTPException(400, "Cannot deactivate your own admin account")
    users.update_one({"_id": u["_id"]}, {"$set": {"is_active": payload.is_active}})
    u["is_active"] = payload.is_active
    return to_public(u)
