# modules/memory/memory.py
from config.settings import FAISS_INDEX_PATH         # <-- import ajouté
import faiss, numpy as np
from sentence_transformers import SentenceTransformer

from database.models import MemoryEntry

embedder = SentenceTransformer('all-MiniLM-L6-v2')
dim = embedder.get_sentence_embedding_dimension()

# charger ou init index
try:
    index = faiss.read_index(FAISS_INDEX_PATH)
except:
    index = faiss.IndexFlatIP(dim)

id_mapping = []

def store_memory(db, thread_id, content, mtype):
    vector = embedder.encode(content)
    mem = MemoryEntry(thread_id=thread_id, content=content,
                      embedding=vector.tolist(), type=mtype)
    db.add(mem); db.commit()

    # FAISS
    idx = len(id_mapping)
    id_mapping.append(mem.id)
    vec = np.array([vector], dtype='float32')
    faiss.normalize_L2(vec)
    index.add(vec)
    faiss.write_index(index, FAISS_INDEX_PATH)

    # sliding window
    entries = db.query(MemoryEntry).filter_by(thread_id=thread_id).order_by(MemoryEntry.timestamp).all()
    if len(entries) > 10:
        oldest = entries[0]
        db.delete(oldest); db.commit()

def retrieve_context(vector, top_k=5):
    vec = np.array([vector], dtype='float32')
    faiss.normalize_L2(vec)
    D, I = index.search(vec, top_k)
    return [id_mapping[i] for i in I[0]]
