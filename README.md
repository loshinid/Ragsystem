# AI-Powered RAG Document Assistant

This project is an AI-powered Document Question Answering system built using Flask, FAISS, Sentence Transformers, and the Groq API. The application allows users to upload PDF documents and interact with them through a chatbot interface. Instead of manually searching through lengthy documents, users can ask questions in natural language and receive context-aware answers instantly.

The system follows the Retrieval-Augmented Generation (RAG) approach. When a PDF is uploaded, the text is extracted, divided into smaller chunks, converted into vector embeddings, and stored in a FAISS vector database. When a user asks a question, the most relevant document chunks are retrieved and provided as context to a Large Language Model, which generates an accurate response based on the uploaded document.

### Key Features

* Upload and process PDF documents
* Semantic search using Sentence Transformers
* Fast document retrieval with FAISS
* AI-generated answers using Groq LLM
* Interactive chat-based user interface
* Responsive design for desktop and mobile devices
* Real-time document question answering

### Technologies Used

* Python
* Flask
* HTML, CSS, JavaScript
* Sentence Transformers
* FAISS Vector Database
* Groq API
* PyPDF2

### What I Learned

Through this project, I gained practical experience in:

* Retrieval-Augmented Generation (RAG) architecture
* Vector embeddings and semantic search
* Document processing and text chunking
* Building REST APIs using Flask
* Integrating Large Language Models into web applications
* Frontend and backend integration

This project helped me understand how modern AI assistants can retrieve information from custom documents and provide accurate, context-based answers in real time.