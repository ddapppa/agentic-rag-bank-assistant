"""Sistem tanya jawab yang dibandingkan, dari yang paling sederhana."""

from typing import Protocol

from src import config
from src.agent import MAX_SEARCHES, Agent
from src.answer import Answer
from src.documents import load_documents
from src.llm import LLMClient
from src.rag import SimpleRAG
from src.retrieval import load_retriever

SYSTEMS = {
    "rag_baseline": "RAG dasar",
    "rag_improved": "RAG dengan pencarian yang diperbaiki",
    "rag_math": "RAG yang diperbaiki dan boleh menghitung",
    "rag_joined": "Sama dengan rag_math, tetapi bacaannya lebih banyak dan disambung",
    "rag_layout": "Sama dengan rag_joined, tetapi halamannya dibaca per sel tabel dan per kolom",
    "rag_full_document": "Sama dengan rag_layout, tetapi dokumen yang disebut di pertanyaan dibaca seluruhnya",
    "agent_unlimited": "Agen, pencarian tidak dibatasi",
    "agent": "Agen, paling banyak 2 pencarian",
}

# Sistem yang tidak disebut di sini memakai versi pencarian "improved".
SEARCH_VERSIONS = {
    "rag_baseline": "baseline",
    "rag_joined": "joined",
    "rag_layout": "layout",
    "rag_full_document": "full_document",
}
WITHOUT_MATH = ("rag_baseline", "rag_improved")


class QuestionAnswerer(Protocol):
    def answer(self, question: str) -> Answer: ...


def search_version(name: str) -> config.SearchVersion:
    return config.VERSIONS[SEARCH_VERSIONS.get(name, "improved")]


def load_system(name: str, llm: LLMClient) -> QuestionAnswerer:
    if name not in SYSTEMS:
        raise ValueError(f"Sistem tidak dikenal: {name}")
    version = search_version(name)
    if name.startswith("agent"):
        max_searches = None if name == "agent_unlimited" else MAX_SEARCHES
        return Agent(load_retriever(version), llm, load_documents(), max_searches)
    return SimpleRAG(load_retriever(version), llm, version.top_k, allow_math=name not in WITHOUT_MATH)
