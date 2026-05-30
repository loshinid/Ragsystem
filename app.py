from flask import Flask, render_template, request, jsonify
import os
import pickle
import faiss
import numpy as np
import PyPDF2
from sentence_transformers import SentenceTransformer
from groq import Groq
from werkzeug.utils import secure_filename
import traceback

# Initialize Flask app
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
app.config['UPLOAD_FOLDER'] = 'uploads'

# Create uploads directory if it doesn't exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Load embedding model
print("🔄 Loading embedding model...")
embedding_model = SentenceTransformer('all-MiniLM-L6-v2')

# Initialize Groq client
# Note: You should set this as an environment variable in production
GROQ_API_KEY = os.getenv('GROQ_API_KEY')
client = Groq(api_key=GROQ_API_KEY)

# Global variables to store current document data
# IMPORTANT: Start with None to force user upload
current_index = None
current_chunks = None
current_metadata = None
current_total_pages = None
upload_status = "No document uploaded"


@app.route('/')
def index():
    """Render the main page"""
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def upload_pdf():
    """Handle PDF upload and processing"""
    global current_index, current_chunks, current_metadata, current_total_pages
    
    try:
        # Check if file was uploaded
        if 'file' not in request.files:
            return jsonify({'error': 'No file uploaded'}), 400
        
        file = request.files['file']
        
        # Check if file is selected
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        # Check if file is PDF
        if not file.filename.lower().endswith('.pdf'):
            return jsonify({'error': 'Only PDF files are allowed'}), 400
        
        # Save uploaded file temporarily
        filename = secure_filename(file.filename)
        temp_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(temp_path)
        
        # Process PDF
        print(f"📄 Processing PDF: {filename}")
        
        # Read PDF
        with open(temp_path, 'rb') as f:
            pdf_reader = PyPDF2.PdfReader(f)
            total_pages = len(pdf_reader.pages)
            
            # Extract text from each page
            page_texts = []
            for page_num, page in enumerate(pdf_reader.pages):
                page_text = page.extract_text()
                if page_text:
                    page_texts.append({
                        'text': page_text,
                        'page_number': page_num + 1
                    })
            
            # Combine all text for chunking
            text = ''.join([p['text'] for p in page_texts])
        
        if not text.strip():
            return jsonify({'error': 'No text could be extracted from the PDF'}), 400
        
        print(f"📊 Total pages: {total_pages}")
        print(f"📊 Total text length: {len(text):,} characters")
        
        # Create chunks with page tracking
        chunks = []
        chunk_metadata = []
        
        chunk_size = 500
        overlap = 100
        
        for i in range(0, len(text), chunk_size - overlap):
            chunk_text = text[i:i + chunk_size]
            if chunk_text.strip():
                chunks.append(chunk_text)
                
                # Estimate page
                estimated_page = min((i // (len(text) // total_pages)) + 1, total_pages)
                chunk_metadata.append({
                    'start_pos': i,
                    'estimated_page': estimated_page
                })
        
        print(f"✂️ Created {len(chunks)} chunks")
        
        # Generate embeddings
        print("🔄 Generating embeddings...")
        embeddings = embedding_model.encode(chunks, show_progress_bar=True)
        embeddings = np.array(embeddings).astype('float32')
        
        # Create FAISS index
        print("🗂️ Creating FAISS index...")
        dimension = embeddings.shape[1]
        index = faiss.IndexFlatIP(dimension)
        index.add(embeddings)
        
        # Update global variables
        current_index = index
        current_chunks = chunks
        current_metadata = chunk_metadata
        current_total_pages = total_pages
        upload_status = "PDF processed successfully"
        
        # Save to files for persistence
        faiss.write_index(index, "vectors.index")
        with open("chunks.pkl", "wb") as f:
            pickle.dump({
                'chunks': chunks,
                'metadata': chunk_metadata,
                'total_pages': total_pages
            }, f)
        
        # Clean up temporary file
        os.remove(temp_path)
        
        return jsonify({
            'success': True,
            'message': f'Successfully processed {len(chunks)} chunks from {total_pages} pages',
            'chunks_count': len(chunks),
            'pages_count': total_pages
        })
        
    except Exception as e:
        print(f"❌ Error processing PDF: {str(e)}")
        return jsonify({'error': f'Failed to process PDF: {str(e)}'}), 500


@app.route('/ask', methods=['POST'])
def ask_question():
    """Handle question answering"""
    global current_index, current_chunks, current_metadata, current_total_pages
    
    try:
        # Get question from request
        data = request.get_json()
        if not data or 'question' not in data:
            print("❌ No question provided in request")
            return jsonify({'error': 'No question provided'}), 400
        
        question = data['question'].strip()
        if not question:
            print("❌ Empty question received")
            return jsonify({'error': 'Question cannot be empty'}), 400
        
        # IMPORTANT: Check if we have processed data - NO AUTO-LOADING
        if current_index is None or current_chunks is None or current_metadata is None:
            print("❌ No document processed yet")
            return jsonify({'error': 'Please upload a PDF document first before asking questions.'}), 400
        
        print(f"🔍 Processing question: {question}")
        
        # Convert question to embedding
        try:
            query_vector = embedding_model.encode([question])
            query_vector = np.array(query_vector).astype('float32')
        except Exception as e:
            print(f"❌ Error creating question embedding: {str(e)}")
            return jsonify({'error': 'Failed to process question embedding'}), 500
        
        # Search for similar chunks
        try:
            scores, indices = current_index.search(query_vector, 3)
            print(f"🔍 Found {len(indices[0])} relevant chunks")
        except Exception as e:
            print(f"❌ Error searching vectors: {str(e)}")
            return jsonify({'error': 'Failed to search document'}), 500
        
        # Build context from relevant chunks with proper validation
        context_parts = []
        pages_referenced = []
        
        try:
            for i, (score, idx) in enumerate(zip(scores[0], indices[0])):
                if idx >= 0 and idx < len(current_chunks):
                    chunk_text = current_chunks[idx]
                    
                    # Validate metadata exists
                    if idx < len(current_metadata) and current_metadata[idx] is not None:
                        page_num = current_metadata[idx].get('estimated_page', i + 1)
                        pages_referenced.append(page_num)
                        context_parts.append(f"[Page {page_num}]: {chunk_text}")
                    else:
                        context_parts.append(f"[Chunk {i + 1}]: {chunk_text}")
                else:
                    print(f"⚠️ Invalid chunk index: {idx}")
        except Exception as e:
            print(f"❌ Error building context: {str(e)}")
            return jsonify({'error': 'Failed to build context from document'}), 500
        
        if not context_parts:
            print("❌ No valid context chunks found")
            return jsonify({'error': 'No relevant information found in document'}), 404
        
        context = '\n\n'.join(context_parts)
        
        # Generate answer using Groq with proper validation
        try:
            print("🤖 Generating answer...")
            response = client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[
                    {
                        "role": "system",
                        "content": f"You are answering questions about a {current_total_pages}-page document. Use only the provided context to answer questions. Mention page numbers when relevant. If the information is not found in the context, say 'The answer is not found in the document.' Be concise and helpful."
                    },
                    {
                        "role": "user",
                        "content": f"Context:\n{context}\n\nQuestion: {question}\n\nAnswer:"
                    }
                ]
            )
            
            # Validate response structure
            if not response or not response.choices or len(response.choices) == 0:
                print("❌ Invalid response from Groq API")
                return jsonify({'error': 'Failed to get response from AI service'}), 500
            
            if not response.choices[0].message or not response.choices[0].message.content:
                print("❌ Empty response content from Groq API")
                return jsonify({'error': 'AI service returned empty response'}), 500
            
            answer = response.choices[0].message.content
            
        except Exception as e:
            print(f"❌ Error calling Groq API: {str(e)}")
            return jsonify({'error': 'Failed to generate AI answer'}), 500
        
        return jsonify({
            'success': True,
            'answer': answer,
            'context_chunks': len(indices[0]),
            'pages_referenced': list(set(pages_referenced))
        })
        
    except Exception as e:
        print(f"❌ Unexpected error processing question: {str(e)}")
        print(f"❌ Traceback: {traceback.format_exc()}")
        return jsonify({'error': f'An unexpected error occurred: {str(e)}'}), 500


@app.route('/status', methods=['GET'])
def get_status():
    """Get current system status - NO AUTO-LOADING"""
    global current_index, current_chunks, current_total_pages, upload_status
    
    # IMPORTANT: Do NOT auto-load old data
    if current_index is not None and current_chunks is not None and current_total_pages is not None:
        return jsonify({
            'ready': True,
            'chunks_count': len(current_chunks),
            'pages_count': current_total_pages,
            'status': upload_status
        })
    else:
        return jsonify({
            'ready': False,
            'message': 'No document processed yet',
            'status': upload_status
        })


@app.route('/reset', methods=['POST'])
def reset_document():
    """Reset current document data"""
    global current_index, current_chunks, current_metadata, current_total_pages, upload_status
    
    try:
        current_index = None
        current_chunks = None
        current_metadata = None
        current_total_pages = None
        upload_status = "No document uploaded"
        
        print("🔄 Document data reset")
        return jsonify({
            'success': True,
            'message': 'Document reset successfully'
        })
    except Exception as e:
        print(f"❌ Error resetting document: {str(e)}")
        return jsonify({'error': 'Failed to reset document'}), 500


if __name__ == '__main__':
    print("🚀 Starting RAG System Web Application...")
    print("📁 Upload folder:", app.config['UPLOAD_FOLDER'])
    print("🌐 Access the app at: http://127.0.0.1:5000")
    app.run(debug=True, host='127.0.0.1', port=5000)
