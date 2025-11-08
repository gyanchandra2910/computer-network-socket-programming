# Computer Network Socket Programming Labs

A collection of lab assignments demonstrating TCP socket programming, concurrency, simple application protocols, GUI clients/servers, and file transfer features in Python. Each lab contains a client and server implementation.

## Prerequisites

- Windows 10/11
- Python 3.9+ installed and in PATH (includes Tkinter)
- PowerShell (default shell)
- Optional: two machines on the same LAN for client/server tests, or run both on one machine using `127.0.0.1`

If Windows Firewall prompts appear on first run, allow access for Python on private networks.

## Folder structure

```
Lab2/   # Basic TCP echo/transform: lowercase service
Lab3/   # Concurrent TCP server building a unique-words string
Lab4/   # File upload with username assignment and collision checks
Lab5/   # Multi-user chat with private and broadcast messaging
Lab6/   # JSON-framed file transfer with progress bars and logging
Lab7/   # Tic‑Tac‑Toe (text protocol) with Tkinter GUI client and server GUI
Lab8/   # Wallet-based matchmaking Tic‑Tac‑Toe with MAC auth, JSON-line protocol, GUIs
```

Each lab folder contains a Python server file and a Python client file. Some filenames contain spaces, keep them as-is or rename consistently if you prefer. The code uses only the Python standard library; no extra packages are required.

## Quick start (general)

- Start the server in one PowerShell window
- Start the client in another
- If running across machines, edit the server IP/port constants in both files to match the server host

Example (PowerShell):

```powershell
# In server window
python "Lab3/server (1).py"

# In client window (same PC)
python "Lab3/client (1).py"
```

If you need to change addresses, search for variables like `SERVER_IP`, `HOST`, and `PORT` at the top of each file.

---

## Lab 2 — Lowercase conversion (TCP)

- Server: `Lab2/server (1).py`
  - Binds to local IP and port 12345
  - Accepts a single client and converts received text to lowercase
- Client: `Lab2/client (1).py`
  - Connects to a configurable `HOST` and `PORT`
  - Type messages; type `bye` to quit

Run:

```powershell
python "Lab2/server (1).py"
python "Lab2/client (1).py"
```

Note: Update `HOST`/`PORT` in the client to target your server.

## Lab 3 — Concurrent unique-words string (TCP)

- Server: `Lab3/server (1).py`
  - Multithreaded server keeps a process-wide comma-separated string
  - Adds new unique words, returns the current string; `exit` from client disconnects
- Client: `Lab3/client (1).py`
  - Connects to server, prompts for words, shows server response

Run:

```powershell
python "Lab3/server (1).py"
python "Lab3/client (1).py"
```

## Lab 4 — File upload with username and collision checks (TCP)

- Server: `Lab4/server (1).py`
  - Assigns a persistent username per client IP (user1, user2, ...)
  - Receives one file upload; rejects if `username_filename` already exists
  - Logs to `local_server_log.txt`
- Client: `Lab4/client (1).py`
  - Connects, shows assigned username, uploads a chosen file

Edit `SERVER_IP`/`SERVER_PORT` to your server address.

## Lab 5 — Multi-user chat (TCP)

- Server: `Lab5/server (1).py`
  - Manages users, private messages, broadcast, and logs activity to `local_log.txt`
- Client: `Lab5/client (1).py`
  - Commands:
    - `/users` — list active users
    - `<username>:<message>` — private message
    - `<broadcast>:<message>` — broadcast to all others
    - `/exit` — disconnect

Run server then multiple clients; set `SERVER_IP`/`PORT` values.

## Lab 6 — JSON framed file transfer with progress bars (TCP)

- Server: `Lab6/server (1).py`
  - JSON length-prefixed protocol
  - Tracks users and forwards files to a target user or all
  - Logs transfers (sender, target, size, times) to `log.txt`
- Client: `Lab6/client (1).py`
  - Commands:
    - `/users` — list users
    - `send user:<path>` — send file to specific user
    - `send all:<path>` — broadcast file to everyone
    - `/exit` — disconnect
  - Shows single-line ASCII progress bars for send/receive

Update `SERVER_IP`/`SERVER_PORT` in both files.

## Lab 7 — Tic‑Tac‑Toe with text protocol (TCP) + GUIs

- Server: `Lab7/server (1).py`
  - Tkinter GUI to start/stop server and view logs
  - Pairs players, enforces turns, supports chat and replay requests
- Client: `Lab7/client (1).py`
  - Tkinter GUI; prompts for username (or `RANDOM`), shows board and chat

Set `HOST`/`PORT` in both files to match. Start server GUI first, then run the client(s).

## Lab 8 — Wallet-based Tic‑Tac‑Toe with MAC authentication (TCP, JSON line)

- Server: `Lab8/s.py`
  - Tkinter GUI showing wallets and logs
  - Uses `wallets.json` (MAC -> tokens). Add wallets via GUI.
  - Clients must present a MAC hash; tokens are debited when a session starts; capacity limited by `MAX_CONCURRENT_PLAYERS`
  - Periodic `mac_check` validation; game `GAME_DURATION` enforced
- Client: `Lab8/c.py`
  - Tkinter GUI showing MAC, tokens, chat, board, timer
  - Sends MAC hash automatically; handles replay/exit

Before running, set server `HOST`/`PORT` in `s.py` and client `SERVER_HOST`/`SERVER_PORT` in `c.py`.

Run:

```powershell
python "Lab8\s.py"  # server GUI
python "Lab8\c.py"  # client GUI
```

## Tips and troubleshooting

- Use `127.0.0.1` when running server and client on the same computer
- When using two PCs, put the server machine's IPv4 address in all clients
- If you change ports, ensure both client and server match and the port is allowed by the firewall
- Tkinter GUI windows may appear behind other windows—check the taskbar

## License

This repository contains student lab work for educational purposes.