import socket

# Name: Gyan Chandra
# Roll No: CS23I1053

def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip


def server_program():
    HOST = get_local_ip()
    PORT = 12345  # Port above 1024
    IP_ADDR = socket.gethostbyname(HOST)

    server_socket = socket.socket()
    server_socket.bind((HOST, PORT))  
    print(f"[+] Server Started\nHost Name: {HOST}, IP Address: {IP_ADDR}, Port: {PORT}")

    server_socket.listen(1) 
    conn, address = server_socket.accept() 
    print(f"[+] Connection from client: {address}")

    while True:
        data = conn.recv(1024).decode()
        if not data:
            break
        print(f"[>] Received from client {address}: {data}")
        result = data.lower()
        print(f"[<] Converted to lowercase: {result}")
        conn.send(result.encode())

    conn.close()

if __name__ == "__main__":
    server_program()

