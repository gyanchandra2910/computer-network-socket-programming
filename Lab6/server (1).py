# server.py
# Name: Gyan Chandra
# Roll: CS23I1053

import socket
import threading
import json
import struct
import os
import time
import sys
from datetime import datetime

# ===== CONFIG =====
SERVER_IP = '172.17.219.4'   # Change to your actual network IP
SERVER_PORT = 9008
LOG_FILE = 'log.txt'
BUFFER_SIZE = 4096
CHUNK_SIZE = 8192  # For file transfer
# ==================

clients_lock = threading.Lock()
clients = {}  # socket -> (addr, username, connect_time)
usernames = {}  # username -> socket

def log_entry(entry):
    ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    line = f"[{ts}] : {entry}\n"
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(line)
    print(line, end='')

def send_json(sock, obj):
    try:
        data = json.dumps(obj).encode('utf-8')
        length = struct.pack('!I', len(data))
        sock.sendall(length + data)
        return True
    except:
        return False

def recv_json(sock):
    try:
        # Receive 4-byte length header
        raw_len = recv_all(sock, 4)
        if not raw_len:
            return None
        msg_len = struct.unpack('!I', raw_len)[0]
        
        # Receive the actual message
        raw_data = recv_all(sock, msg_len)
        if not raw_data:
            return None
            
        return json.loads(raw_data.decode('utf-8'))
    except:
        return None

def recv_all(sock, n):
    data = b''
    while len(data) < n:
        packet = sock.recv(min(n - len(data), BUFFER_SIZE))
        if not packet:
            return None
        data += packet
    return data

def recv_file_data(sock, total_size):
    """Server-side receive without progress bar - simple status only"""
    data = b''
    received = 0
    
    print(f"📥 Receiving file data ({total_size} bytes)...")
    
    while received < total_size:
        chunk_size = min(CHUNK_SIZE, total_size - received)
        chunk = sock.recv(chunk_size)
        if not chunk:
            break
        
        data += chunk
        received += len(chunk)
    
    if received == total_size:
        print("✅ File data received successfully")
        return data
    else:
        print("❌ File data reception failed")
        return None

def broadcast_user_list():
    with clients_lock:
        active_users = list(usernames.keys())
        for client_sock in list(clients.keys()):
            try:
                send_json(client_sock, {'action': 'user_list', 'users': active_users})
            except:
                pass

def print_active_clients():
    with clients_lock:
        count = len(clients)
        print(f'\n{"="*60}')
        print(f'👥 ACTIVE CLIENTS: {count}')
        print("="*60)
        if count > 0:
            for sock, (addr, username, connect_time) in clients.items():
                duration = time.time() - connect_time
                duration_str = time.strftime('%H:%M:%S', time.gmtime(duration))
                print(f"   🔗 {addr[0]}:{addr[1]} -> {username} (connected for {duration_str})")
        else:
            print("   No active clients")
        print("="*60 + "\n")

def handle_client(conn, addr):
    username = None
    
    try:
        print(f"🔌 New client connected: {addr[0]}:{addr[1]}")
        
        # Username handshake
        while True:
            # Ask for username
            if not send_json(conn, {'action': 'request_username'}):
                print(f"❌ Failed to request username from {addr[0]}:{addr[1]}")
                return
            
            # Wait for response
            msg = recv_json(conn)
            if not msg:
                print(f"❌ No response from {addr[0]}:{addr[1]}")
                return
            
            if msg.get('action') == 'username':
                requested_username = msg.get('username', '').strip()
                
                with clients_lock:
                    if requested_username in usernames:
                        # Username taken
                        send_json(conn, {'action': 'username_response', 'status': 'rejected'})
                        log_entry(f"{addr[0]}:{addr[1]}, AttemptedUsername: {requested_username}, Status: Rejected (Username already in use)")
                        print(f"❌ Username '{requested_username}' rejected for {addr[0]}:{addr[1]} (already in use)")
                    else:
                        # Username accepted
                        connect_time = time.time()
                        username = requested_username
                        clients[conn] = (addr, username, connect_time)
                        usernames[username] = conn
                        
                        send_json(conn, {'action': 'username_response', 'status': 'accepted'})
                        log_entry(f"{addr[0]}:{addr[1]}, Username: {username}, Activity: joined")
                        print(f"✅ Username '{username}' accepted for {addr[0]}:{addr[1]}")
                        break
        
        print_active_clients()
        broadcast_user_list()
        
        # Main command loop
        while True:
            msg = recv_json(conn)
            if not msg:
                break
            
            action = msg.get('action')
            
            if action == 'list_users':
                with clients_lock:
                    user_list = list(usernames.keys())
                send_json(conn, {'action': 'user_list', 'users': user_list})
                print(f"📋 Sent user list to {username}: {user_list}")
            
            elif action == 'send_file':
                handle_file_send(conn, msg)
            
            elif action == 'disconnect':
                print(f"👋 {username} requested disconnect")
                break
    
    except Exception as e:
        print(f"❌ Error handling client {addr[0]}:{addr[1]}: {e}")
    
    finally:
        # Cleanup
        with clients_lock:
            if conn in clients:
                addr, username, connect_time = clients[conn]
                del clients[conn]
                if username in usernames:
                    del usernames[username]
                
                duration = time.time() - connect_time
                duration_str = time.strftime('%H:%M:%S', time.gmtime(duration))
                log_entry(f"{addr[0]}:{addr[1]}, Username: {username}, Activity: left, session_duration: [{duration_str}]")
                print(f"🔌 {username} ({addr[0]}:{addr[1]}) disconnected after {duration_str}")
        
        print_active_clients()
        broadcast_user_list()
        conn.close()

def handle_file_send(sender_conn, msg):
    with clients_lock:
        if sender_conn not in clients:
            return
        sender_addr, sender_username, _ = clients[sender_conn]
    
    target = msg.get('target')
    filename = msg.get('filename')
    filesize = msg.get('filesize')
    filetype = os.path.splitext(filename)[1].lstrip('.')
    
    start_time = datetime.now()
    
    print(f"📤 {sender_username} wants to send '{filename}' ({filesize} bytes) to '{target}'")
    
    # Determine recipients
    recipients = []
    with clients_lock:
        if target == 'all':
            recipients = [(u, s) for u, s in usernames.items() if u != sender_username]
            print(f"   📡 Broadcasting to {len(recipients)} users")
        else:
            if target in usernames:
                recipients = [(target, usernames[target])]
                print(f"   🎯 Sending to {target}")
            else:
                print(f"   ❌ Target user '{target}' not found")
    
    if not recipients:
        send_json(sender_conn, {'action': 'send_response', 'status': 'failed', 'reason': 'User Not Online'})
        log_entry(f"From: {sender_username} ({sender_addr[0]}:{sender_addr[1]}), To: {target}, Type: {filetype}, Size: {filesize} Bytes, Status: Failed (User Not Online)")
        return
    
    # Tell sender to start sending file data
    send_json(sender_conn, {'action': 'send_response', 'status': 'ready'})
    
    # Receive file data (no progress bar on server)
    file_data = recv_file_data(sender_conn, filesize)
    
    if not file_data or len(file_data) != filesize:
        log_entry(f"From: {sender_username} ({sender_addr[0]}:{sender_addr[1]}), To: {target}, Type: {filetype}, Size: {filesize} Bytes, Status: Failed (Incomplete data)")
        print(f"❌ Failed to receive complete file from {sender_username}")
        return
    
    end_time = datetime.now()
    elapsed = (end_time - start_time).total_seconds()
    elapsed_str = time.strftime('%H:%M:%S', time.gmtime(elapsed))
    
    print(f"📨 Forwarding '{filename}' to {len(recipients)} recipient(s)...")
    
    # Forward to recipients
    success_count = 0
    for recipient_name, recipient_sock in recipients:
        try:
            # Send file metadata
            send_json(recipient_sock, {
                'action': 'incoming_file',
                'sender': sender_username,
                'filename': filename,
                'filesize': filesize
            })
            
            # Send file data
            recipient_sock.sendall(file_data)
            success_count += 1
            
            # Log success
            with clients_lock:
                if recipient_sock in clients:
                    recv_addr = clients[recipient_sock][0]
                    log_entry(f"From: {sender_username} ({sender_addr[0]}:{sender_addr[1]}), To: {recipient_name} ({recv_addr[0]}:{recv_addr[1]}), Type: {filetype}, Size: {filesize} Bytes, Status: Sent, StartTime: {start_time.strftime('%Y-%m-%d %H:%M:%S')}, EndTime: {end_time.strftime('%Y-%m-%d %H:%M:%S')}, ElapsedTime: {elapsed_str}")
                    print(f"   ✅ Sent to {recipient_name}")
        
        except Exception as e:
            log_entry(f"From: {sender_username} ({sender_addr[0]}:{sender_addr[1]}), To: {recipient_name}, Type: {filetype}, Size: {filesize} Bytes, Status: Failed ({str(e)})")
            print(f"   ❌ Failed to send to {recipient_name}: {e}")
    
    # Confirm to sender
    send_json(sender_conn, {'action': 'send_complete'})
    print(f"✅ File transfer complete: {success_count}/{len(recipients)} successful")

def start_server():
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    
    try:
        server_sock.bind((SERVER_IP, SERVER_PORT))
        server_sock.listen(10)
        
        print("🌐 FILE TRANSFER SERVER")
        print("="*60)
        print(f"🚀 Server running on {SERVER_IP}:{SERVER_PORT}")
        print(f"📝 Logging to: {LOG_FILE}")
        print("="*60)
        
        log_entry(f"Server started on {SERVER_IP}:{SERVER_PORT}")
        
        print("🔍 Waiting for client connections...")
        
        while True:
            conn, addr = server_sock.accept()
            client_thread = threading.Thread(target=handle_client, args=(conn, addr), daemon=True)
            client_thread.start()
    
    except Exception as e:
        print(f"❌ Server error: {e}")
    finally:
        server_sock.close()
        print("🛑 Server stopped")

if __name__ == '__main__':
    # Create log file if it doesn't exist
    if not os.path.exists(LOG_FILE):
        with open(LOG_FILE, 'w') as f:
            f.write(f"# File Transfer Server Log - Started {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    start_server()