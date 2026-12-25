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
    "agent_unlimited": "Agen, pencarian tidak dibatasi",
    "agent": "Agen, paling banyak 2 pencarian",
}


class QuestionAnswerer(Protocol):
    def answer(self, question: str) -> Answer: ...


def load_system(name: str, llm: LLMClient) -> QuestionAnswerer:
    if name not in SYSTEMS:
        raise ValueError(f"Sistem tidak dikenal: {name}")
    version = config.VERSIONS["baseline" if name == "rag_baseline" else "improved"]
    if name.startswith("agent"):
        max_searches = None if name == "agent_unlimited" else MAX_SEARCHES
        return Agent(load_retriever(version), llm, load_documents(), max_searches)
    return SimpleRAG(load_retriever(version), llm, version.top_k, allow_math=name == "rag_math")
