import os
import socket
import time

from flask import Flask

app = Flask(__name__)

SERVER_NAME = socket.gethostname()
SERVER_IP = socket.gethostbyname(SERVER_NAME)
STARTED = time.time()


def find_zone(ip):
    if not ip.startswith("10.73.42."):
        return "local test (not on AWS)"
    last = int(ip.split(".")[-1])
    if last < 64:
        return "ap-south-1a"
    return "ap-south-1b"


ZONE = find_zone(SERVER_IP)


def do_work():
    total = 0
    for i in range(300000):
        total = total + i * i
    return total


def busy_percent():
    load = getattr(os, "getloadavg", lambda: (0, 0, 0))()[0]
    return min(100, round(load / (os.cpu_count() or 1) * 100))


@app.route("/")
def home():
    start = time.time()
    do_work()
    ms = (time.time() - start) * 1000
    busy = busy_percent()
    bar = "&#9608;" * max(1, busy // 10)
    return f"""
    <meta http-equiv="refresh" content="2">
    <div style="text-align:center; font-size:28px; margin-top:80px;">
    <h1>Eigen-Scalers</h1>
    <p>Server: {SERVER_NAME}</p>
    <p>IP: {SERVER_IP}</p>
    <p>Zone: {ZONE}</p>
    <p>Work time: {ms:.1f} ms</p>
    <p>Up for: {int(time.time() - STARTED)} s</p>
    <p>Busy: {bar} {busy}%</p>
    </div>
    """


@app.route("/health")
def health():
    return "ok"
