import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from pymongo import DESCENDING, MongoClient

MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "catalogo_nosql")

client = MongoClient(MONGO_URL)
db = client[DB_NAME]
items_col = db["items"]

BASE_DIR = Path(__file__).resolve().parent


def serialize_doc(doc: dict[str, Any]) -> dict[str, Any]:
    doc["id"] = str(doc.pop("_id"))
    return doc


def seed_initial_data() -> None:
    if items_col.count_documents({}) > 0:
        return
    now = datetime.now(timezone.utc).isoformat()
    samples = [
        {
            "name": "RTX 4070 Super",
            "category": "GPU",
            "tags": ["nvidia", "ray-tracing", "12gb"],
            "specs": {"vram": "12GB GDDR6X", "tdp_watts": 220, "interface": "PCIe 4.0"},
            "active": True,
            "created_at": now,
            "updated_at": now,
        },
        {
            "name": "Monitor LG UltraGear 27\"",
            "category": "Monitor",
            "tags": ["ips", "144hz", "1ms"],
            "specs": {"resolucao": "2560x1440", "taxa_atualizacao": "144Hz", "painel": "IPS"},
            "active": True,
            "created_at": now,
            "updated_at": now,
        },
        {
            "name": "SSD NVMe 1TB",
            "category": "Armazenamento",
            "tags": ["nvme", "gen4"],
            "specs": {"leitura_mb_s": 7000, "escrita_mb_s": 5300, "formato": "M.2 2280"},
            "active": True,
            "created_at": now,
            "updated_at": now,
        },
    ]
    items_col.insert_many(samples)


@asynccontextmanager
async def lifespan(app: FastAPI):
    items_col.create_index([("created_at", DESCENDING)])
    items_col.create_index("category")
    items_col.create_index("tags")
    seed_initial_data()
    yield
    client.close()


app = FastAPI(
    title="Catálogo NoSQL — MongoDB + FastAPI",
    description="Implementação prática de banco orientado a documentos com schema flexível.",
    version="1.0.0",
    lifespan=lifespan,
)


class ItemCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    category: str = Field(..., min_length=1, max_length=50)
    tags: list[str] = Field(default_factory=list)
    specs: dict[str, Any] = Field(default_factory=dict)
    active: bool = True


class ItemUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    category: str | None = Field(default=None, min_length=1, max_length=50)
    tags: list[str] | None = None
    specs: dict[str, Any] | None = None
    active: bool | None = None


@app.get("/", include_in_schema=False)
def serve_frontend():
    return FileResponse(BASE_DIR / "static" / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "fastapi"}


@app.get("/api/db-health")
def db_health():
    result = db.command("ping")
    return {"status": "ok", "database": DB_NAME, "ping": result.get("ok")}


@app.get("/api/stats")
def get_stats():
    pipeline = [
        {"$group": {"_id": "$category", "total": {"$sum": 1}}},
        {"$sort": {"total": -1}},
    ]
    by_category = [
        {"category": row["_id"], "total": row["total"]}
        for row in items_col.aggregate(pipeline)
    ]
    return {
        "total_items": items_col.count_documents({}),
        "by_category": by_category,
    }


@app.post("/api/items", status_code=201)
def create_item(payload: ItemCreate):
    now = datetime.now(timezone.utc).isoformat()
    doc = payload.model_dump()
    doc["created_at"] = now
    doc["updated_at"] = now
    res = items_col.insert_one(doc)
    created = items_col.find_one({"_id": res.inserted_id})
    return serialize_doc(created)


@app.get("/api/items")
def list_items(
    category: str | None = Query(default=None),
    tag: str | None = Query(default=None),
    q: str | None = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
):
    query: dict[str, Any] = {}
    if category:
        query["category"] = category
    if tag:
        query["tags"] = tag
    if q:
        query["name"] = {"$regex": q, "$options": "i"}

    cursor = (
        items_col.find(query)
        .sort("created_at", DESCENDING)
        .skip(skip)
        .limit(limit)
    )
    return [serialize_doc(doc) for doc in cursor]


@app.get("/api/items/{item_id}")
def get_item(item_id: str):
    try:
        oid = ObjectId(item_id)
    except InvalidId:
        raise HTTPException(status_code=404, detail="Item não encontrado")

    doc = items_col.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=404, detail="Item não encontrado")
    return serialize_doc(doc)


@app.patch("/api/items/{item_id}")
def update_item(item_id: str, payload: ItemUpdate):
    try:
        oid = ObjectId(item_id)
    except InvalidId:
        raise HTTPException(status_code=404, detail="Item não encontrado")

    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="Nenhum campo enviado para atualização")

    updates["updated_at"] = datetime.now(timezone.utc).isoformat()
    res = items_col.update_one({"_id": oid}, {"$set": updates})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Item não encontrado")

    doc = items_col.find_one({"_id": oid})
    return serialize_doc(doc)


@app.delete("/api/items/{item_id}", status_code=204)
def delete_item(item_id: str):
    try:
        oid = ObjectId(item_id)
    except InvalidId:
        raise HTTPException(status_code=404, detail="Item não encontrado")

    res = items_col.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Item não encontrado")