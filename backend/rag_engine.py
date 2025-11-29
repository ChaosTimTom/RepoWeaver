import os
from typing import Any, Dict, List

import chromadb
import ollama

from paths import get_chroma_path
from logger import get_logger

LOG = get_logger()


class RagEngine:
    def __init__(self, db_path: str | None = None):
        if db_path is None:
            db_path = str(get_chroma_path())
        self.client = chromadb.PersistentClient(path=db_path)
        self.collection = self.client.get_or_create_collection(name="repoweaver")
        self.embedding_model = "nomic-embed-text"
        self.current_repo = None

    def ingest_repo(self, repo_path: str):
        repo_id = os.path.abspath(repo_path)
        self.current_repo = repo_id
        # Remove existing chunks for this repo to avoid duplicates
        try:
            self.collection.delete(where={"repo": repo_id})
        except Exception:
            pass

        LOG.info("Ingesting %s", repo_path)
        # Walk and chunk
        documents = []
        metadatas = []
        ids = []
        
        for root, dirs, files in os.walk(repo_path):
            # Ignore common noise
            if any(x in root for x in ["node_modules", ".git", "__pycache__", "dist", "build", ".venv", "site-packages"]):
                continue
                
            for file in files:
                if file.startswith("."): continue
                
                file_path = os.path.join(root, file)
                try:
                    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()
                        
                    chunks = self._chunk_file(content, file_path)
                    for i, chunk in enumerate(chunks):
                        documents.append(chunk["text"])
                        metadatas.append({
                            "path": file_path,
                            "chunk_index": i,
                            "start_line": chunk["start"],
                            "end_line": chunk["end"],
                            "language": self._detect_language(file_path),
                            "repo": repo_id,
                        })
                        ids.append(f"{repo_id}:{file_path}:{i}")
                except Exception as e:
                    print(f"Error processing {file_path}: {e}")

        if documents:
            # Embed and store in batches
            batch_size = 10
            total_batches = (len(documents) + batch_size - 1) // batch_size
            print(f"Processing {len(documents)} chunks in {total_batches} batches...")
            
            for i in range(0, len(documents), batch_size):
                batch_docs = documents[i:i+batch_size]
                batch_metas = metadatas[i:i+batch_size]
                batch_ids = ids[i:i+batch_size]
                
                # Generate embeddings using Ollama
                embeddings = []
                for doc in batch_docs:
                    try:
                        response = ollama.embeddings(model=self.embedding_model, prompt=doc)
                        embeddings.append(response["embedding"])
                    except Exception as e:
                        LOG.error("Error embedding chunk: %s", e)
                        embeddings.append([0.0] * 768)

                self.collection.add(
                    documents=batch_docs,
                    embeddings=embeddings,
                    metadatas=batch_metas,
                    ids=batch_ids
                )
                LOG.info("Batch %s/%s complete", i // batch_size + 1, total_batches)
            LOG.info("Ingestion complete")

    def search(self, query: str, n_results=5) -> List[Dict[str, Any]]:
        filters = {}
        if self.current_repo:
            filters = {"repo": self.current_repo}
        try:
            query_embed = ollama.embeddings(model=self.embedding_model, prompt=query)["embedding"]
            results = self.collection.query(
                query_embeddings=[query_embed],
                n_results=n_results,
                where=filters if filters else None,
            )
            
            formatted_results = []
            if results["documents"]:
                for i in range(len(results["documents"][0])):
                    formatted_results.append({
                        "content": results["documents"][0][i],
                        "metadata": results["metadatas"][0][i],
                        "distance": results["distances"][0][i] if results["distances"] else 0
                    })
            return formatted_results
        except Exception as e:
            LOG.error("Search error: %s", e)
            return []

    def _detect_language(self, path: str) -> str:
        ext = os.path.splitext(path)[1].lower()
        map = {".py": "python", ".js": "javascript", ".ts": "typescript", ".jsx": "javascript", ".tsx": "typescript", ".md": "markdown"}
        return map.get(ext, "text")

    def _chunk_file(self, content: str, path: str) -> List[Dict[str, Any]]:
        # Simplified chunking: Split by lines, approx 3000 chars
        lines = content.splitlines()
        chunks = []
        current_chunk = []
        current_length = 0
        start_line = 1
        
        for i, line in enumerate(lines):
            current_chunk.append(line)
            current_length += len(line)
            
            if current_length > 3000: 
                chunks.append({
                    "text": "\n".join(current_chunk),
                    "start": start_line,
                    "end": i + 1
                })
                current_chunk = []
                current_length = 0
                start_line = i + 2
                
        if current_chunk:
            chunks.append({
                "text": "\n".join(current_chunk),
                "start": start_line,
                "end": len(lines)
            })
            
        return chunks
