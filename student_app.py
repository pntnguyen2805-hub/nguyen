import tkinter as tk
from tkinter import messagebox
import socket
import threading
import json
import os
import struct
import time
import webbrowser
import subprocess

# Đọc cấu hình từ file config.json cùng thư mục (nếu có)
CONFIG_FILE = "config.json"
DEFAULT_CONFIG = {
    "teacher_ip": "192.168.1.8",
    "port": 9999,
    "pc_name": "PC01"
}

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                return {**DEFAULT_CONFIG, **cfg}
        except Exception:
            pass
    else:
        # Tự động tạo file config.json mẫu lần đầu chạy
        hostname = socket.gethostname().upper()
        cfg = DEFAULT_CONFIG.copy()
        if hostname.startswith("PC"):
            cfg["pc_name"] = hostname
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=4)
        return cfg
    return DEFAULT_CONFIG

class LabStudentAgent:
    def __init__(self, root):
        self.root = root
        self.root.withdraw()  # Chạy ngầm ở nền
        self.cfg = load_config()
        self.lock_win = None
        threading.Thread(target=self.connect_loop, daemon=True).start()

    def recv_exact(self, sock, n):
        data = bytearray()
        while len(data) < n:
            packet = sock.recv(n - len(data))
            if not packet:
                return None
            data.extend(packet)
        return bytes(data)

    def connect_loop(self):
        while True:
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.connect((self.cfg["teacher_ip"], int(self.cfg["port"])))
                hello = json.dumps({"pc_name": self.cfg["pc_name"]}).encode("utf-8")
                sock.sendall(hello)

                while True:
                    raw_len = self.recv_exact(sock, 4)
                    if not raw_len:
                        break
                    msg_len = struct.unpack("!I", raw_len)[0]
                    raw_msg = self.recv_exact(sock, msg_len)
                    if not raw_msg:
                        break
                    cmd = json.loads(raw_msg.decode("utf-8"))
                    action = cmd.get("action")

                    if action == "LOCK":
                        self.root.after(0, self.lock_screen)
                    elif action == "UNLOCK":
                        self.root.after(0, self.unlock_screen)
                    elif action == "MSG":
                        text = cmd.get("text", "")
                        self.root.after(0, lambda t=text: messagebox.showinfo("Thông báo từ Giáo viên", t))
                    elif action == "URL":
                        url = cmd.get("url", "")
                        if url:
                            webbrowser.open(url)
                    elif action == "FILE":
                        raw_flen = self.recv_exact(sock, 8)
                        flen = struct.unpack("!Q", raw_flen)[0]
                        file_data = self.recv_exact(sock, flen)
                        save_dir = os.path.join(os.path.expanduser("~"), "Desktop", "BaiTap_GiaoVien")
                        os.makedirs(save_dir, exist_ok=True)
                        save_path = os.path.join(save_dir, cmd.get("filename", "tailieu.dat"))
                        with open(save_path, "wb") as f:
                            f.write(file_data)
                        self.root.after(0, lambda p=save_path: messagebox.showinfo("Nhận tệp mới", f"Giáo viên đã gửi tệp vào:\n{p}"))
                    elif action == "SHUTDOWN":
                        subprocess.run(["shutdown", "/s", "/t", "5"], shell=True)
            except Exception:
                time.sleep(5)

    def lock_screen(self):
        if self.lock_win is not None:
            return
        self.lock_win = tk.Toplevel(self.root)
        self.lock_win.attributes("-fullscreen", True)
        self.lock_win.attributes("-topmost", True)
        self.lock_win.configure(bg="#0f172a")
        self.lock_win.protocol("WM_DELETE_WINDOW", lambda: None)

        lbl = tk.Label(
            self.lock_win,
            text="🔒 MÀN HÌNH ĐANG KHÓA\n\nCác em hãy chú ý nghe Giáo viên hướng dẫn!",
            font=("Segoe UI", 28, "bold"),
            fg="#f8fafc", bg="#0f172a"
        )
        lbl.pack(expand=True)

    def unlock_screen(self):
        if self.lock_win is not None:
            self.lock_win.destroy()
            self.lock_win = None

if __name__ == "__main__":
    root = tk.Tk()
    app = LabStudentAgent(root)
    root.mainloop()
