# client.py
# Name: Gyan Chandra
# Roll: CS23I1053
# client.py 

import socket
import threading
import struct
import json
import os
import time
import sys

# ===== CONFIG =====
SERVER_IP = '172.17.219.4'   # Change to actual network IP
SERVER_PORT = 9008
BUFFER_SIZE = 4096
CHUNK_SIZE = 8192  # For progress bar updates
# ==================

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

def recv_with_progress(sock, total_size, description="Receiving"):
    """Receive data with single-line progress bar in white/light color"""
    data = b''
    received = 0
    last_percentage = -1
    
    # Start with empty progress bar
    print(f"\n📥 {description} ({total_size} bytes)")
    
    while received < total_size:
        chunk_size = min(CHUNK_SIZE, total_size - received)
        chunk = sock.recv(chunk_size)
        if not chunk:
            break
        
        data += chunk
        received += len(chunk)
        
        # Update progress only when percentage changes
        percentage = int((received / total_size) * 100)
        if percentage != last_percentage:
            # Create progress bar with light blocks
            progress_blocks = int(percentage / 2)  # 50 chars = 100%
            bar = '░' * progress_blocks + '▒' * (50 - progress_blocks)
            
            # Single line update with carriage return
            print(f"\r    {percentage:3d}% [{bar}] {received:,}/{total_size:,} bytes", end='')
            sys.stdout.flush()
            last_percentage = percentage
    
    # Final status
    if received == total_size:
        print(f"\n    ✅ {description} complete!")
        return data
    else:
        print(f"\n    ❌ {description} failed!")
        return None

def send_with_progress(sock, data, description="Sending"):
    """Send data with single-line progress bar in white/light color"""
    total_size = len(data)
    sent = 0
    last_percentage = -1
    
    print(f"\n📤 {description} ({total_size} bytes)")
    
    while sent < total_size:
        chunk_size = min(CHUNK_SIZE, total_size - sent)
        chunk = data[sent:sent + chunk_size]
        
        try:
            sock.sendall(chunk)
            sent += chunk_size
            
            # Update progress only when percentage changes
            percentage = int((sent / total_size) * 100)
            if percentage != last_percentage:
                # Create progress bar with light blocks
                progress_blocks = int(percentage / 2)  # 50 chars = 100%
                bar = '░' * progress_blocks + '▒' * (50 - progress_blocks)
                
                # Single line update with carriage return
                print(f"\r    {percentage:3d}% [{bar}] {sent:,}/{total_size:,} bytes", end='')
                sys.stdout.flush()
                last_percentage = percentage
                
        except Exception as e:
            print(f"\n    ❌ Error sending data: {e}")
            return False
    
    print(f"\n    ✅ {description} complete!")
    return True

class FileClient:
    def __init__(self):
        self.socket = None
        self.username = None
        self.running = True
        self.pending_send = None  # For coordinating file sends
        
    def connect(self, server_ip, server_port):
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((server_ip, server_port))
            
            # Show connection info
            local_addr = self.socket.getsockname()
            print(f"Connected from {local_addr[0]}:{local_addr[1]} to {server_ip}:{server_port}")
            
            # Do username handshake
            if not self.do_handshake():
                return False
            
            # Start listener thread
            listener_thread = threading.Thread(target=self.listen_for_messages, daemon=True)
            listener_thread.start()
            
            return True
        
        except Exception as e:
            print(f"Connection failed: {e}")
            return False
    
    def do_handshake(self):
        while True:
            # Wait for server to request username
            msg = recv_json(self.socket)
            if not msg:
                print("Server disconnected during handshake")
                return False
            
            if msg.get('action') == 'request_username':
                # Get username from user
                username = input("Enter username: ").strip()
                if not username:
                    continue
                
                # Send username to server
                send_json(self.socket, {'action': 'username', 'username': username})
                
                # Wait for response
                response = recv_json(self.socket)
                if not response:
                    print("No response from server")
                    return False
                
                if response.get('action') == 'username_response':
                    if response.get('status') == 'accepted':
                        self.username = username
                        print(f"Username '{username}' accepted!")
                        return True
                    else:
                        print("Username rejected, try another")
    
    def listen_for_messages(self):
        while self.running:
            try:
                msg = recv_json(self.socket)
                if not msg:
                    if self.running:
                        print("\nServer disconnected")
                        self.running = False
                    break
                
                action = msg.get('action')
                
                if action == 'user_list':
                    users = msg.get('users', [])
                    print(f"\nActive users: {', '.join(users)}")
                
                elif action == 'incoming_file':
                    self.handle_incoming_file(msg)
                
                elif action == 'send_response':
                    if msg.get('status') == 'ready':
                        print("\nServer ready to receive file")
                        # Send the pending file
                        if self.pending_send:
                            self.send_file_data()
                    elif msg.get('status') == 'failed':
                        print(f"\n❌ Send failed: {msg.get('reason')}")
                        self.pending_send = None
                
                elif action == 'send_complete':
                    print("\n✅ File sent successfully!")
                    self.pending_send = None
            
            except Exception as e:
                if self.running:
                    print(f"Listener error: {e}")
                break
    
    def handle_incoming_file(self, msg):
        sender = msg.get('sender')
        filename = msg.get('filename')
        filesize = msg.get('filesize')
        
        print(f"\n📨 Incoming file from {sender}: {filename} ({filesize:,} bytes)")
        
        # Receive file data with progress bar
        file_data = recv_with_progress(self.socket, filesize, f"file '{filename}' from {sender}")
        
        if file_data and len(file_data) == filesize:
            # Save file
            os.makedirs('received_files', exist_ok=True)
            save_path = os.path.join('received_files', f"recv_{filename}")
            
            # Avoid overwriting
            counter = 1
            while os.path.exists(save_path):
                name, ext = os.path.splitext(f"recv_{filename}")
                save_path = os.path.join('received_files', f"{name}_{counter}{ext}")
                counter += 1
            
            with open(save_path, 'wb') as f:
                f.write(file_data)
            
            print(f"    💾 Saved as: {save_path}")
        else:
            print("    ❌ Failed to receive complete file")
        
        # Show prompt again
        print(f"\n[{self.username}] > ", end='')
        sys.stdout.flush()
    
    def run(self):
        print("\n" + "="*60)
        print("📋 AVAILABLE COMMANDS:")
        print("="*60)
        print("  /users                    - Show active users")
        print("  send <user>:<filepath>    - Send file to specific user")
        print("  send all:<filepath>       - Send file to all users") 
        print("  /exit                     - Disconnect from server")
        print("="*60)
        
        
        while self.running:
            try:
                command = input(f"[{self.username}] > ").strip()
                
                if not command:
                    continue
                
                if command == '/users':
                    send_json(self.socket, {'action': 'list_users'})
                
                elif command == '/exit':
                    send_json(self.socket, {'action': 'disconnect'})
                    self.running = False
                    break
                
                elif command.startswith('send '):
                    self.handle_send_command(command[5:])
                
                else:
                    print("❌ Unknown command")
            
            except KeyboardInterrupt:
                print("\nDisconnecting...")
                self.running = False
                break
            except Exception as e:
                print(f"Command error: {e}")
    
    def handle_send_command(self, args):
        if ':' not in args:
            print("❌ Usage: send <user|all>:<filepath>")
            return
        
        target, filepath = args.split(':', 1)
        target = target.strip()
        filepath = filepath.strip()
        
        if not os.path.isfile(filepath):
            print(f"❌ File not found: {filepath}")
            return
        
        filename = os.path.basename(filepath)
        filesize = os.path.getsize(filepath)
        
        print(f"📋 Preparing to send {filename} ({filesize:,} bytes) to {target}...")
        
        # Read file data
        try:
            with open(filepath, 'rb') as f:
                file_data = f.read()
            self.pending_send = (file_data, filename, target)
        except Exception as e:
            print(f"❌ Error reading file: {e}")
            return
        
        # Send file metadata to server
        send_json(self.socket, {
            'action': 'send_file',
            'target': target,
            'filename': filename,
            'filesize': filesize
        })
    
    def send_file_data(self):
        if not self.pending_send:
            return
        
        file_data, filename, target = self.pending_send
        
        # Send file with progress bar
        success = send_with_progress(self.socket, file_data, f"file '{filename}' to {target}")
        
        if not success:
            print(f"❌ Failed to send {filename}")
            self.pending_send = None
    
    def close(self):
        self.running = False
        if self.socket:
            self.socket.close()

def main():
    client = FileClient()
    
    print("🌐 File Transfer Client")
    print(f"🔗 Connecting to server at {SERVER_IP}:{SERVER_PORT}")
    
    if client.connect(SERVER_IP, SERVER_PORT):
        try:
            client.run()
        except KeyboardInterrupt:
            print("\n👋 Shutting down...")
        finally:
            client.close()
    else:
        print("❌ Failed to connect to server")

if __name__ == '__main__':
    main()
