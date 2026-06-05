from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException
from sqlalchemy import desc, select

from app.db import DbSession
from app.models.client import Client
from app.schemas.client import ClientCreate, ClientRead, ClientUpdate

router = APIRouter(prefix="/api/clients", tags=["clients"])


@router.post("", status_code=201, response_model=ClientRead)
async def create_client(payload: ClientCreate, db: DbSession) -> Client:
    existing = await db.execute(select(Client).where(Client.name == payload.name))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=409,
            detail={"code": "duplicate_name", "message": f"A client named '{payload.name}' already exists."},
        )
    client = Client(
        name=payload.name,
        default_filename_pattern=payload.default_filename_pattern,
        notes=payload.notes,
    )
    db.add(client)
    await db.commit()
    await db.refresh(client)
    return client


@router.get("", response_model=list[ClientRead])
async def list_clients(db: DbSession) -> list[Client]:
    result = await db.execute(select(Client).order_by(desc(Client.created_at)))
    return list(result.scalars().all())


@router.get("/{client_id}", response_model=ClientRead)
async def get_client(client_id: uuid.UUID, db: DbSession) -> Client:
    client = await db.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Client not found."})
    return client


@router.patch("/{client_id}", response_model=ClientRead)
async def update_client(client_id: uuid.UUID, payload: ClientUpdate, db: DbSession) -> Client:
    client = await db.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Client not found."})
    if payload.name is not None:
        client.name = payload.name
    if payload.default_filename_pattern is not None:
        client.default_filename_pattern = payload.default_filename_pattern
    if payload.notes is not None:
        client.notes = payload.notes
    await db.commit()
    await db.refresh(client)
    return client
