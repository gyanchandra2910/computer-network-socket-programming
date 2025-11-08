# Name: Gyan Chandra
# Roll No: CS23I1053

import socket
import threading
import os
from datetime import datetime

SERVER_IP = "172.17.219.4"   # Your LAN IP
SERVER_PORT = 5000

# Track active connections
active_connections = 0
lock = threading.Lock()
user_counter = 1

# Map client IP -> username (persistent)
user_map = {}

LOG_FILE = "local_server_log.txt"  # For local testing

def log_event(server_addr, client_addr, username, filename, action, filesize=None):
    """Write a file transfer event to server_log.txt"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = (f"[{timestamp}] ServerSocket: {server_addr[0]}:{server_addr[1]}, "
             f"ClientSocket: {client_addr[0]}:{client_addr[1]}, "
             f"Username: {username}, File: {filename}, "
             f"Action: {action}")
    if filesize is not None:
        entry += f", Size: {filesize} bytes"

    with open(LOG_FILE, "a") as log:
        log.write(entry + "\n")

    print(entry)  # also print to console

def handle_client(conn, addr):
    global active_connections, user_counter

    # Assign username based on IP persistence
    client_ip = addr[0]
    with lock:
        if client_ip not in user_map:
            user_map[client_ip] = f"user{user_counter}"
            user_counter += 1
        username = user_map[client_ip]
        active_connections += 1

    print(f"\n[+] Connection from {addr}, assigned username: {username}")
    print(f"[i] Server socket address: {conn.getsockname()}")
    print(f"[i] Client socket address: {addr}")
    print(f"[i] Active connections: {active_connections}")

    # Send username immediately
    conn.send(username.encode())

    try:
        while True:
            # Receive filename
            filename = conn.recv(1024).decode()
            if not filename:
                break
            print(f"[*] {username} requested file upload: {filename}")

            # Create server filename with username prefix
            server_filename = f"{username}_{filename}"
            
            # Check if file exists on server
            if os.path.exists(server_filename):
                response = "File already exists"
                conn.send(response.encode())
                print(f"[!] Server response to {username}: {response} (Rejected)")

                # Log rejected upload
                log_event(conn.getsockname(), addr, username, server_filename, "Rejected")
                continue
            else:
                response = "READY"
                conn.send(response.encode())
                print(f"[*] Server response to {username}: {response} (Accepted)")

            # Receive file
            filesize = 0
            with open(server_filename, "wb") as f:
                while True:
                    data = conn.recv(1024)
                    if data == b"EOF":
                        break
                    filesize += len(data)
                    f.write(data)

            # Send confirmation
            confirmation = f"Upload Complete for {server_filename}"
            conn.send(confirmation.encode())
            print(f"[✓] Confirmation sent to {username}: {confirmation}")
            print(f"[✓] File saved as: {server_filename} ({filesize} bytes)")

            # Log accepted upload
            log_event(conn.getsockname(), addr, username, server_filename, "Accepted", filesize)
            break

    except Exception as e:
        print(f"[!] Error handling {username}: {e}")

    finally:
        conn.close()
        with lock:
            active_connections -= 1
        print(f"[-] Connection with {username} ({addr}) closed.")
        print(f"[i] Active connections: {active_connections}")

def start_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind((SERVER_IP, SERVER_PORT))
    server.listen(5)

    print(f"[✓] Server started at {SERVER_IP}:{SERVER_PORT}")
    print("[*] Waiting for connections...")

    while True:
        conn, addr = server.accept()
        thread = threading.Thread(target=handle_client, args=(conn, addr))
        thread.start()

if __name__ == "__main__":
    start_server()
