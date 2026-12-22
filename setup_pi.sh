#!/usr/bin/env bash
# Luke.exe setup for Raspberry Pi OS. Run from inside the bot folder:
#   bash setup_pi.sh
# Safe to run again. Never prints your token.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
BOT_DIR="$PWD"
BOT_USER="$(id -un)"
SERVICE=luke-exe

stop() { echo; echo "STOPPED: $1"; exit 1; }

[ "$BOT_USER" != root ] || stop "Run this without sudo. It asks for sudo when it needs it."
[ -f Main.py ] || stop "Main.py isn't here. Put setup_pi.sh inside the luke.exe folder and run it there."
[ -f .env ] || stop "The .env file is missing. Copy it over from your PC (it's hidden on the Pi: press Ctrl+H in the file manager)."
grep -Eq '^[[:space:]]*(export[[:space:]]+)?DISCORD_TOKEN[[:space:]]*=[[:space:]]*[^[:space:]]' .env || stop "DISCORD_TOKEN is missing or empty in .env."
[ -f requirements.txt ] || stop "requirements.txt is missing."
case "$BOT_DIR" in *[[:space:]%]*) stop "The folder path has a space or % in it. Move the bot to $HOME/luke.exe.";; esac
case "$BOT_DIR" in /media/*|/mnt/*) stop "Copy the folder off the USB stick to $HOME/luke.exe first.";; esac

echo "1/4 Installing system packages..."
sudo apt-get update
sudo apt-get install -y python3-venv python3-dev build-essential libffi-dev fonts-liberation

echo "2/4 Adding fonts (the bot asks for Windows' Arial)..."
mkdir -p "$HOME/.local/share/fonts"
SRC="$(dirname "$(find /usr/share/fonts -name LiberationSans-Regular.ttf | head -n1)")"
ln -sf "$SRC/LiberationSans-Regular.ttf" "$HOME/.local/share/fonts/arial.ttf"
ln -sf "$SRC/LiberationSans-Bold.ttf" "$HOME/.local/share/fonts/arialbd.ttf"

echo "3/4 Installing the bot's Python packages (this can take a while)..."
chmod 600 .env
python3 -m venv .venv-pi
.venv-pi/bin/python -m pip install --upgrade pip
.venv-pi/bin/python -m pip install -r requirements.txt
# Python 3.13 dropped a module that Discord libraries can need
.venv-pi/bin/python -m pip install 'audioop-lts; python_version >= "3.13"'

echo "4/4 Making it start by itself..."
sudo tee /etc/systemd/system/$SERVICE.service >/dev/null <<UNIT
[Unit]
Description=Luke.exe Discord bot
Wants=network-online.target
After=network-online.target
StartLimitIntervalSec=0

[Service]
User=$BOT_USER
WorkingDirectory=$BOT_DIR
ExecStart=$BOT_DIR/.venv-pi/bin/python -u Main.py
Restart=always
RestartSec=15

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable $SERVICE
sudo systemctl restart $SERVICE
sleep 20
if [ "$(systemctl is-active $SERVICE)" = active ] && [ "$(systemctl show -p NRestarts --value $SERVICE)" = 0 ]; then
  echo; echo "The bot is running and will start on its own after a reboot. Check that it's online in Discord."
else
  echo; echo "The bot didn't stay up. Here's the end of its log:"
  sudo journalctl -u $SERVICE -n 40 --no-pager
  exit 1
fi
echo "Live log:  journalctl -u $SERVICE -f"
echo "Restart:   sudo systemctl restart $SERVICE"
echo "Stop:      sudo systemctl stop $SERVICE"
