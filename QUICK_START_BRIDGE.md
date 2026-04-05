# Quick Start (Logger -> ConvMonitor)

## 1) ConvMonitor API server (port 5080)
```bash
cd ~/Desktop/ConvMonitor_Run
python3 server.py
```

## 2) WebSocket bridge server (port 8080)
別ターミナルで:
```bash
cd ~/Desktop/ConvMonitor_Run
python3 -m pip install websockets
python3 ws_to_heart_bridge.py
```

## 3) JINS Logger 側設定
- Host: MacのIP（例: `192.168.4.57`）
- Port: `8080`
- Path: Loggerの既定（例: `currentData`）
- 送信トグル: ON

Bridge が受信すると、`/api/heart` へ自動POSTします。
