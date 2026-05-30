import faiss
import PyPDF2
import numpy as np
import pickle
from sentence_transformers import SentenceTransformer

# Load FREE embedding model
embedding_model = SentenceTransformer('all-MiniLM-L6-v2')


def pdf_to_vectors(pdf_path):
    # Read PDF
    print(f"📄 Reading PDF: {pdf_path}")
    with open(pdf_path, 'rb') as f:
        pdf_reader = PyPDF2.PdfReader(f)
        total_pages = len(pdf_reader.pages)

        # Extract text from each page separately
        page_texts = []
        for page_num, page in enumerate(pdf_reader.pages):
            page_text = page.extract_text()
            page_texts.append({
                'text': page_text,
                'page_number': page_num + 1
            })

        # Combine all text for chunking
        text = ''.join([p['text'] for p in page_texts if p['text']])

    print(f"📊 Total pages: {total_pages}")
    print(f"📊 Total text length: {len(text):,} characters")
    print(f"📊 Average characters per page: {len(text) // total_pages:,}")

    # Create chunks with page tracking
    chunks = []
    chunk_metadata = []

    for i in range(0, len(text), 400):
        chunk_text = text[i:i + 500]
        chunks.append(chunk_text)

        # Estimate page
        estimated_page = min((i // (len(text) // total_pages)) + 1, total_pages)
        chunk_metadata.append({
            'start_pos': i,
            'estimated_page': estimated_page
        })

    print(f"✂️ Created {len(chunks)} chunks")

    # 🔁 REPLACED: OpenAI embeddings → SentenceTransformer
    print("🔄 Generating embeddings (FREE)...")
    embeddings = embedding_model.encode(chunks, show_progress_bar=True)

    # Convert to numpy
    embeddings = np.array(embeddings).astype('float32')

    # 🔁 IMPORTANT: dimension = 384 (MiniLM)
    print("🗂️ Creating FAISS index...")
    dimension = embeddings.shape[1]  # automatically 384
    index = faiss.IndexFlatIP(dimension)
    index.add(embeddings)

    # Save to files
    print("💾 Saving to files...")
    faiss.write_index(index, "vectors.index")
    with open("chunks.pkl", "wb") as f:
        pickle.dump({
            'chunks': chunks,
            'metadata': chunk_metadata,
            'total_pages': total_pages
        }, f)

    print("✅ Vector database created successfully!")
    print(f"📁 Files saved: vectors.index, chunks.pkl")
    print(f"📊 Vector shape: {embeddings.shape}")
    print(f"🔢 Sample vector (first 5 dims): {embeddings[0][:5]}")

    return embeddings, chunks


# Usage
if __name__ == "__main__":
    pdf_file = "b444e-ikigai-the-japanese-secret-to-a-long-and-happy-life-hector-garcia-francesc-miralles.pdf"
    embeddings, chunks = pdf_to_vectors(pdf_file)

    print("\n🎉 Setup complete! Now run 'question-vector.py'")