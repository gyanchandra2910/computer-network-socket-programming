# client.py
# Author: Gyan Chandra
# Roll: cs23i1053
#
# Run: python client.py
#
# Client features:
# - Tkinter GUI showing client MAC, username field, wallet tokens (as reported by server),
#   real-time timer starting from 0s once game starts, queue messages, chat, tic-tac-toe board,
#   automatic response to mac_check messages, REPLAY/EXIT dialogs.

import socket, threading, json, uuid, time, os, hashlib
import tkinter as tk
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText
import queue
from datetime import datetime

SERVER_HOST = "172.16.13.99"
SERVER_PORT = 5000

GAME_DURATION = 60  # should match server's setting (client uses server's duration in license_granted)

def get_mac():
    mac = uuid.getnode()
    s = f"{mac:012X}"
    return ':'.join(s[i:i+2] for i in range(0,12,2))

def send_json(conn, obj):
    try:
        conn.sendall(json.dumps(obj).encode() + b"\n")
    except:
        pass

def recv_json_line(f):
    line = f.readline()
    if not line:
        return None
    try:
        return json.loads(line.strip())
    except:
        return None

class ClientApp:
    def __init__(self, root):
        self.root = root
        root.title("TicTacToe Client (MAC Wallet)")
        self.root.style = ttk.Style()
        self.root.style.theme_use('clam')
        self.root.style.configure("TLabel", font=("Helvetica", 10), background="black", foreground="#00FFFF")
        self.root.style.configure("TButton", font=("Helvetica", 10), padding=5, background="#000033", foreground="#00FFFF")
        self.root.style.configure("TEntry", fieldbackground="#000033", foreground="#00FFFF", insertbackground="#00FFFF")
        self.root.style.configure("TFrame", background="black")
        self.root.style.configure("TNotebook.Tab", background="#000033", foreground="#00FFFF")
        self.root.style.map("TButton", background=[('active', '#000066')])
        self.root.configure(bg="black")

        # local info
        self.mac = get_mac()
        self.mac_hash = hashlib.sha256(self.mac.encode()).hexdigest()
        self.conn = None
        self.reader = None
        self.recv_thread = None
        self.gui_q = queue.Queue()

        # Login frame
        self.login = ttk.Frame(root, padding="20 20 20 20")
        tk.Label(self.login, text=f"Your MAC: {self.mac}", font=("Helvetica", 12, "bold"), bg="black", fg="#00FFFF").grid(row=0, column=0, columnspan=2, sticky='w', pady=(0, 10))
        
        tk.Label(self.login, text="Server:", bg="black", fg="#00FFFF").grid(row=1, column=0, sticky='e', padx=(0, 5))
        self.server_entry = ttk.Entry(self.login)
        self.server_entry.insert(0, SERVER_HOST)
        self.server_entry.grid(row=1, column=1, pady=5)
        
        tk.Label(self.login, text="Port:", bg="black", fg="#00FFFF").grid(row=2, column=0, sticky='e', padx=(0, 5))
        self.port_entry = ttk.Entry(self.login, width=6)
        self.port_entry.insert(0, str(SERVER_PORT))
        self.port_entry.grid(row=2, column=1, pady=5)
        
        tk.Label(self.login, text="Username:", bg="black", fg="#00FFFF").grid(row=3, column=0, sticky='e', padx=(0, 5))
        self.username_entry = ttk.Entry(self.login)
        self.username_entry.grid(row=3, column=1, pady=5)
        
        self.connect_btn = ttk.Button(self.login, text="Connect", command=self.connect)
        self.connect_btn.grid(row=4, column=0, columnspan=2, pady=10)
        self.login.pack(padx=6, pady=6)

        # Main frame (hidden until connected)
        self.main = ttk.Frame(root, padding="10 10 10 10")
        
        # Board and side panel layout
        self.main.grid_columnconfigure(0, weight=1)
        self.main.grid_columnconfigure(1, weight=1)

        # Board frame
        self.board_frame = ttk.Frame(self.main, relief='groove', borderwidth=2, style="TFrame")
        self.board_frame.grid(row=0, column=0, padx=10, pady=10)
        self.cells = []
        for r in range(3):
            for c in range(3):
                idx = r * 3 + c
                btn = tk.Button(self.board_frame, text=' ', font=('Helvetica', 24, 'bold'),
                                width=4, height=2, bd=2, relief='raised', bg="black", fg="#00FFFF",
                                command=lambda p=idx: self.send_move(p))
                btn.grid(row=r, column=c, padx=3, pady=3)
                self.cells.append(btn)
        
        # Side panel: Info and Chat
        side_panel = ttk.Frame(self.main, relief='groove', borderwidth=2, padding=10, style="TFrame")
        side_panel.grid(row=0, column=1, padx=10, pady=10, sticky='nsew')
        
        # Info section
        info_frame = ttk.Labelframe(side_panel, text="Game Info", padding=10, style="TFrame")
        info_frame.pack(fill='x', pady=(0, 10))
        self.status_label = ttk.Label(info_frame, text="Not connected", font=("Helvetica", 12, "bold"))
        self.status_label.pack(fill='x', pady=2)
        self.wallet_label = ttk.Label(info_frame, text="Tokens: N/A")
        self.wallet_label.pack(fill='x', pady=2)
        self.timer_label = ttk.Label(info_frame, text="Timer: 0s")
        self.timer_label.pack(fill='x', pady=2)
        
        # Chat section
        chat_frame = ttk.Labelframe(side_panel, text="Chat", padding=5, style="TFrame")
        chat_frame.pack(fill='both', expand=True)
        self.chat_area = ScrolledText(chat_frame, height=12, state='disabled', font=("Helvetica", 10), bg="black", fg="#00FFFF")
        self.chat_area.pack(fill='both', expand=True)
        chat_entry_frame = ttk.Frame(chat_frame, style="TFrame")
        chat_entry_frame.pack(fill='x', pady=5)
        self.chat_entry = ttk.Entry(chat_entry_frame, width=30)
        self.chat_entry.pack(side='left', fill='x', expand=True, padx=(0, 5))
        self.send_chat_btn = ttk.Button(chat_entry_frame, text="Send", command=self.send_chat)
        self.send_chat_btn.pack(side='right')

        self.exit_btn = ttk.Button(self.main, text="Exit", command=self.exit_client)
        self.exit_btn.grid(row=1, column=0, columnspan=2, pady=10)

        # initial disabled state
        self.set_board_enabled(False)
        self.send_chat_btn.config(state='disabled')

        # runtime
        self.session = None
        self.symbol = None
        self.license_duration = None
        self.start_time = None
        self.elapsed_seconds = 0
        self.turn_number = 0

        self.root.after(100, self.process_gui)

    def connect(self):
        host = self.server_entry.get().strip()
        try:
            port = int(self.port_entry.get().strip())
        except:
            messagebox.showerror("Port", "Invalid port")
            return
        try:
            con = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            con.connect((host, port))
        except Exception as e:
            messagebox.showerror("Connect error", str(e))
            return
        self.conn = con
        self.reader = con.makefile('r')
        self.recv_thread = threading.Thread(target=self.recv_loop, daemon=True)
        self.recv_thread.start()
        username = self.username_entry.get().strip()
        if username == '':
            messagebox.showinfo("Username", "Please enter username")
            return
        # send join with username and mac hash
        send_json(self.conn, {'type': 'join', 'username': username, 'mac_hash': self.mac_hash})
        # show main frame
        self.login.pack_forget()
        self.main.pack(padx=6, pady=6)
        self.status_label.config(text="Connected. Waiting...")

    def recv_loop(self):
        try:
            while True:
                data = recv_json_line(self.reader)
                if data is None:
                    raise ConnectionError("Server closed")
                self.gui_q.put(data)
        except Exception as e:
            self.gui_q.put({'type': 'server_disconnect', 'reason': str(e)})

    def process_gui(self):
        try:
            while True:
                data = self.gui_q.get_nowait()
                self.handle_server_message(data)
        except queue.Empty:
            pass
        
        # update timer if running
        if self.start_time:
            self.elapsed_seconds = int(time.time() - self.start_time)
            self.timer_label.config(text=f"Timer: {self.elapsed_seconds}s")
            if self.license_duration and self.elapsed_seconds >= self.license_duration:
                self.set_board_enabled(False)

        self.root.after(200, self.process_gui)

    def handle_server_message(self, msg):
        t = msg.get('type')
        if t == 'join_rejected':
            reason = msg.get('reason', '')
            tokens = msg.get('tokens', None)
            if reason == 'mac_not_registered':
                messagebox.showerror("Join Rejected", f"MAC not registered. Your MAC: {self.mac}")
            elif reason.startswith('insufficient'):
                messagebox.showerror("Join Rejected", f"Insufficient tokens ({tokens})")
            else:
                messagebox.showerror("Join Rejected", f"Rejected: {reason}")
            try:
                self.conn.close()
            except:
                pass
            self.main.pack_forget()
            self.login.pack()
            self.status_label.config(text="Not connected")
        elif t == 'join_accepted':
            tokens = msg.get('tokens')
            pos = msg.get('position')
            self.wallet_label.config(text=f"Tokens: {tokens}")
            self.append_chat(f"System: Accepted. Queue pos {pos}. Tokens: {tokens}")
            self.status_label.config(text=f"Queued (pos {pos})")
        elif t == 'queued':
            pos = msg.get('position')
            self.append_chat(f"System: Queue position {pos}")
            self.status_label.config(text=f"Queued (pos {pos})")
        elif t == 'license_granted':
            tokens = msg.get('tokens'); cost = msg.get('cost'); dur = msg.get('duration')
            self.license_duration = dur
            self.wallet_label.config(text=f"Tokens: {tokens}")
            self.append_chat(f"System: License granted. Cost {cost}. Remaining tokens: {tokens}. Duration: {dur}s")
        elif t == 'start':
            self.symbol = msg.get('symbol')
            opp = msg.get('opponent')
            self.session = msg.get('session')
            self.append_chat(f"System: Matched with {opp}. You are '{self.symbol}'")
            self.status_label.config(text=f"Matched: {opp} ({self.symbol})")
            self.set_board_enabled(True)
            self.send_chat_btn.config(state='normal')
            # start timer from 0
            self.start_time = time.time()
            self.elapsed_seconds = 0
            self.turn_number = 0
        elif t == 'board_update':
            board = msg.get('board', [])
            turn = msg.get('turn')
            self.turn_number = turn
            for i, val in enumerate(board):
                self.cells[i].config(text=val if val != ' ' else '',
                                     fg='blue' if val == 'X' else '#00FFFF')
            
            # manage enabling/disabling based on turn
            if self.symbol:
                my_turn = (self.turn_number == 0 and self.symbol == 'X') or (self.turn_number == 1 and self.symbol == 'O')
                if my_turn:
                    self.status_label.config(text="Your turn", foreground='#00FF00')
                    for i, b in enumerate(self.cells):
                        if b['text'] == '':
                            b.config(state='normal')
                        else:
                            b.config(state='disabled')
                else:
                    self.status_label.config(text="Opponent's turn", foreground='#FF0000')
                    for b in self.cells:
                        b.config(state='disabled')
        elif t == 'chat':
            frm = msg.get('from'); text = msg.get('message')
            self.append_chat(f"[{datetime.now().strftime('%H:%M:%S')}] {frm}: {text}")
        elif t == 'game_over':
            result = msg.get('result'); winner = msg.get('winner')
            if result == 'win':
                self.append_chat("System: You won!")
                messagebox.showinfo("Game Over", "You won!")
            elif result == 'lose':
                self.append_chat(f"System: You lost. Winner: {winner}")
                messagebox.showinfo("Game Over", f"You lost. Winner: {winner}")
            else:
                self.append_chat("System: Draw!")
                messagebox.showinfo("Game Over", "It's a draw!")
            self.set_board_enabled(False)
            self.send_chat_btn.config(state='disabled')
            self.status_label.config(text="Game ended")
            # prompt replay/exit
            answer = messagebox.askquestion("Game Over", "Do you want to REPLAY? Yes=Replay No=Exit")
            if answer == 'yes':
                send_json(self.conn, {'type': 'replay', 'replay': True})
                self.append_chat("System: Replay requested")
            else:
                send_json(self.conn, {'type': 'replay', 'replay': False})
                self.append_chat("System: Chose EXIT")
                try: self.conn.close()
                except: pass
                self.status_label.config(text="Disconnected")
        elif t == 'opponent_left':
            winner = msg.get('winner')
            messagebox.showinfo("Opponent Left", "Opponent left. You win.")
            self.append_chat("System: Opponent left. You win.")
            try: self.conn.close()
            except: pass
            self.status_label.config(text="Disconnected")
        elif t == 'mac_check':
            nonce = msg.get('nonce')
            # respond with our MAC hash (server will check)
            send_json(self.conn, {'type': 'mac_response', 'mac_hash': self.mac_hash, 'nonce': nonce})
            self.append_chat("System: Responded to MAC check")
        elif t == 'mac_failed':
            messagebox.showerror("MAC Failed", "MAC validation failed. You are disconnected.")
            self.append_chat("System: MAC validation failed")
            try: self.conn.close()
            except: pass
            self.status_label.config(text="Disconnected")
        elif t == 'session_timeout':
            self.append_chat("System: Session timed out")
            messagebox.showinfo("Session Timeout", "Game time expired.")
            self.set_board_enabled(False)
            try: self.conn.close()
            except: pass
            self.status_label.config(text="Session timeout")
        elif t == 'session_end':
            reason = msg.get('reason', '')
            self.append_chat(f"System: Session ended: {reason}")
            try: self.conn.close()
            except: pass
            self.status_label.config(text="Session ended")
        elif t == 'server_disconnect':
            reason = msg.get('reason')
            messagebox.showerror("Disconnected", f"Server disconnected: {reason}")
            self.status_label.config(text="Server disconnected")
        else:
            pass

    def send_chat(self):
        m = self.chat_entry.get().strip()
        if not m: return
        send_json(self.conn, {'type': 'chat', 'message': m})
        self.append_chat(f"[{datetime.now().strftime('%H:%M:%S')}] You: {m}")
        self.chat_entry.delete(0, 'end')

    def send_move(self, pos):
        send_json(self.conn, {'type': 'move', 'pos': pos})

    def append_chat(self, text):
        self.chat_area.config(state='normal')
        self.chat_area.insert('end', text + "\n")
        self.chat_area.see('end')
        self.chat_area.config(state='disabled')

    def set_board_enabled(self, en):
        for b in self.cells:
            if en:
                b.config(state='normal')
            else:
                b.config(state='disabled')

    def exit_client(self):
        if self.conn:
            try:
                send_json(self.conn, {'type': 'disconnect'})
                self.conn.close()
            except:
                pass
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = ClientApp(root)
    root.mainloop()
