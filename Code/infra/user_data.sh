#!/bin/bash
dnf install -y python3-pip
pip3 install "flask==3.1.*" "gunicorn==23.*"
useradd --system --no-create-home --shell /sbin/nologin eigen
mkdir -p /opt/eigen

cat > /opt/eigen/app.py <<'APPCODE'
${app_code}
APPCODE

cat > /etc/systemd/system/eigen-web.service <<'UNIT'
[Unit]
Description=Eigen-Scalers web app
After=network.target

[Service]
User=eigen
WorkingDirectory=/opt/eigen
ExecStart=/usr/bin/python3 -m gunicorn --workers 2 --bind 0.0.0.0:8080 app:app
Restart=always

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable --now eigen-web
