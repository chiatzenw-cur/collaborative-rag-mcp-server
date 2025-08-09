# to run: python server.py
import os, json, base64, tempfile, uuid
from typing import List, Optional, Dict
from mcp.server import FastMCP
from mcp.types import Tool, CallToolResult, Resource, ResourceContents, TextContent
from pydantic import BaseModel, Field
from dotenv import load_dotenv

# SQLite + FAISS
import sqlite3
import faiss
import numpy as np

# embedding
import tiktoken
from openai import OpenAI

load_dotenv()  # load OPENAI_API_KEY

OPENAI_EMB = os.getenv("OPENAI_EMBED_MODEL", "text-embedding-3-large")
client = OpenAI()

DB = sqlite3.connect("rag.db")
DB.execute("""CREATE TABLE IF NOT EXISTS tenants(
  id TEXT PRIMARY KEY, name TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
DB.execute("""CREATE TABLE IF NOT EXISTS documents(
  id TEXT PRIMARY KEY, tenant_id TEXT, filename TEXT, mime TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
DB.execute("""CREATE TABLE IF NOT EXISTS chunks(
  id INTEGER PRIMARY KEY AUTOINCREMENT, document_id TEXT, idx INT, content TEXT)""")
DB.execute("""CREATE TABLE IF NOT EXISTS vectors(
  chunk_id INT PRIMARY KEY, dim INT, vec BLOB)""")
DB.commit()

# —— FAISS in memory, rebuilt from db after reboot—— 
faiss_index = None
dim = 0
id_map = {}  # faiss id -> chunk_id

def embed_texts(texts: List[str]) -> np.ndarray:
    # OpenAI embedding
    resp = client.embeddings.create(model=OPENAI_EMB, input=texts)
    vecs = np.array([d.embedding for d in resp.data], dtype="float32")
    return vecs

def ensure_faiss():
    global faiss_index, dim
    if faiss_index is None:
        # try to load dimension from DB
        cur = DB.execute("SELECT dim FROM vectors LIMIT 1")
        row = cur.fetchone()
        dim = row[0] if row else 3072  # 兜底
        faiss_index = faiss.IndexFlatIP(dim)
        # load vectors from DB
        cur = DB.execute("SELECT chunk_id, dim, vec FROM vectors")
        rows = cur.fetchall()
        if rows:
            X = []
            ids = []
            for (cid, d, blob) in rows:
                v = np.frombuffer(blob, dtype="float32")
                X.append(v); ids.append(cid)
            X = np.vstack(X)
            faiss.normalize_L2(X)
            faiss_index.add(X)
            for i, cid in enumerate(ids):
                id_map[i] = cid

def add_vectors(chunk_ids: List[int], vecs: np.ndarray):
    global dim
    ensure_faiss()
    if dim == 0: dim = vecs.shape[1]
    # write to DB
    for cid, v in zip(chunk_ids, vecs):
        DB.execute("INSERT OR REPLACE INTO vectors(chunk_id, dim, vec) VALUES (?,?,?)",
                   (cid, vecs.shape[1], v.tobytes()))
    DB.commit()
    # add vectors to FAISS index
    faiss.normalize_L2(vecs)
    offset = faiss_index.ntotal
    faiss_index.add(vecs)
    for i, cid in enumerate(chunk_ids):
        id_map[offset + i] = cid

def search_vectors(qvec: np.ndarray, top_k: int):
    ensure_faiss()
    faiss.normalize_L2(qvec)
    D, I = faiss_index.search(qvec, top_k)
    results = []
    for idx, score in zip(I[0], D[0]):
        if idx == -1: continue
        chunk_id = id_map.get(idx)
        cur = DB.execute("SELECT content, document_id FROM chunks WHERE id=?", (chunk_id,))
        row = cur.fetchone()
        if not row: continue
        results.append({"chunk_id": chunk_id, "score": float(score), "content": row[0], "document_id": row[1]})
    return results

# text splitting
def split_text(text: str, max_tokens=800, overlap=120):
    enc = tiktoken.get_encoding("cl100k_base")
    toks = enc.encode(text)
    out = []
    i = 0; idx = 0
    while i < len(toks):
        j = min(i + max_tokens, len(toks))
        piece = enc.decode(toks[i:j])
        out.append((idx, piece))
        # Fix infinite loop: ensure we always advance
        next_i = j - overlap
        i = max(i + 1, next_i) if next_i <= i else next_i
        idx += 1
    return out

# supported file types: PDF/Docx/Plain Text
def extract_text_from_file(path: str, mime: str) -> str:
    if mime.endswith("pdf"):
        import fitz
        doc = fitz.open(path)
        return "\n".join([p.get_text() for p in doc])
    elif mime.endswith("wordprocessingml.document") or path.lower().endswith(".docx"):
        from docx import Document
        d = Document(path)
        return "\n".join([p.text for p in d.paragraphs])
    else:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()

# —— MCP Server —— 
srv = FastMCP(name="multi-tenant-rag")

class CreateTenantParams(BaseModel):
    name: str

@srv.tool()
def create_tenant(params: CreateTenantParams) -> CallToolResult:
    # Check if tenant name already exists
    cur = DB.execute("SELECT 1 FROM tenants WHERE name=?", (params.name,))
    if cur.fetchone():
        return CallToolResult(isError=True, content=[TextContent(type="text", text=f"Tenant '{params.name}' already exists")])
    
    # Use name as the ID
    DB.execute("INSERT INTO tenants(id,name) VALUES(?,?)", (params.name, params.name))
    DB.commit()
    return CallToolResult(content=[TextContent(type="text", text=json.dumps({"tenant_name": params.name}))])

class UploadParams(BaseModel):
    tenant_id: str
    filename: str
    mime_type: str
    path: Optional[str] = None
    base64: Optional[str] = None

@srv.tool()
def upload_document(params: UploadParams) -> CallToolResult:
    # if tenant exists
    cur = DB.execute("SELECT 1 FROM tenants WHERE id=?", (params.tenant_id,))
    if not cur.fetchone():
        return CallToolResult(isError=True, content=[TextContent(type="text", text="tenant not found")])

    # file path determination
    if params.path:
        fpath = params.path
    else:
        if not params.base64: 
            return CallToolResult(isError=True, content=[TextContent(type="text", text="need path or base64")])
        data = base64.b64decode(params.base64)
        fd, fpath = tempfile.mkstemp()
        with os.fdopen(fd, "wb") as w: w.write(data)

    # create document entry
    doc_id = str(uuid.uuid4())
    DB.execute("INSERT INTO documents(id,tenant_id,filename,mime) VALUES(?,?,?,?)",
               (doc_id, params.tenant_id, params.filename, params.mime_type))
    # extract text and split into chunks
    text = extract_text_from_file(fpath, params.mime_type)
    pieces = split_text(text)
    chunk_ids, bodies = [], []
    for idx, piece in pieces:
        DB.execute("INSERT INTO chunks(document_id, idx, content) VALUES(?,?,?)",
                   (doc_id, idx, piece))
        chunk_ids.append(DB.execute("SELECT last_insert_rowid()").fetchone()[0])
        bodies.append(piece)
    DB.commit()
    # add vectors
    vecs = embed_texts(bodies)
    add_vectors(chunk_ids, vecs)

    return CallToolResult(content=[TextContent(type="text", text=json.dumps({"document_id":doc_id,"chunks":len(chunk_ids)}))])

class QueryParams(BaseModel):
    tenant_id: str
    question: str
    top_k: int = 8
    doc_filter: List[str] = Field(default_factory=list)

@srv.tool()
def query(params: QueryParams) -> CallToolResult:
    # embed question
    qv = embed_texts([params.question])
    hits = search_vectors(qv, params.top_k)
    # context assembly
    context = "\n\n".join([f"[{i+1}] {h['content']}" for i,h in enumerate(hits)])
    prompt = f"基于下列文档片段回答问题并在结尾给出使用到的片段编号：\n{context}\n\n问题：{params.question}\n"
    ans = client.chat.completions.create(
        model=os.getenv("OPENAI_CHAT_MODEL","gpt-4o-mini"),
        messages=[{"role":"user","content":prompt}]
    ).choices[0].message.content
    return CallToolResult(content=[TextContent(type="text", text=json.dumps({
        "answer": ans, 
        "sources":[{"document_id":h["document_id"], "chunk_id":h["chunk_id"], "score":h["score"]} for h in hits]
    }))])

class ListDocsParams(BaseModel):
    tenant_id: str

@srv.tool()
def list_documents(params: ListDocsParams) -> CallToolResult:
    cur = DB.execute("SELECT id, filename, mime, created_at FROM documents WHERE tenant_id=? ORDER BY created_at DESC", (params.tenant_id,))
    rows = [{"document_id":r[0], "filename":r[1], "mime":r[2], "created_at":r[3]} for r in cur.fetchall()]
    return CallToolResult(content=[TextContent(type="text", text=json.dumps(rows))])

# —— Resources —— 
@srv.resource("rag://{tenant_id}/documents", 
              name="Documents", 
              description="List of documents for a tenant", 
              mime_type="application/json")
def res_documents(tenant_id: str) -> str:
    cur = DB.execute("SELECT id, filename, mime FROM documents WHERE tenant_id=?", (tenant_id,))
    rows = [{"document_id":r[0], "filename":r[1], "mime":r[2]} for r in cur.fetchall()]
    return json.dumps(rows, ensure_ascii=False)

@srv.resource("rag://{tenant_id}/doc/{document_id}", 
              name="Document Chunks", 
              description="Chunks of a document", 
              mime_type="application/json")
def res_doc_contents(tenant_id: str, document_id: str) -> str:
    cur = DB.execute("""SELECT c.id, c.idx, substr(c.content,1,200) FROM chunks c
                        JOIN documents d ON d.id=c.document_id
                        WHERE d.tenant_id=? AND d.id=? ORDER BY c.idx""", (tenant_id, document_id))
    rows = [{"chunk_id":r[0], "idx":r[1], "preview":r[2]} for r in cur.fetchall()]
    return json.dumps(rows, ensure_ascii=False)

if __name__ == "__main__":
    # 通过 stdio 启动（Claude Desktop / 其他客户端可直接连）
    srv.run()  # 默认 stdio
