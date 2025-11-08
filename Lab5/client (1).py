# Client.py
# Name: Gyan Chandra
# Roll No: CS23I1053
import socket
import threading
import sys
SERVER_IP = "172.17.219.4"   
PORT = 5001
def receiver(sock):
    try:
        while True:
            data = sock.recv(4096)
            if not data:
                print("Server closed connection.")
                break
            print(data.decode().rstrip())
    except:
        pass
    finally:
        sock.close()
        sys.exit(0)
def show_menu():
    print("\n==== Chat Client Functionalities ====")
    print("1) /users                -> List all active users")
    print("2) <username>:<message>  -> Send private message to user")
    print("3) <broadcast>:<message> -> Send message to all users (except you)")
    print("4) /exit                 -> Disconnect from server")
def main():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect((SERVER_IP, PORT))
    print("My socket address:", sock.getsockname())
    print("Server socket address:", sock.getpeername())
    threading.Thread(target=receiver, args=(sock,), daemon=True).start()
    try:
        while True:
            msg = input()
            sock.sendall(msg.encode())
            if msg.strip().startswith("Username '") or msg.strip().startswith("Username taken"):
                pass
            if msg.strip().startswith("/"): 
                pass
            if "accepted" in msg or "accepted" in msg.lower():
                show_menu()

            if msg.strip() == "/exit":
                break
    except KeyboardInterrupt:
        sock.sendall("/exit".encode())
    finally:
        sock.close()

show_menu()
if __name__ == "__main__":
    main()