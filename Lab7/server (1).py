"""
Tic-Tac-Toe multiplayer server with GUI
Gyan Chandra
CS23I1053
"""

import socket
import threading
import random
import time
import traceback
import tkinter as tk
from tkinter import scrolledtext

HOST = "172.16.13.122"
PORT = 5000

clients = {}            # username -> socket
waiting_players = []
games = {}
player_symbol = {}
game_for_player = {}
game_boards = {}
game_over = {}
session_start = {}

server_socket = None
server_running = False


# ---------------- Utility ----------------
def log(message):
    console.config(state="normal")
    console.insert(tk.END, message + "\n")
    console.see(tk.END)
    console.config(state="disabled")


def send_to_user(user, msg):
    if user in clients:
        try:
            clients[user].send(msg.encode())
        except:
            pass


def send_to_pair_by_user(user, msg):
    if user in games:
        opp = games[user]
        send_to_user(user, msg)
        send_to_user(opp, msg)


def check_winner(board):
    wins = [
        (0, 1, 2), (3, 4, 5), (6, 7, 8),
        (0, 3, 6), (1, 4, 7), (2, 5, 8),
        (0, 4, 8), (2, 4, 6)
    ]
    for a, b, c in wins:
        if board[a] and board[a] == board[b] == board[c]:
            return board[a]
    if "" not in board:
        return "DRAW"
    return None


def create_game(p1, p2):
    game_id = f"{p1}|{p2}"
    games[p1] = p2
    games[p2] = p1
    player_symbol[p1] = "X"
    player_symbol[p2] = "O"
    game_for_player[p1] = game_id
    game_for_player[p2] = game_id
    game_boards[game_id] = [""] * 9
    game_over[game_id] = False
    send_to_user(p1, f"START:X:{p2}")
    send_to_user(p2, f"START:O:{p1}")
    log(f"[GAME CREATED] {p1} (X) vs {p2} (O) -> game_id={game_id}")


def handle_client(conn, addr):
    username = None
    try:
        conn.send("ENTER_USERNAME".encode())
        while True:
            raw = conn.recv(1024).decode().strip()
            if not raw:
                conn.close()
                return
            name = raw
            if name == "RANDOM":
                while True:
                    pick = "Player" + str(random.randint(1000, 9999))
                    if pick not in clients:
                        name = pick
                        break
                conn.send(f"USERNAME_ACCEPTED:{name}".encode())
                username = name
                break
            elif name in clients:
                conn.send("USERNAME_TAKEN".encode())
            else:
                conn.send(f"USERNAME_ACCEPTED:{name}".encode())
                username = name
                break

        clients[username] = conn
        session_start[username] = time.time()
        log(f"[JOIN] {username} connected from {addr}")

        if waiting_players:
            first = waiting_players.pop(0)
            second = username
            create_game(first, second)
        else:
            waiting_players.append(username)
            send_to_user(username, "WAITING")

        while True:
            data = conn.recv(2048).decode()
            if not data:
                break

            if data.startswith("MOVE:"):
                idx = int(data.split(":")[1])
                gid = game_for_player.get(username)
                if not gid:
                    continue
                board = game_boards[gid]
                sym = player_symbol[username]
                if board[idx] != "":
                    continue
                board[idx] = sym
                opp = games[username]
                next_player = opp
                send_to_user(username, f"UPDATE:{idx}:{sym}:{next_player}")
                send_to_user(opp, f"UPDATE:{idx}:{sym}:{next_player}")
                winner = check_winner(board)
                if winner:
                    game_over[gid] = True
                    if winner == "DRAW":
                        send_to_user(username, "RESULT:DRAW")
                        send_to_user(opp, "RESULT:DRAW")
                        log(f"[RESULT] Game {gid} ended in DRAW")
                    else:
                        winner_user = username if player_symbol[username] == winner else opp
                        send_to_user(username, f"RESULT:WIN:{winner}:{winner_user}")
                        send_to_user(opp, f"RESULT:WIN:{winner}:{winner_user}")
                        log(f"[RESULT] Game {gid}: {winner_user} ({winner}) WON")

            elif data.startswith("CHAT:"):
                if username in games:
                    send_to_pair_by_user(username, data)

            elif data.startswith("REPLAY_REQUEST"):
                if username in games:
                    opp = games[username]
                    send_to_user(opp, f"REPLAY_REQUEST:{username}")
                    log(f"[REPLAY] {username} requested replay vs {opp}")

            elif data.startswith("REPLAY_ACCEPT"):
                if username in games:
                    gid = game_for_player[username]
                    game_boards[gid] = [""] * 9
                    game_over[gid] = False
                    send_to_pair_by_user(username, "REPLAY_START")
                    log(f"[REPLAY] {username} accepted replay (game {gid})")

            elif data.startswith("REPLAY_DECLINE"):
                if username in games:
                    opp = games[username]
                    send_to_user(opp, "REPLAY_DECLINED")
                    send_to_user(username, "REPLAY_DECLINED")
                    log(f"[REPLAY] {username} declined replay")

    except Exception:
        log(f"[EXCEPTION] handler error for {username}:\n{traceback.format_exc()}")

    finally:
        try:
            if username:
                duration = time.time() - session_start.get(username, time.time())
                log(f"[LEAVE] {username} disconnected (session {duration:.1f}s) from {addr}")

                if username in waiting_players:
                    waiting_players.remove(username)
                if username in games:
                    opp = games[username]
                    gid = game_for_player.get(username)
                    if gid and not game_over.get(gid, False):
                        if opp in clients:
                            send_to_user(opp, "OPPONENT_LEFT")
                            winner_sym = player_symbol.get(opp, "")
                            send_to_user(opp, f"RESULT:WIN:{winner_sym}:{opp}")
                            log(f"[RESULT] Game {gid}: {opp} declared winner (mid-game leave)")

                    if gid:
                        game_boards.pop(gid, None)
                        game_over.pop(gid, None)
                    if opp in games:
                        del games[opp]
                        game_for_player.pop(opp, None)
                        player_symbol.pop(opp, None)
                    games.pop(username, None)
                    game_for_player.pop(username, None)
                    player_symbol.pop(username, None)

                clients.pop(username, None)
                session_start.pop(username, None)
        except Exception:
            log("[ERROR] cleanup:\n" + traceback.format_exc())
        try:
            conn.close()
        except:
            pass


def server_loop():
    global server_socket, server_running
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_socket.bind((HOST, PORT))
    server_socket.listen()
    log(f"[SERVER] Listening on {HOST}:{PORT}")
    try:
        while server_running:
            conn, addr = server_socket.accept()
            threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()
    except Exception as e:
        log(f"[SERVER] stopped: {e}")
    finally:
        try:
            server_socket.close()
        except:
            pass
        log("[SERVER] Shutdown complete")


def start_server():
    global server_running
    if not server_running:
        server_running = True
        threading.Thread(target=server_loop, daemon=True).start()
        btn_start.config(text="Stop Server", command=stop_server)


def stop_server():
    global server_running
    server_running = False
    try:
        server_socket.close()
    except:
        pass
    btn_start.config(text="Start Server", command=start_server)
    log("[SERVER] Stopping...")


# ---------------- GUI ----------------
root = tk.Tk()
root.title("Tic-Tac-Toe Server")
root.geometry("700x500")
root.configure(bg="#222")

title = tk.Label(root, text="Tic-Tac-Toe Server", font=("Helvetica", 16, "bold"), bg="#222", fg="white")
title.pack(pady=10)

console = scrolledtext.ScrolledText(root, width=80, height=22, bg="#111", fg="#EEE", font=("Courier", 10))
console.pack(pady=10)
console.config(state="disabled")

btn_start = tk.Button(root, text="Start Server", command=start_server, bg="#28a745", fg="white", width=15, font=("Helvetica", 12, "bold"))
btn_start.pack(pady=10)

root.protocol("WM_DELETE_WINDOW", stop_server)

if __name__ == "__main__":
    root.mainloop()

