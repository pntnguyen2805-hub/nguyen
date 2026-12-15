import tkinter as tk
from tkinter import messagebox, simpledialog, filedialog
import socket
import threading
import json
import os
import struct
import time

# Cấu hình mặc định cho phòng máy 40-45 máy
NUM_PCS = 45
PORT = 9999
clients = {}  # {pc_name: (conn, addr)}
clients_lock = threading.Lock()

class LabManagerTeacher:
    def __init__(self, root):
        self.root = root
        self.root.title("Quản Lý Phòng Máy - Giáo Viên (45 Máy)")
        self.root.geometry("1150x700")
        self.root.configure(bg="#f0f4f8")

        self.pc_buttons = {}
        self.selected_pcs = set()
        self.server_running = True

        self.setup_ui()
        threading.Thread(target=self.start_server, daemon=True).start()

    def setup_ui(self):
        # Thanh công cụ phía trên
        toolbar = tk.Frame(self.root, bg="#1e293b", height=65, padx=10, pady=10)
        toolbar.pack(fill=tk.X)

        btn_style = {"font": ("Segoe UI", 10, "bold"), "fg": "white", "bd": 0, "padx": 12, "pady": 6, "cursor": "hand2"}

        tk.Button(toolbar, text="✔ Chọn Tất Cả", bg="#3b82f6", command=self.select_all, **btn_style).pack(side=tk.LEFT, padx=4)
        tk.Button(toolbar, text="✖ Bỏ Chọn", bg="#64748b", command=self.deselect_all, **btn_style).pack(side=tk.LEFT, padx=4)
        
        tk.Frame(toolbar, width=2, bg="#475569").pack(side=tk.LEFT, fill=tk.Y, padx=8)

        tk.Button(toolbar, text="🔒 Khóa Màn Hình", bg="#ef4444", command=lambda: self.send_cmd("LOCK"), **btn_style).pack(side=tk.LEFT, padx=4)
        tk.Button(toolbar, text="🔓 Mở Khóa", bg="#10b981", command=lambda: self.send_cmd("UNLOCK"), **btn_style).pack(side=tk.LEFT, padx=4)
        tk.Button(toolbar, text="💬 Gửi Tin Nhắn", bg="#8b5cf6", command=self.send_message, **btn_style).pack(side=tk.LEFT, padx=4)
        tk.Button(toolbar, text="🌐 Mở Web", bg="#0ea5e9", command=self.open_website, **btn_style).pack(side=tk.LEFT, padx=4)
        tk.Button(toolbar, text="📂 Gửi Tệp", bg="#f59e0b", command=self.send_file, **btn_style).pack(side=tk.LEFT, padx=4)
        tk.Button(toolbar, text="⏻ Tắt Máy", bg="#dc2626", command=self.shutdown_pcs, **btn_style).pack(side=tk.LEFT, padx=4)

        # Thanh thông tin IP Giáo viên
        info_bar = tk.Frame(self.root, bg="#e2e8f0", pady=6, padx=15)
        info_bar.pack(fill=tk.X)
        local_ip = self.get_local_ip()
        self.status_label = tk.Label(
            info_bar, 
            text=f"IP Máy Giáo Viên: {local_ip} | Cổng: {PORT} | Đang trực tuyến: 0/{NUM_PCS} máy",
            font=("Segoe UI", 10, "bold"), bg="#e2e8f0", fg="#0f172a"
        )
        self.status_label.pack(side=tk.LEFT)

        # Lưới hiển thị 45 máy (9 cột x 5 hàng)
        grid_frame = tk.Frame(self.root, bg="#f0f4f8", padx=15, pady=15)
        grid_frame.pack(fill=tk.BOTH, expand=True)

        cols = 9
        for i in range(1, NUM_PCS + 1):
            pc_name = f"PC{i:02d}"
            r = (i - 1) // cols
            c = (i - 1) % cols

            btn = tk.Button(
                grid_frame,
                text=f"🖥\n{pc_name}\n(Offline)",
                font=("Segoe UI", 9, "bold"),
                width=12, height=4,
                bg="#cbd5e1", fg="#475569",
                relief=tk.RAISED, bd=2,
                command=lambda name=pc_name: self.toggle_select(name)
            )
            btn.grid(row=r, column=c, padx=6, pady=6, sticky="nsew")
            self.pc_buttons[pc_name] = btn

        for c in range(cols):
            grid_frame.columnconfigure(c, weight=1)
        for r in range((NUM_PCS + cols - 1) // cols):
            grid_frame.rowconfigure(r, weight=1)

    def get_local_ip(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return "127.0.0.1"

    def toggle_select(self, pc_name):
        if pc_name in self.selected_pcs:
            self.selected_pcs.remove(pc_name)
        else:
            self.selected_pcs.add(pc_name)
        self.refresh_pc_ui(pc_name)

    def select_all(self):
        with clients_lock:
            self.selected_pcs = set(clients.keys())
        for pc in self.pc_buttons:
            self.refresh_pc_ui(pc)

    def deselect_all(self):
        self.selected_pcs.clear()
        for pc in self.pc_buttons:
            self.refresh_pc_ui(pc)

    def refresh_pc_ui(self, pc_name):
        btn = self.pc_buttons.get(pc_name)
        if not btn:
            return
        with clients_lock:
            online = pc_name in clients
        selected = pc_name in self.selected_pcs

        if online:
            bg = "#2563eb" if selected else "#22c55e"
            fg = "white"
            status = "Đã chọn" if selected else "Online"
        else:
            bg = "#94a3b8" if selected else "#cbd5e1"
            fg = "white" if selected else "#475569"
            status = "Offline"

        btn.config(text=f"🖥\n{pc_name}\n({status})", bg=bg, fg=fg)

    def update_status_bar(self):
        with clients_lock:
            count = len(clients)
        local_ip = self.get_local_ip()
        self.status_label.config(
            text=f"IP Máy Giáo Viên: {local_ip} | Cổng: {PORT} | Đang trực tuyến: {count}/{NUM_PCS} máy | Đang chọn: {len(self.selected_pcs)}"
        )

    def start_server(self):
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("0.0.0.0", PORT))
        server.listen(60)
        while self.server_running:
            try:
                conn, addr = server.accept()
                threading.Thread(target=self.handle_client, args=(conn, addr), daemon=True).start()
            except Exception:
                break

    def handle_client(self, conn, addr):
        pc_name = None
        try:
            data = conn.recv(1024).decode("utf-8").strip()
            info = json.loads(data)
            pc_name = info.get("pc_name", "").upper()
            if pc_name in self.pc_buttons:
                with clients_lock:
                    clients[pc_name] = (conn, addr)
                self.root.after(0, lambda: [self.refresh_pc_ui(pc_name), self.update_status_bar()])
                while True:
                    ping = conn.recv(1024)
                    if not ping:
                        break
        except Exception:
            pass
        finally:
            if pc_name:
                with clients_lock:
                    if pc_name in clients and clients[pc_name][0] == conn:
                        del clients[pc_name]
                self.selected_pcs.discard(pc_name)
                self.root.after(0, lambda: [self.refresh_pc_ui(pc_name), self.update_status_bar()])
            try:
                conn.close()
            except Exception:
                pass

    def get_targets(self):
        with clients_lock:
            if self.selected_pcs:
                return [pc for pc in self.selected_pcs if pc in clients]
            return list(clients.keys())

    def send_packet(self, conn, payload_dict, raw_bytes=b""):
        header = json.dumps(payload_dict).encode("utf-8")
        conn.sendall(struct.pack("!I", len(header)) + header)
        if raw_bytes:
            conn.sendall(struct.pack("!Q", len(raw_bytes)) + raw_bytes)

    def send_cmd(self, action, extra=None):
        targets = self.get_targets()
        if not targets:
            messagebox.showwarning("Thông báo", "Chưa có máy học sinh nào trực tuyến!")
            return
        payload = {"action": action}
        if extra:
            payload.update(extra)
        with clients_lock:
            for pc in targets:
                try:
                    self.send_packet(clients[pc][0], payload)
                except Exception:
                    pass

    def send_message(self):
        msg = simpledialog.askstring("Gửi Tin Nhắn", "Nhập nội dung thông báo gửi tới học sinh:")
        if msg:
            self.send_cmd("MSG", {"text": msg})

    def open_website(self):
        url = simpledialog.askstring("Mở Trang Web", "Nhập đường dẫn (VD: https://hanhtrangso.nxbgd.vn):")
        if url:
            if not url.startswith("http"):
                url = "https://" + url
            self.send_cmd("URL", {"url": url})

    def send_file(self):
        filepath = filedialog.askopenfilename(title="Chọn tệp gửi tới máy học sinh")
        if not filepath:
            return
        filename = os.path.basename(filepath)
        with open(filepath, "rb") as f:
            file_bytes = f.read()
        targets = self.get_targets()
        if not targets:
            messagebox.showwarning("Thông báo", "Chưa có máy học sinh nào trực tuyến!")
            return
        with clients_lock:
            for pc in targets:
                try:
                    self.send_packet(clients[pc][0], {"action": "FILE", "filename": filename}, file_bytes)
                except Exception:
                    pass
        messagebox.showinfo("Hoàn tất", f"Đã gửi tệp '{filename}' tới {len(targets)} máy.")

    def shutdown_pcs(self):
        targets = self.get_targets()
        if not targets:
            return
        if messagebox.askyesno("Xác nhận", f"Tắt nguồn {len(targets)} máy học sinh đã chọn?"):
            self.send_cmd("SHUTDOWN")

if __name__ == "__main__":
    root = tk.Tk()
    app = LabManagerTeacher(root)
    root.mainloop()
