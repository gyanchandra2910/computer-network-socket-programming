# Name: Gyan Chandra
# Roll No: CS23I1053
import socket
import threading
import datetime
SERVER_IP = "172.17.219.4"   
PORT = 5001
LOG_FILE = "local_log.txt"
clients = {}  
lock = threading.Lock()
def log_event(message: str):
    timestamp = datetime.datetime.now().strftime("[%Y-%m-%d %H:%M:%S]")
    with open(LOG_FILE, "a") as f:
        f.write(f"{timestamp} : {message}\n")
def broadcast_message(sender_sock, message):
    with lock:
        for sock, info in clients.items():
            if sock != sender_sock:
                try:
                    sock.sendall(message.encode())
                except:
                    pass
def handle_client(sock, addr):
    try:
        while True:
            sock.sendall("Enter username: ".encode())
            username = sock.recv(1024).decode().strip()
            if not username:
                continue
            with lock:
                if username in [info["username"] for info in clients.values()]:
                    sock.sendall("Username taken. Try again.\n".encode())
                    log_event(f"{addr[0]}:{addr[1]}, AttemptedUsername: {username}, Status: Rejected (Username already in use)")
                else:
                    clients[sock] = {"username": username, "addr": addr, "join_time": datetime.datetime.now()}
                    sock.sendall(f"Username '{username}' accepted.\n".encode())
                    log_event(f"{addr[0]}:{addr[1]}, Username: {username}, Activity: joined")
                    break
        print_active_users()
        while True:
            data = sock.recv(4096)
            if not data:
                break
            msg = data.decode().strip()
            uname = clients[sock]["username"]
            if msg == "/users":
                with lock:
                    userlist = "\n".join(info["username"] for info in clients.values())
                sock.sendall(userlist.encode())
            elif msg.startswith("<broadcast>:"):
                text = msg.split(":", 1)[1]
                broadcast_message(sock, f"From {uname}: {text}")
                log_event(f"From: {uname} ({addr[0]}:{addr[1]}), To: BROADCAST, Size: {len(text)}Bytes, Status: Sent")
            elif ":" in msg: 
                target, text = msg.split(":", 1)
                target = target.strip()
                sent = False
                with lock:
                    for tsock, info in clients.items():
                        if info["username"] == target:
                            try:
                                tsock.sendall(f"From {uname}: {text}".encode())
                                log_event(f"From: {uname} ({addr[0]}:{addr[1]}), To: {target} ({info['addr'][0]}:{info['addr'][1]}), Size: {len(text)}Bytes, Status: Sent")
                                sent = True
                            except:
                                pass
                            break
                if not sent:
                    sock.sendall("User Not Online".encode())
                    log_event(f"From: {uname} ({addr[0]}:{addr[1]}), To: {target}, Size: {len(text)}Bytes, Status: Failed (User Not Online)")
            elif msg == "/exit":
                break
            else:
                sock.sendall("Invalid command.\n".encode())
    except Exception as e:
        pass
    finally:
        with lock:
            if sock in clients:
                uname = clients[sock]["username"]
                join_time = clients[sock]["join_time"]
                leave_time = datetime.datetime.now()
                session = leave_time - join_time
                log_event(f"{addr[0]}:{addr[1]}, Username: {uname}, Activity: left, session_duration: [{str(session)}]")
                del clients[sock]
        print_active_users()
        sock.close()
def print_active_users():
    with lock:
        print("\nActive user count:", len(clients))
        print("Active users (addr:port : username):")
        for sock, info in clients.items():
            print(f"{info['addr'][0]}:{info['addr'][1]} : {info['username']}")
        print("-" * 50)
def main():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((SERVER_IP, PORT))
        s.listen()
        print(f"Server starting at {SERVER_IP}:{PORT}")
        print("Log file:", LOG_FILE)
        print("Server ready. Waiting for clients...")
        while True:
            sock, addr = s.accept()
            threading.Thread(target=handle_client, args=(sock, addr), daemon=True).start()
if __name__ == "__main__":
    main()