import faiss
import numpy as np
import pickle
import os
from groq import Groq
from sentence_transformers import SentenceTransformer

# 🔑 Set your Groq API key
client = Groq(api_key=os.getenv('GROQ_API_KEY'))

# 🔁 Load FREE embedding model
embedding_model = SentenceTransformer('all-MiniLM-L6-v2')


def ask_question(question):
    # Check if vector files exist
    if not os.path.exists("vectors.index") or not os.path.exists("chunks.pkl"):
        print("❌ Error: Vector database not found!")
        print("🔧 Please run 'pdf-vector.py' first to create the database.")
        return None

    try:
        # Load saved data
        index = faiss.read_index("vectors.index")
        with open("chunks.pkl", "rb") as f:
            data = pickle.load(f)

        chunks = data['chunks']
        metadata = data['metadata']
        total_pages = data['total_pages']

        # 🔁 Convert question → embedding
        query_vector = embedding_model.encode([question])
        query_vector = np.array(query_vector).astype('float32')

        # 🔍 Search similar chunks
        scores, indices = index.search(query_vector, 3)

        print(f"🔍 Found {len(indices[0])} relevant chunks:")
        for i, (score, idx) in enumerate(zip(scores[0], indices[0])):
            page_num = metadata[idx]['estimated_page']
            print(f"   Chunk {i + 1}: Score {score:.3f} (≈Page {page_num})")

        # 🧠 Build context
        context_parts = []
        for idx in indices[0]:
            chunk_text = chunks[idx]
            page_num = metadata[idx]['estimated_page']
            context_parts.append(f"[Page {page_num}]: {chunk_text}")

        context = '\n\n'.join(context_parts)

        # 🤖 Ask Groq (LLaMA)
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {
                    "role": "system",
                    "content": f"You are answering questions about a {total_pages}-page document. Mention page numbers when relevant. Answer only from context. If not found, say 'Not in document'."
                },
                {
                    "role": "user",
                    "content": f"Context:\n{context}\n\nQuestion: {question}\n\nAnswer:"
                }
            ]
        )

        return response.choices[0].message.content

    except Exception as e:
        print(f"❌ Error processing question: {str(e)}")
        return None


def main():
    if not os.path.exists("vectors.index") or not os.path.exists("chunks.pkl"):
        print("❌ Vector database not found!")
        print("🔧 Run: python pdf-vector.py first")
        return

    try:
        index = faiss.read_index("vectors.index")
        with open("chunks.pkl", "rb") as f:
            data = pickle.load(f)

        chunks = data['chunks']
        total_pages = data['total_pages']

        print(f"✅ Database loaded: {len(chunks)} chunks from {total_pages} pages")
    except Exception as e:
        print(f"❌ Error loading database: {str(e)}")
        return

    print("\n" + "=" * 60)
    print("🤖 RAG System Ready!")
    print("=" * 60)

    while True:
        question = input("\n❓ Your question: ").strip()

        if question.lower() in ['bye', 'quit', 'exit', 'q']:
            print("👋 Goodbye!")
            break

        if question.lower() == 'info':
            print(f"📊 Total pages: {total_pages}")
            print(f"📊 Total chunks: {len(chunks)}")
            print(f"📊 Vector dimension: 384")
            continue

        if not question:
            print("⚠️ Enter a question!")
            continue

        print("🔍 Searching...")
        answer = ask_question(question)

        if answer:
            print(f"🤖 Answer: {answer}")
        else:
            print("❌ Couldn't generate answer.")


if __name__ == "__main__":
    main()