class VoiceTranslatorClient {
    constructor() {
        this.ws = null;
        this.recognition = null;
        this.synthesis = window.speechSynthesis;
        this.isListening = false;
        this.isConnected = false;
        
        this.initElements();
        this.initSpeechRecognition();
        this.connect();
    }
    
    initElements() {
        this.statusEl = document.getElementById('status');
        this.chatEl = document.getElementById('chat');
        this.talkBtn = document.getElementById('talkBtn');
        this.clearBtn = document.getElementById('clearBtn');
        this.myLangEl = document.getElementById('myLang');
        this.serverLangEl = document.getElementById('serverLang');
        this.autoSpeakEl = document.getElementById('autoSpeak');
        this.noSupportEl = document.getElementById('noSupport');
        
        this.talkBtn.addEventListener('click', () => this.toggleListening());
        this.clearBtn.addEventListener('click', () => this.clearChat());
    }
    
    initSpeechRecognition() {
        if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
            this.noSupportEl.style.display = 'block';
            return;
        }
        
        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        this.recognition = new SpeechRecognition();
        this.recognition.continuous = false;
        this.recognition.interimResults = false;
        
        this.recognition.onstart = () => {
            this.updateStatus('Listening... Speak now!', 'listening');
        };
        
        this.recognition.onresult = (event) => {
            const text = event.results[0][0].transcript;
            this.sendMessage(text);
        };
        
        this.recognition.onerror = (event) => {
            console.error('Speech recognition error:', event.error);
            this.updateStatus('Speech recognition error: ' + event.error, 'disconnected');
            this.stopListening();
        };
        
        this.recognition.onend = () => {
            if (this.isListening) {
                setTimeout(() => this.recognition.start(), 100);
            }
        };
    }
    
    connect() {
        const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
        const port = parseInt(location.port) + 1000;
        // Fixed: Remove the '/ws' path since the server doesn't expect it
        const wsUrl = `${protocol}//${location.hostname}:${port}`;
        
        this.ws = new WebSocket(wsUrl);
        
        this.ws.onopen = () => {
            this.isConnected = true;
            this.updateStatus('Connected to server! Ready to talk.', 'connected');
            this.talkBtn.disabled = false;
        };
        
        this.ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            this.handleMessage(data);
        };
        
        this.ws.onclose = () => {
            this.isConnected = false;
            this.updateStatus('Disconnected from server. Reconnecting...', 'disconnected');
            this.talkBtn.disabled = true;
            setTimeout(() => this.connect(), 3000);
        };
        
        this.ws.onerror = (error) => {
            console.error('WebSocket error:', error);
            this.updateStatus('Connection error', 'disconnected');
        };
    }
    
    toggleListening() {
        if (this.isListening) {
            this.stopListening();
        } else {
            this.startListening();
        }
    }
    
    startListening() {
        if (!this.recognition || !this.isConnected) return;
        
        this.isListening = true;
        this.talkBtn.textContent = '🛑 Stop Talking';
        this.talkBtn.style.background = 'linear-gradient(45deg, #f44336, #d32f2f)';
        
        this.recognition.lang = this.myLangEl.value;
        this.recognition.start();
    }
    
    stopListening() {
        this.isListening = false;
        this.talkBtn.textContent = '🎤 Start Talking';
        this.talkBtn.style.background = 'linear-gradient(45deg, #667eea, #764ba2)';
        
        if (this.recognition) {
            this.recognition.stop();
        }
        
        this.updateStatus('Ready to talk', 'connected');
    }
    
    sendMessage(text) {
        if (!this.isConnected || !text.trim()) return;
        
        const message = {
            type: 'message',
            text: text,
            from_lang: this.myLangEl.value,
            to_lang: this.serverLangEl.value,
            timestamp: new Date().toISOString()
        };
        
        this.ws.send(JSON.stringify(message));
        this.addMessage('me', text, 'Translating...');
    }
    
    handleMessage(data) {
        if (data.type === 'translation') {
            this.addMessage('server', data.original, '→ ' + data.translated);
            
            if (this.autoSpeakEl.checked) {
                this.speak(data.translated);
            }
        } else if (data.type === 'your_translation') {
            // Update the last message with translation
            const messages = this.chatEl.querySelectorAll('.message.me');
            if (messages.length > 0) {
                const lastMessage = messages[messages.length - 1];
                const translationEl = lastMessage.querySelector('.translation');
                if (translationEl) {
                    translationEl.textContent = '→ ' + data.translated;
                }
            }
        }
    }
    
    speak(text) {
        if (this.synthesis && text) {
            this.synthesis.cancel(); // Stop any ongoing speech
            const utterance = new SpeechSynthesisUtterance(text);
            utterance.lang = this.myLangEl.value;
            utterance.rate = 0.9;
            utterance.pitch = 1;
            this.synthesis.speak(utterance);
        }
    }
    
    addMessage(sender, text, translation) {
        const messageEl = document.createElement('div');
        messageEl.className = `message ${sender}`;
        
        const time = new Date().toLocaleTimeString();
        const senderName = sender === 'me' ? 'You' : 'Server';
        
        messageEl.innerHTML = `
            <div class="timestamp">[${time}] ${senderName}:</div>
            <div>${text}</div>
            <div class="translation">${translation}</div>
        `;
        
        this.chatEl.appendChild(messageEl);
        this.chatEl.scrollTop = this.chatEl.scrollHeight;
    }
    
    clearChat() {
        this.chatEl.innerHTML = '<div class="message system">Chat cleared</div>';
    }
    
    updateStatus(message, className) {
        this.statusEl.textContent = message;
        this.statusEl.className = `status ${className}`;
    }
}

// Initialize the client when page loads
document.addEventListener('DOMContentLoaded', () => {
    new VoiceTranslatorClient();
});