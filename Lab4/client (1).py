# Name: Gyan Chandra
# Roll No: CS23I1053

import socket
import time
import os
import sys

SERVER_IP = "172.17.219.4"
SERVER_PORT = 5000

def send_file():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.connect((SERVER_IP, SERVER_PORT))

    # Receive username first
    username = s.recv(1024).decode()
    print(f"[+] Connected as: {username}")

    # Show server & client socket details
    print(f"[i] Server address: {s.getpeername()}")
    print(f"[i] Client address: {s.getsockname()}")

    while True:
        # Ask for filename *after connection*
        filename = input("Enter file name to upload: ").strip()

        if not os.path.exists(filename):
            print(f"[!] File '{filename}' not found. Try again.")
            continue

        s.send(filename.encode())
        response = s.recv(1024).decode()

        if response == "File already exists":
            print(f"[!] Server rejected upload: File '{filename}' already exists on server")
            choice = input("Retry with another file? (y/n): ").strip().lower()
            if choice == 'y':
                continue
            else:
                break

        elif response == "READY":
            filesize = os.path.getsize(filename)
            sent_bytes = 0

            print(f"[*] Uploading '{filename}' ({filesize} bytes) ...")

            with open(filename, "rb") as f:
                chunk = f.read(1024)
                while chunk:
                    s.send(chunk)
                    sent_bytes += len(chunk)

                    # Progress bar
                    progress = int((sent_bytes / filesize) * 50)
                    sys.stdout.write(
                        "\r[{}{}] {:.2f}%".format(
                            "#" * progress,
                            "." * (50 - progress),
                            (sent_bytes / filesize) * 100,
                        )
                    )
                    sys.stdout.flush()

                    time.sleep(0.01)
                    chunk = f.read(1024)

            s.send(b"EOF")
            print("\n[✓] Upload complete!")

            confirmation = s.recv(1024).decode()
            print(f"[✓] Server confirmation: {confirmation}")
            break

    s.close()

if __name__ == "__main__":
    send_file()

