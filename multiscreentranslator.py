import asyncio
import websockets
import json
import threading
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import speech_recognition as sr
from googletrans import Translator
import pyttsx3
import queue
from datetime import datetime
import webbrowser
import socket
from http.server import HTTPServer, SimpleHTTPRequestHandler
import os

class WebVoiceTranslatorServer:
    def __init__(self, root):
        self.root = root
        self.root.title("Voice Translator Server")
        self.root.geometry("800x600")
        
        # Initialize components
        self.recognizer = sr.Recognizer()
        self.microphone = sr.Microphone()
        self.translator = Translator()
        self.tts_engine = pyttsx3.init()
        
        # Server components
        self.websocket_server = None
        self.http_server = None
        self.connected_clients = set()
        self.is_server_running = False
        self.is_listening = False
        self.event_loop = None
        self.websocket_thread = None
        
        # Queues for thread communication
        self.text_queue = queue.Queue()
        self.server_queue = queue.Queue()
        
        # Language codes
        self.languages = {
            'English': 'en',
            'Spanish': 'es',
            'French': 'fr',
            'German': 'de',
            'Italian': 'it',
            'Portuguese': 'pt',
            'Russian': 'ru',
            'Chinese (Simplified)': 'zh',
            'Japanese': 'ja',
            'Korean': 'ko',
            'Arabic': 'ar',
            'Hindi': 'hi'
        }
        
        self.setup_ui()
        self.setup_microphone()
        self.setup_tts()
        
    def setup_ui(self):
        # Title
        title_label = tk.Label(self.root, text="Voice Translator Server", 
                              font=("Arial", 18, "bold"))
        title_label.pack(pady=10)
        
        # Server control frame
        server_frame = tk.Frame(self.root, relief=tk.RAISED, bd=1)
        server_frame.pack(fill=tk.X, padx=20, pady=10)
        
        tk.Label(server_frame, text="Server Control", 
                font=("Arial", 12, "bold")).pack(pady=5)
        
        # Server controls
        server_controls = tk.Frame(server_frame)
        server_controls.pack(pady=5)
        
        tk.Label(server_controls, text="Port:").pack(side=tk.LEFT)
        self.port_entry = tk.Entry(server_controls, width=8)
        self.port_entry.insert(0, "8080")
        self.port_entry.pack(side=tk.LEFT, padx=5)
        
        self.start_server_button = tk.Button(server_controls, text="Start Server", 
                                           command=self.start_server,
                                           bg="#4CAF50", fg="white", font=("Arial", 10, "bold"))
        self.start_server_button.pack(side=tk.LEFT, padx=10)
        
        self.stop_server_button = tk.Button(server_controls, text="Stop Server", 
                                          command=self.stop_server,
                                          bg="#f44336", fg="white", font=("Arial", 10, "bold"),
                                          state=tk.DISABLED)
        self.stop_server_button.pack(side=tk.LEFT, padx=5)
        
        self.open_browser_button = tk.Button(server_controls, text="Open in Browser", 
                                           command=self.open_browser,
                                           bg="#2196F3", fg="white", font=("Arial", 10, "bold"),
                                           state=tk.DISABLED)
        self.open_browser_button.pack(side=tk.LEFT, padx=5)
        
        # Server status and URL display
        self.server_status = tk.Label(server_frame, text="Server stopped", 
                                     font=("Arial", 10), fg="red")
        self.server_status.pack(pady=2)
        
        self.url_label = tk.Label(server_frame, text="", 
                                 font=("Arial", 9), fg="blue", cursor="hand2")
        self.url_label.pack(pady=2)
        self.url_label.bind("<Button-1>", self.copy_url_to_clipboard)
        
        # Language selection frame
        lang_frame = tk.Frame(self.root)
        lang_frame.pack(pady=10)
        
        tk.Label(lang_frame, text="My Language:", font=("Arial", 11)).pack(side=tk.LEFT)
        self.my_lang_var = tk.StringVar(value="English")
        self.my_lang_combo = ttk.Combobox(lang_frame, textvariable=self.my_lang_var,
                                         values=list(self.languages.keys()),
                                         state="readonly", width=18)
        self.my_lang_combo.pack(side=tk.LEFT, padx=10)
        
        tk.Label(lang_frame, text="Client's Language:", font=("Arial", 11)).pack(side=tk.LEFT)
        self.client_lang_var = tk.StringVar(value="Spanish")
        self.client_lang_combo = ttk.Combobox(lang_frame, textvariable=self.client_lang_var,
                                             values=list(self.languages.keys()),
                                             state="readonly", width=18)
        self.client_lang_combo.pack(side=tk.LEFT, padx=10)
        
        # Voice controls frame
        voice_frame = tk.Frame(self.root)
        voice_frame.pack(pady=10)
        
        # TTS controls
        tts_frame = tk.Frame(voice_frame)
        tts_frame.pack(side=tk.LEFT, padx=20)
        
        tk.Label(tts_frame, text="Text-to-Speech", font=("Arial", 10, "bold")).pack()
        self.auto_speak_var = tk.BooleanVar(value=True)
        self.auto_speak_check = tk.Checkbutton(tts_frame, text="Auto-speak received messages",
                                              variable=self.auto_speak_var)
        self.auto_speak_check.pack()
        
        # Control buttons
        button_frame = tk.Frame(voice_frame)
        button_frame.pack(side=tk.LEFT, padx=20)
        
        self.start_button = tk.Button(button_frame, text="Start Talking", 
                                     command=self.toggle_listening,
                                     bg="#4CAF50", fg="white", 
                                     font=("Arial", 11, "bold"),
                                     width=12, state=tk.DISABLED)
        self.start_button.pack(pady=5)
        
        self.clear_button = tk.Button(button_frame, text="Clear Chat", 
                                     command=self.clear_text,
                                     bg="#f44336", fg="white",
                                     font=("Arial", 11, "bold"),
                                     width=12)
        self.clear_button.pack(pady=5)
        
        # Connection info
        conn_info_frame = tk.Frame(self.root)
        conn_info_frame.pack(pady=5)
        
        self.client_count_label = tk.Label(conn_info_frame, text="Connected clients: 0", 
                                          font=("Arial", 10))
        self.client_count_label.pack()
        
        # Status label
        self.status_label = tk.Label(self.root, text="Start server to begin", 
                                   font=("Arial", 10), fg="blue")
        self.status_label.pack(pady=5)
        
        # Chat display
        chat_frame = tk.Frame(self.root)
        chat_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        tk.Label(chat_frame, text="Conversation:", 
                font=("Arial", 12, "bold")).pack(anchor=tk.W)
        
        self.chat_display = scrolledtext.ScrolledText(chat_frame, height=12,
                                                     font=("Arial", 10),
                                                     wrap=tk.WORD, state=tk.DISABLED)
        self.chat_display.pack(fill=tk.BOTH, expand=True)
        
        # Configure text tags for styling
        self.chat_display.tag_configure("me", foreground="blue", font=("Arial", 10, "bold"))
        self.chat_display.tag_configure("client", foreground="green", font=("Arial", 10, "bold"))
        self.chat_display.tag_configure("translation", foreground="gray", font=("Arial", 9, "italic"))
        self.chat_display.tag_configure("system", foreground="red", font=("Arial", 9))
        
        # Start checking for updates
        self.root.after(100, self.check_queues)
    
    def copy_url_to_clipboard(self, event):
        """Copy URL to clipboard when clicked"""
        url = self.url_label.cget("text").replace("Share this URL: ", "")
        if url:
            self.root.clipboard_clear()
            self.root.clipboard_append(url)
            self.status_label.config(text="URL copied to clipboard!", fg="green")
        
    def setup_microphone(self):
        """Calibrate microphone for ambient noise"""
        try:
            with self.microphone as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=1)
        except Exception as e:
            messagebox.showerror("Microphone Error", 
                               f"Could not access microphone: {str(e)}")
    
    def setup_tts(self):
        """Setup text-to-speech engine"""
        try:
            voices = self.tts_engine.getProperty('voices')
            if voices:
                self.tts_engine.setProperty('voice', voices[0].id)
            self.tts_engine.setProperty('rate', 150)
            self.tts_engine.setProperty('volume', 0.8)
        except Exception as e:
            print(f"TTS setup warning: {e}")

    def get_local_ip(self):
        """Get the local IP address"""
        try:
            # Connect to a remote server to determine local IP
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except:
            return "localhost"
    
    def start_server(self):
        """Start the web server and WebSocket server"""
        try:
            port = int(self.port_entry.get())
            websocket_port = port + 1000
            
            # Check if web directory exists
            web_dir = os.path.join(os.path.dirname(__file__), 'web')
            if not os.path.exists(web_dir):
                messagebox.showerror("Directory Error", 
                                   f"Web directory not found: {web_dir}")
                return
            
            # Start HTTP server for serving web files
            os.chdir(web_dir)
            self.http_server = HTTPServer(('', port), SimpleHTTPRequestHandler)
            threading.Thread(target=self.http_server.serve_forever, daemon=True).start()
            os.chdir('..')
            
            # Start WebSocket server in a separate thread
            def start_websocket_server():
                try:
                    # Create new event loop for this thread
                    self.event_loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(self.event_loop)
                    
                    # Create and start the WebSocket server
                    async def run_server():
                        self.websocket_server = await websockets.serve(
                            self.handle_websocket,
                            '',
                            websocket_port,
                            ping_interval=20,
                            ping_timeout=10
                        )
                        await self.websocket_server.wait_closed()
                    
                    # Run the server
                    self.event_loop.run_until_complete(run_server())
                    
                except Exception as e:
                    self.server_queue.put(("error", f"WebSocket server error: {str(e)}"))
            
            # Start WebSocket server thread
            self.websocket_thread = threading.Thread(target=start_websocket_server, daemon=True)
            self.websocket_thread.start()
            
            self.is_server_running = True
            local_ip = self.get_local_ip()
            
            self.server_queue.put(("started", {"port": port, "ip": local_ip, "ws_port": websocket_port}))
            self.text_queue.put(("system", f"Server started on port {port}, WebSocket on {websocket_port}"))
            
        except ValueError:
            messagebox.showerror("Port Error", "Please enter a valid port number")
        except Exception as e:
            messagebox.showerror("Server Error", f"Could not start server: {str(e)}")
    
    async def handle_websocket(self, websocket, path):
        """Handle WebSocket connections"""
        self.connected_clients.add(websocket)
        self.server_queue.put(("client_connected", len(self.connected_clients)))
        
        try:
            async for message in websocket:
                try:
                    data = json.loads(message)
                    if data['type'] == 'message':
                        await self.handle_client_message(websocket, data)
                except json.JSONDecodeError:
                    print(f"Invalid JSON received: {message}")
                except Exception as e:
                    print(f"Error processing message: {e}")
                    
        except websockets.exceptions.ConnectionClosed:
            pass
        except Exception as e:
            print(f"WebSocket error: {e}")
        finally:
            self.connected_clients.discard(websocket)
            self.server_queue.put(("client_disconnected", len(self.connected_clients)))
    
    async def handle_client_message(self, websocket, data):
        """Handle message from web client"""
        try:
            # Translate client's message to server language
            my_lang_code = self.languages[self.my_lang_var.get()]
            translated = self.translator.translate(
                data['text'], 
                src=data['from_lang'], 
                dest=my_lang_code
            )
            
            # Send translation back to client
            response = {
                'type': 'your_translation',
                'translated': self.translator.translate(
                    data['text'], 
                    src=data['from_lang'], 
                    dest=data['to_lang']
                ).text
            }
            await websocket.send(json.dumps(response))
            
            # Add to server chat and speak
            self.text_queue.put(("received", {
                "original": data['text'],
                "translated": translated.text
            }))
            
        except Exception as e:
            self.text_queue.put(("system", f"Translation error: {str(e)}"))
    
    def send_to_clients_sync(self, message):
        """Send message to all connected clients (thread-safe)"""
        if self.connected_clients and self.event_loop and not self.event_loop.is_closed():
            try:
                asyncio.run_coroutine_threadsafe(
                    self.send_to_clients(message),
                    self.event_loop
                )
            except Exception as e:
                print(f"Error sending to clients: {e}")
    
    async def send_to_clients(self, message):
        """Send message to all connected clients"""
        if self.connected_clients:
            # Create a copy of the set to avoid modification during iteration
            clients = self.connected_clients.copy()
            for client in clients:
                try:
                    await client.send(json.dumps(message))
                except websockets.exceptions.ConnectionClosed:
                    self.connected_clients.discard(client)
                except Exception as e:
                    print(f"Error sending to client: {e}")
                    self.connected_clients.discard(client)
    
    def stop_server(self):
        """Stop the servers"""
        self.is_server_running = False
        
        # Stop HTTP server
        if self.http_server:
            try:
                self.http_server.shutdown()
                self.http_server.server_close()
            except Exception as e:
                print(f"Error stopping HTTP server: {e}")
            finally:
                self.http_server = None
        
        # Stop WebSocket server
        if self.websocket_server and not self.websocket_server.is_serving():
            try:
                if self.event_loop and not self.event_loop.is_closed():
                    asyncio.run_coroutine_threadsafe(
                        self.websocket_server.close(),
                        self.event_loop
                    )
                    asyncio.run_coroutine_threadsafe(
                        self.websocket_server.wait_closed(),
                        self.event_loop
                    )
            except Exception as e:
                print(f"Error stopping WebSocket server: {e}")
        
        # Stop event loop
        if self.event_loop and not self.event_loop.is_closed():
            try:
                self.event_loop.call_soon_threadsafe(self.event_loop.stop)
            except Exception as e:
                print(f"Error stopping event loop: {e}")
        
        # Clear clients
        self.connected_clients.clear()
        self.websocket_server = None
        self.event_loop = None
        
        self.server_queue.put(("stopped", {}))
        self.text_queue.put(("system", "Server stopped"))
    
    def open_browser(self):
        """Open the web client in browser"""
        if self.is_server_running:
            port = int(self.port_entry.get())
            url = f"http://localhost:{port}"
            webbrowser.open(url)
    
    def toggle_listening(self):
        """Start or stop listening for speech"""
        if not self.is_server_running:
            messagebox.showwarning("Server Not Running", "Please start the server first")
            return
            
        if not self.is_listening:
            self.start_listening()
        else:
            self.stop_listening()
    
    def start_listening(self):
        """Start listening for speech"""
        self.is_listening = True
        self.start_button.config(text="Stop Talking", bg="#f44336")
        self.status_label.config(text="Listening... Speak now!", fg="red")
        
        # Start listening in a separate thread
        threading.Thread(target=self.listen_continuously, daemon=True).start()
    
    def stop_listening(self):
        """Stop listening for speech"""
        self.is_listening = False
        self.start_button.config(text="Start Talking", bg="#4CAF50")
        self.status_label.config(text="Ready to talk", fg="blue")
    
    def listen_continuously(self):
        """Continuously listen for speech input"""
        while self.is_listening:
            try:
                with self.microphone as source:
                    audio = self.recognizer.listen(source, timeout=1, phrase_time_limit=8)
                
                threading.Thread(target=self.process_audio, args=(audio,)).start()
                
            except sr.WaitTimeoutError:
                pass
            except Exception as e:
                self.text_queue.put(("system", f"Listening error: {str(e)}"))
                break
    
    def process_audio(self, audio):
        """Process the recorded audio"""
        try:
            self.text_queue.put(("status", "Processing speech..."))
            
            # Recognize speech
            my_lang_code = self.languages[self.my_lang_var.get()]
            text = self.recognizer.recognize_google(audio, language=my_lang_code)
            
            if text.strip():
                # Translate to client's language
                client_lang_code = self.languages[self.client_lang_var.get()]
                translated = self.translator.translate(text, 
                                                     src=my_lang_code, 
                                                     dest=client_lang_code)
                
                # Display and send message
                self.text_queue.put(("sent", {"original": text, "translated": translated.text}))
                
                # Send to web clients
                if self.connected_clients:
                    message = {
                        'type': 'translation',
                        'original': text,
                        'translated': translated.text,
                        'timestamp': datetime.now().isoformat()
                    }
                    
                    self.send_to_clients_sync(message)
                
                self.text_queue.put(("status", "Message sent to clients!"))
            
        except sr.UnknownValueError:
            self.text_queue.put(("status", "Could not understand audio"))
        except sr.RequestError as e:
            self.text_queue.put(("system", f"Speech recognition error: {str(e)}"))
        except Exception as e:
            self.text_queue.put(("system", f"Translation error: {str(e)}"))
    
    def speak_text(self, text):
        """Convert text to speech"""
        if self.auto_speak_var.get():
            try:
                threading.Thread(target=lambda: self.tts_engine.say(text) or self.tts_engine.runAndWait(), 
                               daemon=True).start()
            except Exception as e:
                print(f"TTS error: {e}")
    
    def check_queues(self):
        """Check for updates from background threads"""
        # Check text queue
        try:
            while True:
                msg_type, data = self.text_queue.get_nowait()
                
                if msg_type == "sent":
                    timestamp = datetime.now().strftime("%H:%M:%S")
                    self.add_chat_message(f"[{timestamp}] You", data["original"], 
                                        f"→ {data['translated']}", "me")
                
                elif msg_type == "received":
                    timestamp = datetime.now().strftime("%H:%M:%S")
                    self.add_chat_message(f"[{timestamp}] Client", data["original"], 
                                        f"→ {data['translated']}", "client")
                    
                    # Speak the translation
                    self.speak_text(data["translated"])
                
                elif msg_type == "status":
                    self.status_label.config(text=data, fg="blue")
                elif msg_type == "system":
                    self.add_system_message(data)
                    
        except queue.Empty:
            pass
        
        # Check server queue
        try:
            while True:
                msg_type, data = self.server_queue.get_nowait()
                
                if msg_type == "started":
                    port = data["port"]
                    ip = data["ip"]
                    ws_port = data["ws_port"]
                    self.server_status.config(text=f"Server running on port {port} (WS: {ws_port})", fg="green")
                    self.url_label.config(text=f"Share this URL: http://{ip}:{port} (Click to copy)")
                    self.start_server_button.config(state=tk.DISABLED)
                    self.stop_server_button.config(state=tk.NORMAL)
                    self.open_browser_button.config(state=tk.NORMAL)
                    self.start_button.config(state=tk.NORMAL)
                    self.status_label.config(text="Server running - waiting for clients", fg="blue")
                
                elif msg_type == "stopped":
                    self.server_status.config(text="Server stopped", fg="red")
                    self.url_label.config(text="")
                    self.start_server_button.config(state=tk.NORMAL)
                    self.stop_server_button.config(state=tk.DISABLED)
                    self.open_browser_button.config(state=tk.DISABLED)
                    self.start_button.config(state=tk.DISABLED)
                    self.client_count_label.config(text="Connected clients: 0")
                    self.status_label.config(text="Start server to begin", fg="blue")
                
                elif msg_type == "error":
                    self.add_system_message(f"Server error: {data}")
                    self.stop_server()
                
                elif msg_type == "client_connected":
                    self.client_count_label.config(text=f"Connected clients: {data}")
                    self.status_label.config(text=f"Client connected! ({data} total)", fg="green")
                
                elif msg_type == "client_disconnected":
                    self.client_count_label.config(text=f"Connected clients: {data}")
                    if data == 0:
                        self.status_label.config(text="All clients disconnected", fg="blue")
                    
        except queue.Empty:
            pass
        
        # Schedule next check
        self.root.after(100, self.check_queues)
    
    def add_chat_message(self, sender, original, translation, tag):
        """Add a message to the chat display"""
        self.chat_display.config(state=tk.NORMAL)
        
        # Add sender and original text
        self.chat_display.insert(tk.END, f"{sender}: ", tag)
        self.chat_display.insert(tk.END, f"{original}\n")
        
        # Add translation
        self.chat_display.insert(tk.END, f"    {translation}\n\n", "translation")
        
        self.chat_display.see(tk.END)
        self.chat_display.config(state=tk.DISABLED)
    
    def add_system_message(self, message):
        """Add a system message to the chat"""
        self.chat_display.config(state=tk.NORMAL)
        self.chat_display.insert(tk.END, f"System: {message}\n\n", "system")
        self.chat_display.see(tk.END)
        self.chat_display.config(state=tk.DISABLED)
    
    def clear_text(self):
        """Clear the chat display"""
        self.chat_display.config(state=tk.NORMAL)
        self.chat_display.delete(1.0, tk.END)
        self.chat_display.config(state=tk.DISABLED)
        self.status_label.config(text="Chat cleared", fg="blue")

def main():
    # Check for required libraries
    required_libs = ['speech_recognition', 'googletrans', 'pyttsx3', 'websockets']
    missing_libs = []
    
    for lib in required_libs:
        try:
            __import__(lib)
        except ImportError:
            missing_libs.append(lib)
    
    if missing_libs:
        print(f"Missing required libraries: {', '.join(missing_libs)}")
        print("\nPlease install required libraries:")
        print("pip install SpeechRecognition googletrans==3.1.0a0 pyttsx3 pyaudio websockets")
        return
    
    root = tk.Tk()
    app = WebVoiceTranslatorServer(root)
    
    # Handle window closing
    def on_closing():
        app.stop_server()
        root.destroy()
    
    root.protocol("WM_DELETE_WINDOW", on_closing)
    
    try:
        root.mainloop()
    except KeyboardInterrupt:
        print("\nApplication closed by user")

if __name__ == "__main__":
    main()