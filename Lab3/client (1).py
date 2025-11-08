# Gyan Chandra
# CS23I1053

import socket
import sys
from datetime import datetime

class Client:
    def __init__(self, host='127.0.0.1', port=57000):
        self.host = host
        self.port = port
        
    def connect_to_server(self):
        """Connect to the server and handle communication"""
        try:
            # Create socket and connect to server
            client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            client_socket.connect((self.host, self.port))
            
            # Get client's own socket address
            client_address = client_socket.getsockname()
            
            print(f"\n{'='*60}")
            print(f"CLIENT CONNECTED TO SERVER")
            print(f"Server Socket Address: {self.host}:{self.port}")
            print(f"Client Socket Address: {client_address}")
            print("Enter words to send to server (type 'exit' to quit):")
            
            while True:
                # Get input from user
                word = input("\nEnter word: ").strip()
                
                if not word:
                    print("Please enter a valid word")
                    continue
                
                print(f"\n[{datetime.now().strftime('%H:%M:%S')}] SENDING DATA")
                print(f"Data Sent: '{word}'")
                print(f"To Server: {self.host}:{self.port}")
                
                # Send word to server
                client_socket.send(word.encode('utf-8'))
                
                # Check if user wants to exit
                if word.lower() == 'exit':
                    print("Disconnecting from server...")
                    break
                
                # Receive response from server
                response = client_socket.recv(1024).decode('utf-8')
                print(f"Data Received: '{response}'")
                print(f"From Server: {self.host}:{self.port}")
                print(f"{'-'*40}")
                
        except ConnectionRefusedError:
            print("Error: Could not connect to server. Make sure the server is running.")
        except Exception as e:
            print(f"Client error: {e}")
        finally:
            try:
                client_socket.close()
                print(f"\n[{datetime.now().strftime('%H:%M:%S')}] CONNECTION CLOSED")
            except:
                pass

if __name__ == "__main__":
    client = Client()
    client.connect_to_server()