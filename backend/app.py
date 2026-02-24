from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import chromadb
from ollama import Client

DB_DIR = "db"
COLLECTION_NAME = "documents"
EMBED_MODEL = "nomic-embed-text"
CHAT_MODEL = "ta-tutor"

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ollama = Client()
chroma = chromadb.PersistentClient(path=DB_DIR)
collection = chroma.get_or_create_collection(COLLECTION_NAME)

class ChatReq(BaseModel):
    message: str
    k: int = 5

@app.get("/health")
def health():
    return {"ok": True}

@app.post("/chat")
def chat(req: ChatReq):
    emb = ollama.embeddings(model=EMBED_MODEL, prompt=req.message)["embedding"]

    results = collection.query(
        query_embeddings=[emb],
        n_results=req.k,
        include=["documents", "metadatas"],
    )

    docs = results["documents"][0] if results.get("documents") else []
    metas = results["metadatas"][0] if results.get("metadatas") else []

    context = "\n\n---\n\n".join(
        f"[{m.get('filename','source')} | chunk {m.get('chunk_index','?')}]\n{d}"
        for d, m in zip(docs, metas)
    )

    messages = [
        {"role": "system", "content": "You are a TA tutor. Use the context. If context is insufficient, say so."},
        {"role": "user", "content": f"Context:\n{context}\n\nQuestion:\n{req.message}"},
    ]

    resp = ollama.chat(model=CHAT_MODEL, messages=messages)
    return {"answer": resp["message"]["content"], "sources": metas}