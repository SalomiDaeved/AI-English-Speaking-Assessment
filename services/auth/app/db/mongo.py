from functools import lru_cache
from pymongo import MongoClient, ASCENDING
import certifi
from app.core.config import settings

@lru_cache
def get_client():
    return MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=10000, tlsCAFile=certifi.where() if settings.mongodb_uri.startswith("mongodb+srv://") else None)

def get_database():
    return get_client()[settings.mongodb_database]

def get_users_collection():
    return get_database()["users"]

def ensure_indexes():
    get_users_collection().create_index([("email", ASCENDING)], unique=True)
