"""Clientes singleton de servicios externos (Supabase, Pinecone, Gemini)."""
from functools import lru_cache

import google.generativeai as genai
from pinecone import Pinecone, ServerlessSpec
from supabase import Client, create_client

from app.config import get_settings


@lru_cache
def get_supabase() -> Client:
    """Cliente de Supabase con service role (bypassa RLS; uso exclusivo del backend)."""
    settings = get_settings()
    return create_client(settings.supabase_url, settings.supabase_service_role_key)


@lru_cache
def get_pinecone_index():
    """Devuelve el índice de Pinecone, creándolo si no existe."""
    settings = get_settings()
    pc = Pinecone(api_key=settings.pinecone_api_key)
    existing = {idx["name"] for idx in pc.list_indexes()}
    if settings.pinecone_index not in existing:
        pc.create_index(
            name=settings.pinecone_index,
            dimension=settings.embed_dim,
            metric="cosine",
            spec=ServerlessSpec(
                cloud=settings.pinecone_cloud, region=settings.pinecone_region
            ),
        )
    return pc.Index(settings.pinecone_index)


@lru_cache
def _configure_gemini() -> None:
    genai.configure(api_key=get_settings().gemini_api_key)


def get_genai():
    """Devuelve el módulo google.generativeai ya configurado con la API key."""
    _configure_gemini()
    return genai
