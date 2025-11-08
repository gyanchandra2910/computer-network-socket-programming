"""
Tic-Tac-Toe client (Tkinter GUI)
Gyan Chandra
CS23I1053
"""

import socket
import threading
import tkinter as tk
from tkinter import simpledialog, messagebox, scrolledtext

HOST = "172.16.13.100"
PORT = 5000

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.connect((HOST, PORT))

username = None
opponent = None
symbol = None
my_turn = False

root = None
buttons = []
turn_label = None
chat_box = None
chat_entry = None
btn_replay = None


def send(msg):
    try:
        sock.send(msg.encode())
    except Exception:
        pass


def perform_login():
    data = sock.recv(1024).decode()
    if data != "ENTER_USERNAME":
        pass

    login_root = tk.Tk()
    login_root.withdraw()
    global username
    while True:
        name = simpledialog.askstring("Username", "Choose a username (or type RANDOM):", parent=login_root)
        if name is None:
            login_root.destroy()
            sock.close()
            raise SystemExit("Login cancelled.")
        send(name)
        resp = sock.recv(1024).decode()
        if resp.startswith("USERNAME_ACCEPTED:"):
            username = resp.split(":", 1)[1]
            login_root.destroy()
            return username
        elif resp == "USERNAME_TAKEN":
            messagebox.showerror("Name taken", "That username is already taken.", parent=login_root)
        else:
            messagebox.showerror("Server error", f"Unexpected response: {resp}", parent=login_root)


def schedule(fn, *a, **k):
    if root:
        root.after(0, lambda: fn(*a, **k))


def append_chat_line(line):
    chat_box.config(state="normal")
    chat_box.insert(tk.END, line + "\n")
    chat_box.see(tk.END)
    chat_box.config(state="disabled")


def update_turn_label():
    if my_turn:
        turn_label.config(text="Your turn", fg="#00FF00")
    else:
        turn_label.config(text="Opponent's turn", fg="#FF4444")


def gui_place_move(idx, mark, next_player):
    buttons[idx].config(text=mark, state="disabled")
    global my_turn
    my_turn = (username == next_player)
    update_turn_label()


def gui_reset_board():
    for b in buttons:
        b.config(text="", state="normal")


def on_replay_request_from_opponent(requester):
    resp = messagebox.askyesno("Replay request", f"{requester} wants to replay. Accept?")
    if resp:
        send("REPLAY_ACCEPT")
        append_chat_line("You accepted replay request.")
    else:
        send("REPLAY_DECLINE")
        append_chat_line("You declined replay request.")


def handle_server():
    global my_turn, opponent, symbol
    try:
        while True:
            data = sock.recv(4096).decode()
            if not data:
                break

            if data == "WAITING":
                schedule(append_chat_line, "Waiting for opponent...")
            elif data.startswith("START:"):
                _, sym, opp = data.split(":", 2)
                symbol = sym
                opponent = opp
                my_turn = (symbol == "X")
                schedule(append_chat_line, f"Game started! You are {symbol}. Opponent: {opponent}")
                schedule(update_turn_label)
            elif data.startswith("UPDATE:"):
                _, idx_s, mark, next_player = data.split(":", 3)
                idx = int(idx_s)
                schedule(gui_place_move, idx, mark, next_player)
            elif data.startswith("CHAT:"):
                _, sender, msg = data.split(":", 2)
                schedule(append_chat_line, f"{sender}: {msg}")
            elif data.startswith("RESULT:"):
                parts = data.split(":")
                if parts[1] == "DRAW":
                    schedule(messagebox.showinfo, "Result", "Game draw!")
                    schedule(append_chat_line, "Game ended in a draw.")
                elif parts[1] == "WIN":
                    _, _, winner_symbol, winner_user = parts
                    if winner_user == username:
                        schedule(messagebox.showinfo, "Result", "You win!")
                        schedule(append_chat_line, "You win!")
                    else:
                        schedule(messagebox.showinfo, "Result", f"You lost. {winner_user} won the game.")
                        schedule(append_chat_line, f"{winner_user} won. You lost.")
                schedule(update_turn_label)
            elif data.startswith("OPPONENT_LEFT"):
                schedule(messagebox.showinfo, "Opponent left", "Opponent disconnected mid-game. You win by default.")
                schedule(append_chat_line, "Opponent disconnected mid-game. You are declared winner.")
            elif data.startswith("REPLAY_REQUEST:"):
                requester = data.split(":", 1)[1]
                schedule(append_chat_line, f"{requester} requested replay.")
                schedule(on_replay_request_from_opponent, requester)
            elif data == "REPLAY_START":
                schedule(append_chat_line, "Replay accepted. Restarting board...")
                schedule(gui_reset_board)
            elif data == "REPLAY_DECLINED":
                def handle_decline():
                    append_chat_line("Opponent declined replay. Game over.")
                    messagebox.showinfo("Replay", "Opponent declined replay. Closing game.")
                    root.destroy()
                schedule(handle_decline)
            else:
                schedule(append_chat_line, f"[SERVER] {data}")

    except Exception:
        schedule(append_chat_line, "[ERROR] connection lost.")
    finally:
        try:
            sock.close()
        except:
            pass
        schedule(append_chat_line, "[DISCONNECTED]")


def make_move(i):
    global my_turn
    if not my_turn:
        messagebox.showwarning("Not your turn", "Wait for opponent.")
        return
    if buttons[i]["text"] != "":
        return
    buttons[i].config(text=symbol, state="disabled")
    my_turn = False
    update_turn_label()
    send(f"MOVE:{i}")


def send_chat():
    msg = chat_entry.get().strip()
    if not msg:
        return
    send(f"CHAT:{username}:{msg}")
    chat_entry.delete(0, tk.END)


def request_replay():
    btn_replay.config(state="disabled")
    append_chat_line("Replay requested... waiting for opponent.")
    send("REPLAY_REQUEST")


def build_main_window():
    global root, buttons, turn_label, chat_box, chat_entry, btn_replay

    root = tk.Tk()
    root.title(f"Tic-Tac-Toe - {username}")
    root.geometry("760x420")
    root.configure(bg="#222")

    frame_game = tk.Frame(root, bg="#222")
    frame_game.grid(row=0, column=0, padx=(20, 10), pady=20, sticky="n")

    buttons.clear()
    for i in range(9):
        b = tk.Button(frame_game, text="", width=6, height=3,
                      font=("Helvetica", 24, "bold"),
                      bg="#87CEEB", fg="#001020",
                      activebackground="#00BFFF",
                      command=lambda i=i: make_move(i))
        b.grid(row=i // 3, column=i % 3, padx=6, pady=6)
        buttons.append(b)

    turn_label = tk.Label(root, text="Waiting...", font=("Helvetica", 14, "bold"), bg="#222", fg="white")
    turn_label.grid(row=1, column=0, pady=(0, 10))

    frame_chat = tk.Frame(root, bg="#333")
    frame_chat.grid(row=0, column=1, padx=(10, 20), pady=20, sticky="n")

    chat_label = tk.Label(frame_chat, text="Chat", bg="#333", fg="white")
    chat_label.pack(anchor="w")

    global chat_box, chat_entry
    chat_box = scrolledtext.ScrolledText(frame_chat, width=36, height=18, state="disabled", bg="#111", fg="#EEE", font=("Courier", 10))
    chat_box.pack(pady=6)

    entry_row = tk.Frame(frame_chat, bg="#333")
    entry_row.pack(fill="x", pady=(6, 0))
    chat_entry = tk.Entry(entry_row, width=26, bg="#444", fg="white")
    chat_entry.pack(side="left", padx=(0, 6))
    send_btn = tk.Button(entry_row, text="Send", width=6, command=send_chat, bg="#00BFFF")
    send_btn.pack(side="left")

    frame_bottom = tk.Frame(root, bg="#222")
    frame_bottom.grid(row=2, column=0, columnspan=2, pady=(10, 20))

    btn_replay = tk.Button(frame_bottom, text="Replay", command=request_replay, bg="#f0a500", font=("Helvetica", 12, "bold"))
    btn_replay.pack(side="left", padx=12)
    btn_exit = tk.Button(frame_bottom, text="Exit", command=root.destroy, bg="#ff4c4c", fg="white", font=("Helvetica", 12, "bold"))
    btn_exit.pack(side="left", padx=12)

    def on_close():
        try:
            sock.close()
        except:
            pass
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)


if __name__ == "__main__":
    perform_login()
    build_main_window()
    threading.Thread(target=handle_server, daemon=True).start()
    append_chat_line(f"Connected as {username}.")
    root.mainloop()

