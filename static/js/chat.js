// San Chat Real-time Messaging
class ChatManager {
    constructor(groupId, currentUserId) {
        this.groupId = groupId;
        this.currentUserId = currentUserId;
        this.lastMessageId = 0;
        this.messageForm = document.getElementById('messageForm');
        this.messageInput = document.getElementById('messageInput');
        this.chatMessages = document.getElementById('chatMessages');
        
        this.initializeChat();
        this.startPolling();
    }
    
    initializeChat() {
        // Set up form submission
        this.messageForm.addEventListener('submit', (e) => this.sendMessage(e));
        
        // Auto-focus message input
        this.messageInput.focus();
        
        // Scroll to bottom
        this.scrollToBottom();
        
        // Get initial last message ID
        const messages = this.chatMessages.querySelectorAll('.message');
        if (messages.length > 0) {
            const lastMessage = messages[messages.length - 1];
            const messageId = lastMessage.getAttribute('data-message-id');
            if (messageId) {
                this.lastMessageId = parseInt(messageId);
            }
        }
        
        // Handle Enter key in input
        this.messageInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.messageForm.dispatchEvent(new Event('submit'));
            }
        });
    }
    
    async sendMessage(e) {
        e.preventDefault();
        const message = this.messageInput.value.trim();
        if (!message) return;
        
        // Disable input temporarily
        this.messageInput.disabled = true;
        const submitBtn = this.messageForm.querySelector('button[type="submit"]');
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i>';
        
        try {
            const response = await fetch('/send_message', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ 
                    group_id: this.groupId, 
                    message: message 
                })
            });
            
            const result = await response.json();
            
            if (result.success) {
                this.addMessage(result.message);
                this.messageInput.value = '';
                this.lastMessageId = Math.max(this.lastMessageId, result.message.id);
            } else {
                this.showError('Failed to send message: ' + result.error);
            }
        } catch (error) {
            console.error('Error sending message:', error);
            this.showError('Failed to send message. Please try again.');
        } finally {
            // Re-enable input
            this.messageInput.disabled = false;
            submitBtn.disabled = false;
            submitBtn.innerHTML = '<i class="fas fa-paper-plane"></i>';
            this.messageInput.focus();
        }
    }
    
    addMessage(messageData) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${messageData.user_id == this.currentUserId ? 'own' : 'other'}`;
        messageDiv.setAttribute('data-message-id', messageData.id);
        
        const messageTime = new Date(messageData.created_at).toLocaleTimeString([], {
            hour: '2-digit',
            minute: '2-digit'
        });
        
        const userName = messageData.user_id != this.currentUserId ? 
            `${messageData.first_name} ${messageData.last_name}` : '';
        
        messageDiv.innerHTML = `
            <div class="message-info">
                ${userName}
                <span class="ms-2">${messageTime}</span>
            </div>
            <div class="message-bubble">
                ${this.escapeHtml(messageData.message)}
            </div>
        `;
        
        this.chatMessages.appendChild(messageDiv);
        this.scrollToBottom();
        
        // Add animation
        messageDiv.style.opacity = '0';
        messageDiv.style.transform = 'translateY(20px)';
        setTimeout(() => {
            messageDiv.style.transition = 'all 0.3s ease';
            messageDiv.style.opacity = '1';
            messageDiv.style.transform = 'translateY(0)';
        }, 10);
    }
    
    async checkForNewMessages() {
        try {
            const response = await fetch(`/api/groups/${this.groupId}/messages`);
            if (response.ok) {
                const messages = await response.json();
                const newMessages = messages.filter(msg => msg.id > this.lastMessageId);
                
                newMessages.forEach(messageData => {
                    this.addMessage(messageData);
                    this.lastMessageId = Math.max(this.lastMessageId, messageData.id);
                });
            }
        } catch (error) {
            console.error('Error fetching new messages:', error);
        }
    }
    
    startPolling() {
        // Poll for new messages every 2 seconds
        setInterval(() => this.checkForNewMessages(), 2000);
    }
    
    scrollToBottom() {
        this.chatMessages.scrollTop = this.chatMessages.scrollHeight;
    }
    
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
    
    showError(message) {
        // Create toast notification
        const toast = document.createElement('div');
        toast.className = 'toast show';
        toast.innerHTML = `
            <div class="toast-body">
                <i class="fas fa-exclamation-triangle text-danger me-2"></i>
                ${message}
            </div>
        `;
        
        // Add to page
        let toastContainer = document.querySelector('.toast-container');
        if (!toastContainer) {
            toastContainer = document.createElement('div');
            toastContainer.className = 'toast-container';
            document.body.appendChild(toastContainer);
        }
        
        toastContainer.appendChild(toast);
        
        // Remove after 5 seconds
        setTimeout(() => {
            toast.remove();
        }, 5000);
    }
}

// Utility functions
function copyToClipboard(text) {
    navigator.clipboard.writeText(text).then(() => {
        // Show success message
        const element = event.target;
        const originalText = element.textContent;
        element.textContent = 'Copied!';
        element.style.backgroundColor = '#d4edda';
        element.style.color = '#155724';
        
        setTimeout(() => {
            element.textContent = originalText;
            element.style.backgroundColor = '';
            element.style.color = '';
        }, 2000);
    }).catch(err => {
        console.error('Failed to copy text: ', err);
    });
}

// Initialize chat when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    // Initialize copy functionality for invite links
    document.querySelectorAll('[data-copy]').forEach(element => {
        element.addEventListener('click', function() {
            copyToClipboard(this.getAttribute('data-copy'));
        });
    });
});
