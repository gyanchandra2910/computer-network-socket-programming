import socket

# Name: Gyan Chandra
# Roll No: CS23I1053
# Client Program to send text for lowercase conversion


def client_program():
    HOST = "172.16.13.122"  # Sharad's IP address
    PORT = 55849            # Sharad's port

    client_socket = socket.socket()
    client_socket.connect((HOST, PORT))

    print(f"[+] Connected to Server at {HOST}:{PORT}")
    message = input("-> ") #Taking input 

    while message.lower().strip() != 'bye':
        client_socket.send(message.encode())  # sending message
        data = client_socket.recv(1024).decode()  # receiving response

        client_ip, client_port = client_socket.getsockname()
        print(f"[>] Sent to server: {message}")
        print(f"[<] Received from server: {data}")
        print(f"[i] Client Socket Address: {client_ip}:{client_port}")

        message = input("-> ")  # again take input

    client_socket.close()

if __name__ == "__main__":
    client_program()

