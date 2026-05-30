// RAG System Frontend JavaScript

class RAGSystem {
    constructor() {
        this.initializeElements();
        this.bindEvents();
        this.checkSystemStatus();
    }

    initializeElements() {
        // Upload elements
        this.uploadArea = document.getElementById('uploadArea');
        this.uploadBtn = document.getElementById('uploadBtn');
        this.fileInput = document.getElementById('fileInput');
        this.uploadProgress = document.getElementById('uploadProgress');
        this.uploadSection = document.getElementById('uploadSection');
        
        // Chat elements
        this.chatSection = document.getElementById('chatSection');
        this.chatMessages = document.getElementById('chatMessages');
        this.questionInput = document.getElementById('questionInput');
        this.askBtn = document.getElementById('askBtn');
        this.documentInfo = document.getElementById('documentInfo');
        
        // Status and notifications
        this.statusIndicator = document.getElementById('statusIndicator');
        this.notificationContainer = document.getElementById('notificationContainer');
        this.loadingOverlay = document.getElementById('loadingOverlay');
    }

    bindEvents() {
        // Upload events
        this.uploadBtn.addEventListener('click', () => this.fileInput.click());
        this.fileInput.addEventListener('change', (e) => this.handleFileSelect(e));
        
        // Drag and drop events
        this.uploadArea.addEventListener('dragover', (e) => this.handleDragOver(e));
        this.uploadArea.addEventListener('dragleave', (e) => this.handleDragLeave(e));
        this.uploadArea.addEventListener('drop', (e) => this.handleFileDrop(e));
        
        // Chat events
        this.askBtn.addEventListener('click', () => this.askQuestion());
        this.questionInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.askQuestion();
            }
        });
        
        // Auto-resize textarea
        this.questionInput.addEventListener('input', () => this.autoResizeTextarea());
    }

    async checkSystemStatus() {
        try {
            const response = await fetch('/status');
            const data = await response.json();
            
            if (data.ready) {
                this.updateStatus('ready', 'Document loaded');
                this.showChatInterface(data.chunks_count, data.pages_count);
            } else {
                this.updateStatus('ready', 'Ready for upload');
            }
        } catch (error) {
            console.error('Error checking system status:', error);
            this.updateStatus('error', 'Connection error');
        }
    }

    handleDragOver(e) {
        e.preventDefault();
        this.uploadArea.classList.add('dragover');
    }

    handleDragLeave(e) {
        e.preventDefault();
        this.uploadArea.classList.remove('dragover');
    }

    handleFileDrop(e) {
        e.preventDefault();
        this.uploadArea.classList.remove('dragover');
        
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            this.handleFile(files[0]);
        }
    }

    handleFileSelect(e) {
        const file = e.target.files[0];
        if (file) {
            this.handleFile(file);
        }
    }

    async handleFile(file) {
        // Validate file
        if (!file.type.includes('pdf')) {
            this.showNotification('Please upload a PDF file', 'error');
            return;
        }

        if (file.size > 16 * 1024 * 1024) { // 16MB limit
            this.showNotification('File size must be less than 16MB', 'error');
            return;
        }

        // Show progress
        this.showUploadProgress();
        this.updateStatus('processing', 'Processing document...');

        // Create FormData
        const formData = new FormData();
        formData.append('file', file);

        try {
            const response = await fetch('/upload', {
                method: 'POST',
                body: formData
            });

            const result = await response.json();

            if (result.success) {
                this.hideUploadProgress();
                this.showNotification(result.message, 'success');
                this.showChatInterface(result.chunks_count, result.pages_count);
                this.updateStatus('ready', 'Document loaded');
                this.clearChatMessages();
                this.addWelcomeMessage();
            } else {
                this.hideUploadProgress();
                this.showNotification(result.error || 'Upload failed', 'error');
                this.updateStatus('error', 'Upload failed');
            }
        } catch (error) {
            this.hideUploadProgress();
            this.showNotification('Network error occurred', 'error');
            this.updateStatus('error', 'Connection error');
            console.error('Upload error:', error);
        }
    }

    showUploadProgress() {
        this.uploadProgress.style.display = 'block';
        this.uploadBtn.disabled = true;
        this.fileInput.disabled = true;
    }

    hideUploadProgress() {
        this.uploadProgress.style.display = 'none';
        this.uploadBtn.disabled = false;
        this.fileInput.disabled = false;
    }

    showChatInterface(chunksCount, pagesCount) {
        this.uploadSection.style.display = 'none';
        this.chatSection.style.display = 'flex';
        this.questionInput.disabled = false;
        this.askBtn.disabled = false;
        
        // Update document info
        this.documentInfo.innerHTML = `
            <span class="doc-chunks">${chunksCount} chunks</span>
            <span class="doc-pages">${pagesCount} pages</span>
        `;
        
        // Focus on input
        setTimeout(() => this.questionInput.focus(), 300);
    }

    clearChatMessages() {
        this.chatMessages.innerHTML = '';
    }

    addWelcomeMessage() {
        const welcomeDiv = document.createElement('div');
        welcomeDiv.className = 'welcome-message';
        welcomeDiv.innerHTML = `
            <i class="fas fa-robot"></i>
            <p>Hello! I'm ready to help you with your document. Ask me any question about the uploaded PDF.</p>
        `;
        this.chatMessages.appendChild(welcomeDiv);
        this.scrollToBottom();
    }

    async askQuestion() {
        const question = this.questionInput.value.trim();
        
        if (!question) {
            this.showNotification('Please enter a question', 'warning');
            return;
        }

        // Add user message
        this.addMessage(question, 'user');
        
        // Clear input and disable
        this.questionInput.value = '';
        this.questionInput.disabled = true;
        this.askBtn.disabled = true;
        this.updateStatus('processing', 'Thinking...');

        try {
            const response = await fetch('/ask', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ question })
            });

            const result = await response.json();

            if (result.success) {
                // Add assistant message with metadata
                const message = result.answer;
                const metadata = result.pages_referenced ? 
                    `\n\n*Referenced pages: ${result.pages_referenced.join(', ')}*` : '';
                
                this.addMessage(message + metadata, 'assistant');
                this.updateStatus('ready', 'Document loaded');
            } else {
                this.addMessage('Sorry, I encountered an error: ' + (result.error || 'Unknown error'), 'assistant');
                this.updateStatus('error', 'Error occurred');
                this.showNotification(result.error || 'Failed to get answer', 'error');
            }
        } catch (error) {
            this.addMessage('Sorry, I encountered a network error. Please try again.', 'assistant');
            this.updateStatus('error', 'Connection error');
            this.showNotification('Network error occurred', 'error');
            console.error('Question error:', error);
        } finally {
            // Re-enable input
            this.questionInput.disabled = false;
            this.askBtn.disabled = false;
            this.questionInput.focus();
        }
    }

    addMessage(text, sender) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${sender}-message`;
        
        // Process text for line breaks and formatting
        const processedText = text
            .replace(/\n/g, '<br>')
            .replace(/\*(.*?)\*/g, '<em>$1</em>');
        
        messageDiv.innerHTML = processedText;
        this.chatMessages.appendChild(messageDiv);
        this.scrollToBottom();
    }

    scrollToBottom() {
        this.chatMessages.scrollTop = this.chatMessages.scrollHeight;
    }

    autoResizeTextarea() {
        // Reset height to auto to get the correct scrollHeight
        this.questionInput.style.height = 'auto';
        // Set the height to scrollHeight + border
        this.questionInput.style.height = Math.min(this.questionInput.scrollHeight, 120) + 'px';
    }

    updateStatus(status, text) {
        const statusDot = this.statusIndicator.querySelector('.status-dot');
        const statusText = this.statusIndicator.querySelector('.status-text');
        
        // Update text
        statusText.textContent = text;
        
        // Update dot color and animation
        statusDot.className = 'status-dot';
        
        switch (status) {
            case 'ready':
                statusDot.style.background = 'var(--success-color)';
                break;
            case 'processing':
                statusDot.style.background = 'var(--warning-color)';
                break;
            case 'error':
                statusDot.style.background = 'var(--error-color)';
                break;
            default:
                statusDot.style.background = 'var(--text-muted)';
        }
    }

    showNotification(message, type = 'info') {
        const notification = document.createElement('div');
        notification.className = `notification ${type}`;
        
        const icon = this.getNotificationIcon(type);
        notification.innerHTML = `
            <i class="fas ${icon}"></i>
            <span>${message}</span>
        `;
        
        this.notificationContainer.appendChild(notification);
        
        // Auto-remove after 5 seconds
        setTimeout(() => {
            if (notification.parentNode) {
                notification.style.animation = 'slideInRight 0.3s ease reverse';
                setTimeout(() => {
                    if (notification.parentNode) {
                        notification.parentNode.removeChild(notification);
                    }
                }, 300);
            }
        }, 5000);
    }

    getNotificationIcon(type) {
        switch (type) {
            case 'success':
                return 'fa-check-circle';
            case 'error':
                return 'fa-exclamation-circle';
            case 'warning':
                return 'fa-exclamation-triangle';
            default:
                return 'fa-info-circle';
        }
    }

    showLoading(message = 'Processing...') {
        this.loadingOverlay.style.display = 'flex';
        this.loadingOverlay.querySelector('p').textContent = message;
    }

    hideLoading() {
        this.loadingOverlay.style.display = 'none';
    }
}

// Initialize the application when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new RAGSystem();
});

// Add some utility functions
function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// Add keyboard shortcuts
document.addEventListener('keydown', (e) => {
    // Ctrl/Cmd + K to focus search
    if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
        e.preventDefault();
        const questionInput = document.getElementById('questionInput');
        if (questionInput && !questionInput.disabled) {
            questionInput.focus();
        }
    }
    
    // Escape to clear input
    if (e.key === 'Escape') {
        const questionInput = document.getElementById('questionInput');
        if (questionInput === document.activeElement) {
            questionInput.value = '';
            questionInput.blur();
        }
    }
});
