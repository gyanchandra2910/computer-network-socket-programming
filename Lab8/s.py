# server.py
# Author: Gyan Chandra
# Roll: cs23i1053
#
# Run: python server.py
#
# Server features:
# - Tkinter GUI with logs and wallet list (MAC -> tokens), and "Add Wallet" button.
# - wallets.json persistence for MAC->tokens.
# - Accepts clients, authenticates MAC, checks tokens, debits tokens when license granted.
# - FIFO waiting queue; respects MAX_CONCURRENT_PLAYERS (number of simultaneous players).
# - Session worker threads enforcing MAC checks every MAC_CHECK_INTERVAL seconds and GAME_DURATION timeout.
# - Tic-Tac-Toe gameplay handling, chat forwarding, replay/exit logic.

import socket, threading, json, time, random, datetime, os, queue, hashlib
import tkinter as tk
from tkinter import simpledialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

HOST = "172.16.13.122"
PORT = 5000

WALLETS_FILE = "wallets.json"
GAME_COST = 20
GAME_DURATION = 60         # seconds
MAC_CHECK_INTERVAL = 10    # seconds
MAC_CHECK_TIMEOUT = 4      # seconds to wait for mac_response
MAX_CONCURRENT_PLAYERS = 2 # total concurrent players allowed (2 -> one match at a time)

log_q = queue.Queue()

def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def load_wallets():
    if not os.path.exists(WALLETS_FILE):
        sample = {
            "AA:BB:CC:11:22:33": 100,
            "DE:AD:BE:EF:00:01": 50
        }
        with open(WALLETS_FILE, "w") as f:
            json.dump(sample, f, indent=2)
        return sample
    with open(WALLETS_FILE, "r") as f:
        return json.load(f)

def save_wallets(wallets):
    with open(WALLETS_FILE, "w") as f:
        json.dump(wallets, f, indent=2)

def send_json(conn, obj):
    try:
        data = json.dumps(obj).encode() + b"\n"
        conn.sendall(data)
    except:
        pass

def recv_json_line(f):
    # f is file-like object from conn.makefile('r')
    line = f.readline()
    if not line:
        return None
    try:
        return json.loads(line.strip())
    except:
        return None

class ServerGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Game Server (MAC Wallets)")
        self.root.geometry("600x600")
        self.root.style = ttk.Style()
        self.root.style.theme_use('clam')
        self.root.style.configure("TLabel", font=("Helvetica", 10), background="black", foreground="#00FFFF")
        self.root.style.configure("TButton", font=("Helvetica", 10), padding=5, background="#000033", foreground="#00FFFF")
        self.root.style.configure("TEntry", fieldbackground="#000033", foreground="#00FFFF", insertbackground="#00FFFF")
        self.root.style.configure("TFrame", background="black")
        self.root.style.configure("TNotebook.Tab", background="#000033", foreground="#00FFFF")
        self.root.style.map("TButton", background=[('active', '#000066')])
        self.root.configure(bg="black")

        main_frame = ttk.Frame(self.root, padding="10 10 10 10")
        main_frame.pack(fill='both', expand=True)

        # Top controls
        top = ttk.Frame(main_frame)
        top.pack(fill='x', pady=(0, 10))
        self.start_btn = ttk.Button(top, text="Start Server", command=self.start_server)
        self.start_btn.pack(side='left', padx=(0, 5))
        self.stop_btn = ttk.Button(top, text="Stop Server", command=self.stop_server, state='disabled')
        self.stop_btn.pack(side='left', padx=5)
        self.save_btn = ttk.Button(top, text="Save Wallets", command=self.save_wallets)
        self.save_btn.pack(side='left', padx=5)
        self.add_wallet_btn = ttk.Button(top, text="Add Wallet", command=self.add_wallet_gui)
        self.add_wallet_btn.pack(side='left', padx=5)

        # Tabs for logs and wallets
        self.notebook = ttk.Notebook(main_frame)
        self.notebook.pack(fill='both', expand=True, pady=(10, 0))

        # Wallets list tab
        wallets_tab = ttk.Frame(self.notebook)
        self.notebook.add(wallets_tab, text="Wallets")
        
        # Wallets treeview
        columns = ('mac_hash', 'tokens')
        self.wallets_tree = ttk.Treeview(wallets_tab, columns=columns, show='headings')
        self.wallets_tree.heading('mac_hash', text='MAC Hash')
        self.wallets_tree.heading('tokens', text='Tokens')
        self.wallets_tree.column('mac_hash', width=400, anchor=tk.W)
        self.wallets_tree.column('tokens', width=100, anchor=tk.CENTER)
        self.wallets_tree.pack(fill='both', expand=True)

        # Logs tab
        logs_tab = ttk.Frame(self.notebook)
        self.notebook.add(logs_tab, text="Logs")
        
        self.logbox = ScrolledText(logs_tab, height=20, state='disabled', font=("Courier New", 10), bg="black", fg="#00FFFF")
        self.logbox.pack(fill='both', expand=True)

        # Status Bar
        self.status_bar = ttk.Label(main_frame, text="Server Stopped", relief=tk.SUNKEN, anchor=tk.W, background="#000033", foreground="#00FFFF")
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

        # internal state
        self.server = None
        self.running = False

        # backend data
        self.wallets = load_wallets()
        self.update_wallets_list()

        # concurrency objects
        self.lock = threading.Lock()
        self.clients = {}   # conn -> client dict {conn,file,addr,username,mac,session,last_mac_resp_time}
        self.waiting = []   # list of client dicts waiting FIFO
        self.sessions = {}  # sid -> session dict
        self.next_sid = 1

        # schedule log processing
        self.root.after(100, self.process_log_queue)

    def log(self, msg):
        log_q.put(f"[{now()}] {msg}")

    def process_log_queue(self):
        try:
            while True:
                msg = log_q.get_nowait()
                self.logbox.config(state='normal')
                self.logbox.insert('end', msg + "\n")
                self.logbox.see('end')
                self.logbox.config(state='disabled')
        except queue.Empty:
            pass
        self.root.after(100, self.process_log_queue)

    def update_wallets_list(self):
        for item in self.wallets_tree.get_children():
            self.wallets_tree.delete(item)
        for mac, tok in sorted(self.wallets.items()):
            self.wallets_tree.insert('', 'end', values=(hashlib.sha256(mac.encode()).hexdigest(), tok))

    def add_wallet_gui(self):
        mac = simpledialog.askstring("Add MAC", "Enter MAC (format AA:BB:CC:DD:EE:FF):", parent=self.root)
        if not mac: return
        mac = self.normalize_mac(mac)
        try:
            tok = int(simpledialog.askstring("Tokens", "Enter initial tokens (integer):", parent=self.root))
        except:
            messagebox.showerror("Invalid", "Invalid token value")
            return
        with self.lock:
            self.wallets[mac] = tok
            save_wallets(self.wallets)
            self.update_wallets_list()
        self.log(f"Admin: Added wallet {mac} = {tok}")

    def normalize_mac(self, s):
        s2 = ''.join(c for c in s if c.isalnum()).upper()
        if len(s2) != 12:
            return s.upper()
        return ':'.join(s2[i:i+2] for i in range(0,12,2))

    def start_server(self):
        if self.running: return
        self.running = True
        self.start_btn.config(state='disabled')
        self.stop_btn.config(state='normal')
        self.status_bar.config(text=f"Server Running on {HOST}:{PORT}")
        thr = threading.Thread(target=self._server_thread, daemon=True)
        thr.start()
        self.log(f"Server starting on {HOST}:{PORT}")

    def stop_server(self):
        if not self.running: return
        self.running = False
        # close listening socket to break accept
        try:
            if self.server:
                self.server.close()
        except:
            pass
        self.start_btn.config(state='normal')
        self.stop_btn.config(state='disabled')
        self.status_bar.config(text="Server Stopped")
        self.log("Server stopping...")

    def save_wallets(self):
        with self.lock:
            save_wallets(self.wallets)
        self.log("Wallets saved to disk")

    def _server_thread(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((HOST, PORT))
        s.listen(50)
        self.server = s
        self.log("Listening for connections...")
        while self.running:
            try:
                conn, addr = s.accept()
            except OSError:
                break
            conn.settimeout(None)
            self.log(f"Connection from {addr}")
            threading.Thread(target=self.client_handler, args=(conn,addr), daemon=True).start()
        self.log("Server thread ending")

    def client_handler(self, conn, addr):
        f = conn.makefile('r')
        client = {'conn':conn, 'file':f, 'addr':addr, 'username':None, 'mac_hash':None, 'mac_raw':None, 'session':None, 'last_mac_resp_time': None}
        with self.lock:
            self.clients[conn] = client
        try:
            # Expect join message first
            msg = recv_json_line(f)
            if not msg or msg.get('type') != 'join':
                send_json(conn, {'type':'join_rejected','reason':'no_join'})
                raise ConnectionError("No valid join")
            username = msg.get('username','')
            mac_hash = msg.get('mac_hash','')
            if not mac_hash:
                send_json(conn, {'type':'join_rejected','reason':'mac_hash_missing'})
                raise ConnectionError("mac_hash missing")
            
            client['username'] = username
            client['mac_hash'] = mac_hash
            self.log(f"Join request: username={username}, mac_hash={mac_hash}, from {addr}")
            
            # MAC auth
            with self.lock:
                valid_mac = None
                for stored_mac, tokens in self.wallets.items():
                    if hashlib.sha256(stored_mac.encode()).hexdigest() == mac_hash:
                        valid_mac = stored_mac
                        break
                
                if not valid_mac:
                    send_json(conn, {'type':'join_rejected','reason':'mac_not_registered'})
                    self.log(f"Join rejected: MAC hash {mac_hash} not registered")
                    raise ConnectionError("MAC not registered")
                
                client['mac_raw'] = valid_mac
                tokens = self.wallets.get(valid_mac,0)
                if tokens < GAME_COST:
                    send_json(conn, {'type':'join_rejected','reason':'insufficient_funds','tokens': tokens})
                    self.log(f"Join rejected: {valid_mac} insufficient tokens ({tokens})")
                    raise ConnectionError("Insufficient funds")
                
                # accept and enqueue (we debit only when we actually start session)
                self.waiting.append(client)
                pos = len(self.waiting)
            send_json(conn, {'type':'join_accepted','position':pos,'tokens': tokens})
            self.log(f"{username} ({valid_mac}) accepted and queued (pos {pos}). Tokens={tokens}")
            self.update_wallets_list_on_gui()
            # notify queue positions to waiting clients
            self.update_waiting_positions()

            # now handle incoming messages from client until disconnect
            while True:
                data = recv_json_line(f)
                if data is None:
                    raise ConnectionError("Client disconnected")
                self.process_client_message(client, data)
        except Exception as e:
            # cleanup connection and remove from waiting/clients/sessions
            self.log(f"Client {client.get('username')} ({client.get('mac_raw')}) disconnected/failed: {e}")
            self.cleanup_client(client)
            try:
                f.close()
            except: pass
            try:
                conn.close()
            except: pass

    def update_waiting_positions(self):
        # notify waiting clients of updated position
        with self.lock:
            for idx, c in enumerate(self.waiting):
                try:
                    send_json(c['conn'], {'type':'queued','position': idx+1, 'waiting_count': len(self.waiting)})
                except:
                    pass
        # try to pair if possible
        self.try_pairing()

    def try_pairing(self):
        with self.lock:
            # count active players currently in active sessions
            active_players_count = 0
            for s in self.sessions.values():
                if s.get('active', False):
                    active_players_count += 2
            # pair while queue has pairs and capacity allows
            while len(self.waiting) >= 2 and active_players_count + 2 <= MAX_CONCURRENT_PLAYERS:
                p1 = self.waiting.pop(0)
                p2 = self.waiting.pop(0)
                p1_mac = p1['mac_raw']; p2_mac = p2['mac_raw']
                # double-check tokens just before starting
                if self.wallets.get(p1_mac,0) < GAME_COST:
                    send_json(p1['conn'], {'type':'join_rejected','reason':'insufficient_funds_at_start','tokens': self.wallets.get(p1_mac,0)})
                    self.log(f"{p1['username']} ({p1_mac}) removed: insufficient tokens at start")
                    try: p1['conn'].close()
                    except: pass
                    # put p2 back front
                    self.waiting.insert(0,p2)
                    self.update_waiting_positions()
                    continue
                if self.wallets.get(p2_mac,0) < GAME_COST:
                    send_json(p2['conn'], {'type':'join_rejected','reason':'insufficient_funds_at_start','tokens': self.wallets.get(p2_mac,0)})
                    self.log(f"{p2['username']} ({p2_mac}) removed: insufficient tokens at start")
                    try: p2['conn'].close()
                    except: pass
                    self.waiting.insert(0,p1)
                    self.update_waiting_positions()
                    continue
                # debit now
                self.wallets[p1_mac] -= GAME_COST
                self.wallets[p2_mac] -= GAME_COST
                save_wallets(self.wallets)
                self.update_wallets_list()
                active_players_count += 2
                # create session
                sid = self.next_sid; self.next_sid += 1
                session = {
                    'id': sid,
                    'p1': {'conn': p1['conn'], 'username': p1['username'], 'mac_raw': p1['mac_raw'], 'mac_hash':p1['mac_hash']},
                    'p2': {'conn': p2['conn'], 'username': p2['username'], 'mac_raw': p2['mac_raw'], 'mac_hash':p2['mac_hash']},
                    'board': [' ']*9,
                    'turn': 0,
                    'active': True,
                    'start_time': time.time(),
                    'replay_votes': {},
                    'start_nonce': None
                }
                # link clients -> session id
                p1['session'] = sid; p2['session'] = sid
                self.sessions[sid] = session
                self.log(f"Session {sid} started: {p1['username']} ({p1['mac_raw']}) vs {p2['username']} ({p2['mac_raw']}). Debit {GAME_COST} each.")
                # notify clients: license_granted & start
                try:
                    send_json(p1['conn'], {'type':'license_granted','tokens': self.wallets[p1['mac_raw']],'cost':GAME_COST,'duration':GAME_DURATION})
                    send_json(p2['conn'], {'type':'license_granted','tokens': self.wallets[p2['mac_raw']],'cost':GAME_COST,'duration':GAME_DURATION})
                    # start message
                    send_json(p1['conn'], {'type':'start','symbol':'X','opponent': p2['username'],'session': sid})
                    send_json(p2['conn'], {'type':'start','symbol':'O','opponent': p1['username'],'session': sid})
                    # send initial board
                    send_json(p1['conn'], {'type':'board_update','board': session['board'], 'turn': session['turn']})
                    send_json(p2['conn'], {'type':'board_update','board': session['board'], 'turn': session['turn']})
                except Exception as e:
                    self.log(f"Error notifying players in session {sid}: {e}")
                    # cleanup session
                    self.cleanup_session(sid)
                    continue
                # spawn session worker thread
                threading.Thread(target=self.session_worker, args=(sid,), daemon=True).start()
            # update waiting positions messages for those left
            for idx,c in enumerate(self.waiting):
                try:
                    send_json(c['conn'], {'type':'queued','position': idx+1, 'waiting_count': len(self.waiting)})
                except:
                    pass

    def process_client_message(self, client, data):
        t = data.get('type')
        if t == 'chat':
            text = data.get('message','')
            sid = client.get('session')
            if sid and sid in self.sessions:
                session = self.sessions[sid]
                otherconn = session['p1']['conn'] if client['conn'] != session['p1']['conn'] else session['p2']['conn']
                send_json(otherconn, {'type':'chat','from': client.get('username',''), 'message': text})
        elif t == 'move':
            pos = data.get('pos')
            sid = client.get('session')
            if sid and sid in self.sessions:
                self.handle_move(client, self.sessions[sid], pos)
        elif t == 'mac_response':
            mac_hash = data.get('mac_hash','')
            # store last mac response time and value
            client['last_mac_resp'] = {'mac_hash': mac_hash, 'time': time.time()}
            # log lightly
            self.log(f"MAC response from {client.get('username')} -> {client.get('mac_raw')}")
        elif t == 'replay':
            sid = client.get('session')
            vote = bool(data.get('replay', False))
            if sid and sid in self.sessions:
                session = self.sessions[sid]
                # record vote keyed by mac
                session['replay_votes'][client['mac_raw']] = vote
                self.log(f"Session {sid}: {client.get('username')} ({client['mac_raw']}) replay vote = {vote}")
                # if both votes present evaluate
                if len(session['replay_votes']) == 2:
                    votes = list(session['replay_votes'].values())
                    if all(votes):
                        # both want replay -> check wallets
                        p1mac = session['p1']['mac_raw']; p2mac = session['p2']['mac_raw']
                        if self.wallets.get(p1mac,0) >= GAME_COST and self.wallets.get(p2mac,0) >= GAME_COST:
                            # debit and restart
                            self.wallets[p1mac] -= GAME_COST
                            self.wallets[p2mac] -= GAME_COST
                            save_wallets(self.wallets)
                            self.update_wallets_list()
                            session['board'] = [' ']*9
                            session['turn'] = 0
                            session['active'] = True
                            session['start_time'] = time.time()
                            session['replay_votes'] = {}
                            send_json(session['p1']['conn'], {'type':'license_granted','tokens': self.wallets[p1mac],'cost':GAME_COST,'duration':GAME_DURATION})
                            send_json(session['p2']['conn'], {'type':'license_granted','tokens': self.wallets[p2mac],'cost':GAME_COST,'duration':GAME_DURATION})
                            send_json(session['p1']['conn'], {'type':'start','symbol':'X','opponent': session['p2']['username'],'session': sid})
                            send_json(session['p2']['conn'], {'type':'start','symbol':'O','opponent': session['p1']['username'],'session': sid})
                            send_json(session['p1']['conn'], {'type':'board_update','board': session['board'], 'turn': session['turn']})
                            send_json(session['p2']['conn'], {'type':'board_update','board': session['board'], 'turn': session['turn']})
                            # start a new session worker
                            threading.Thread(target=self.session_worker, args=(sid,), daemon=True).start()
                            self.log(f"Session {sid} restarted (REPLAY). Debited {GAME_COST} each.")
                        else:
                            # insufficient funds -> end session for both
                            self.log(f"Session {sid}: Replay denied due to insufficient funds.")
                            for p in (session['p1'], session['p2']):
                                try:
                                    send_json(p['conn'], {'type':'session_end','reason':'insufficient_funds_for_replay'})
                                    p['conn'].close()
                                except:
                                    pass
                            self.cleanup_session(sid)
                    else:
                        # someone chose exit -> close session and connections
                        self.log(f"Session {sid}: One or both chose EXIT. Ending session.")
                        for p in (session['p1'], session['p2']):
                            try:
                                send_json(p['conn'], {'type':'session_end','reason':'player_exit'})
                                p['conn'].close()
                            except:
                                pass
                        self.cleanup_session(sid)
        elif t == 'disconnect':
            # client requested disconnect
            self.log(f"Client {client.get('username')} requested disconnect")
            self.cleanup_client(client)
        else:
            pass

    def handle_move(self, client, session, pos):
        try:
            pos = int(pos)
        except:
            return
        if pos < 0 or pos > 8:
            return
        p1mac = session['p1']['mac_raw']
        is_p1 = (client['mac_raw'] == p1mac)
        expected = 0 if is_p1 else 1
        if session['turn'] != expected:
            send_json(client['conn'], {'type':'error','message':'not_your_turn'})
            return
        if session['board'][pos] != ' ':
            send_json(client['conn'], {'type':'error','message':'cell_taken'})
            return
        session['board'][pos] = 'X' if is_p1 else 'O'
        self.log(f"Session {session['id']}: {client.get('username')} placed {'X' if is_p1 else 'O'} at {pos}")
        # check winner/draw
        w = self.check_winner(session['board'])
        if w:
            winner_name = session['p1']['username'] if w == 'X' else session['p2']['username']
            # notify
            send_json(session['p1']['conn'], {'type':'board_update','board': session['board'], 'turn': session['turn']})
            send_json(session['p2']['conn'], {'type':'board_update','board': session['board'], 'turn': session['turn']})
            send_json(session['p1']['conn'], {'type':'game_over','result': 'win' if w == 'X' else 'lose', 'winner': winner_name})
            send_json(session['p2']['conn'], {'type':'game_over','result': 'win' if w == 'O' else 'lose', 'winner': winner_name})
            session['active'] = False
            session['end_time'] = time.time()
            self.log(f"Session {session['id']} ended. Winner: {winner_name}")
            return
        elif ' ' not in session['board']:
            # draw
            send_json(session['p1']['conn'], {'type':'board_update','board': session['board'], 'turn': session['turn']})
            send_json(session['p2']['conn'], {'type':'board_update','board': session['board'], 'turn': session['turn']})
            send_json(session['p1']['conn'], {'type':'game_over','result':'draw','winner': None})
            send_json(session['p2']['conn'], {'type':'game_over','result':'draw','winner': None})
            session['active'] = False
            session['end_time'] = time.time()
            self.log(f"Session {session['id']} ended in draw.")
            return
        else:
            session['turn'] = 1 - session['turn']
            send_json(session['p1']['conn'], {'type':'board_update','board': session['board'], 'turn': session['turn']})
            send_json(session['p2']['conn'], {'type':'board_update','board': session['board'], 'turn': session['turn']})

    def check_winner(self, b):
        wins = [(0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6)]
        for a,c,d in wins:
            if b[a] != ' ' and b[a] == b[c] == b[d]:
                return b[a]
        return None

    def session_worker(self, sid):
        """
        For a given session, periodically send mac_check messages and
        enforce total GAME_DURATION timeout.
        """
        self.log(f"Session worker started for session {sid}")
        while True:
            with self.lock:
                session = self.sessions.get(sid)
                if not session:
                    self.log(f"Session {sid} not found; exiting worker")
                    return
                # if not active (game finished and waiting for replay), stop this worker
                if not session.get('active', False):
                    self.log(f"Session {sid} inactive (game ended); worker exits (replay handled elsewhere)")
                    return
                start = session.get('start_time', time.time())
                elapsed = time.time() - start
                if elapsed >= GAME_DURATION:
                    # timeout
                    self.log(f"Session {sid} timed out after {elapsed:.1f}s")
                    try:
                        send_json(session['p1']['conn'], {'type':'session_timeout','reason':'time_over'})
                        send_json(session['p2']['conn'], {'type':'session_timeout','reason':'time_over'})
                    except:
                        pass
                    session['active'] = False
                    session['end_time'] = time.time()
                    return
                # send mac_check nonce
                nonce = random.randint(100000,999999)
                session['start_nonce'] = nonce
                try:
                    send_json(session['p1']['conn'], {'type':'mac_check','nonce':nonce})
                    send_json(session['p2']['conn'], {'type':'mac_check','nonce':nonce})
                except:
                    pass
            # wait up to MAC_CHECK_TIMEOUT for responses (clients update their last_mac_resp)
            time.sleep(MAC_CHECK_TIMEOUT)
            # evaluate last responses
            with self.lock:
                session = self.sessions.get(sid)
                if not session:
                    return
                p1 = None; p2 = None
                # find client records for these macs
                for c in self.clients.values():
                    if c.get('mac_raw') == session['p1']['mac_raw'] and c.get('session') == sid:
                        p1 = c
                    if c.get('mac_raw') == session['p2']['mac_raw'] and c.get('session') == sid:
                        p2 = c
                # if missing client treat as disconnect
                if not p1:
                    self.log(f"Session {sid}: p1 missing during mac_check -> declaring p2 winner")
                    self.declare_winner_and_cleanup(sid, session['p2'])
                    return
                if not p2:
                    self.log(f"Session {sid}: p2 missing during mac_check -> declaring p1 winner")
                    self.declare_winner_and_cleanup(sid, session['p1'])
                    return
                ok1 = False; ok2 = False
                lr1 = p1.get('last_mac_resp'); lr2 = p2.get('last_mac_resp')
                if lr1 and time.time() - lr1['time'] <= MAC_CHECK_TIMEOUT + 1:
                    if lr1['mac_hash'] == hashlib.sha256(p1['mac_raw'].encode()).hexdigest():
                        ok1 = True
                if lr2 and time.time() - lr2['time'] <= MAC_CHECK_TIMEOUT + 1:
                    if lr2['mac_hash'] == hashlib.sha256(p2['mac_raw'].encode()).hexdigest():
                        ok2 = True
                if not ok1:
                    self.log(f"Session {sid}: MAC validation failed for {p1.get('username')} ({p1.get('mac_raw')})")
                    try:
                        send_json(p1['conn'], {'type':'mac_failed'})
                        p1['conn'].close()
                    except: pass
                    self.declare_winner_and_cleanup(sid, session['p2'])
                    return
                if not ok2:
                    self.log(f"Session {sid}: MAC validation failed for {p2.get('username')} ({p2.get('mac_raw')})")
                    try:
                        send_json(p2['conn'], {'type':'mac_failed'})
                        p2['conn'].close()
                    except: pass
                    self.declare_winner_and_cleanup(sid, session['p1'])
                    return
            # sleep remaining until next MAC_CHECK interval
            remaining = MAC_CHECK_INTERVAL - MAC_CHECK_TIMEOUT
            if remaining > 0:
                time.sleep(remaining)

    def declare_winner_and_cleanup(self, sid, winner_p):
        try:
            send_json(winner_p['conn'], {'type':'opponent_left','winner': winner_p['username']})
            try: winner_p['conn'].close()
            except: pass
        except:
            pass
        self.log(f"Declared {winner_p['username']} winner of session {sid}")
        self.cleanup_session(sid)

    def cleanup_session(self, sid):
        with self.lock:
            session = self.sessions.pop(sid, None)
            if not session:
                return
            # unset session field in clients
            for c in list(self.clients.values()):
                if c.get('session') == sid:
                    c['session'] = None
        self.log(f"Cleaned up session {sid}")
        # after cleanup, try to pair waiting players
        self.try_pairing()

    def cleanup_client(self, client):
        with self.lock:
            try:
                if client in self.waiting:
                    self.waiting.remove(client)
            except:
                pass
            # if in session, declare other winner
            sid = client.get('session')
            if sid and sid in self.sessions:
                session = self.sessions[sid]
                other = session['p2'] if session['p1']['mac_raw'] == client['mac_raw'] else session['p1']
                self.log(f"Client {client.get('username')} ({client.get('mac_raw')}) disconnected; declaring other winner {other['username']}")
                try:
                    send_json(other['conn'], {'type':'opponent_left','winner': other['username']})
                    other['conn'].close()
                except:
                    pass
                self.cleanup_session(sid)
            # remove from clients dict
            try:
                del self.clients[client['conn']]
            except:
                pass
        # update waiting positions after removal
        self.update_waiting_positions()

    def update_wallets_list_on_gui(self):
        # call from non-gui thread
        self.root.after(0, self.update_wallets_list)

    def normalize_mac(self, s):
        s2 = ''.join(c for c in s if c.isalnum()).upper()
        if len(s2) != 12:
            return s.upper()
        return ':'.join(s2[i:i+2] for i in range(0,12,2))

    def run(self):
        self.root.mainloop()

if __name__ == "__main__":
    gui = ServerGUI()
    gui.run()
