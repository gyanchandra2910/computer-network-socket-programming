# Gyan Chandra
# CS23I1053

import socket
import threading
import time
from datetime import datetime

class Server:
    def __init__(self, host='127.0.0.1', port=57000):
        self.host = host
        self.port = port
        self.global_string = ""
        self.string_lock = threading.Lock()
        self.active_connections = 0
        self.connection_lock = threading.Lock()
        
    def handle_client(self, client_socket, client_address):
        """Handle communication with a single client"""
        print(f"\n{'='*60}")
        print(f"[{datetime.now().strftime('%H:%M:%S')}] NEW CLIENT CONNECTION")
        print(f"Client Socket Address: {client_address}")
        print(f"Server Socket Address: {self.host}:{self.port}")
        
        # Increment active connections count
        with self.connection_lock:
            self.active_connections += 1
            print(f"Active connections: {self.active_connections}")
        print(f"{'='*60}")
        
        try:
            while True:
                # Receive data from client
                data = client_socket.recv(1024).decode('utf-8').strip()
                
                if not data:
                    break
                
                print(f"\n[{datetime.now().strftime('%H:%M:%S')}] DATA RECEIVED")
                print(f"From Client: {client_address}")
                print(f"Data Received: '{data}'")
                
                # Check if client wants to exit
                if data.lower() == 'exit':
                    print(f"Exit command received from {client_address}")
                    break
                
                # Process the word with thread-safe access to global string
                with self.string_lock:
                    initial_string = self.global_string
                    print(f"Initial Global String: '{initial_string}'")
                    
                    if data in self.global_string.split(', ') if self.global_string else []:
                        action = "NO UPDATION"
                        print(f"Action Performed: {action} - Word '{data}' already exists")
                    else:
                        if self.global_string == "":
                            self.global_string = data
                        else:
                            self.global_string += f", {data}"
                        action = "UPDATION"
                        print(f"Action Performed: {action} - Added '{data}' to global string")
                    
                    final_string = self.global_string
                    print(f"Final Global String: '{final_string}'")
                    
                    # Send the current global string back to client
                    response = self.global_string
                
                client_socket.send(response.encode('utf-8'))
                print(f"Data Sent to Client: '{response}'")
                print(f"{'-'*40}")
                
        except Exception as e:
            print(f"Error handling client {client_address}: {e}")
        
        finally:
            # Decrement active connections count
            with self.connection_lock:
                self.active_connections -= 1
                print(f"\n[{datetime.now().strftime('%H:%M:%S')}] CLIENT DISCONNECTED")
                print(f"Client {client_address} disconnected")
                print(f"Active connections: {self.active_connections}")
            
            client_socket.close()
    
    def start_server(self):
        """Start the server and listen for clients"""
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        
        try:
            server_socket.bind((self.host, self.port))
            server_socket.listen(5)
            print(f"\n{'='*60}")
            print(f"SERVER STARTED")
            print(f"Server Socket Address: {self.host}:{self.port}")
            print(f"Waiting for clients to connect...")
            print(f"{'='*60}")
            
            while True:
                client_socket, client_address = server_socket.accept()
                
                # Create a new thread for each client
                client_thread = threading.Thread(
                    target=self.handle_client,
                    args=(client_socket, client_address)
                )
                client_thread.daemon = True
                client_thread.start()
                
        except KeyboardInterrupt:
            print("\nServer shutting down...")
        except Exception as e:
            print(f"Server error: {e}")
        finally:
            server_socket.close()

if __name__ == "__main__":
    server = Server()
    server.start_server()