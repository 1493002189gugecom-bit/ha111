"""
=====================================
  🏠 OOL 智能家居 仿真系统
  模拟 Home Assistant + 交互式测试
=====================================

使用方法:
    1. 直接运行本文件: python ha_simulator.py
    2. 在终端输入命令测试: "打开挂灯", "查询挂灯状态" 等

不需要真实 Home Assistant 设备，所有设备状态在内存中模拟。
"""

import http.server
import json
import threading
import os
import sys
import time
from urllib.parse import urlparse
from datetime import datetime

# ============================================================
#  模拟设备状态（可扩展）
# ============================================================
SIMULATED_DEVICES = {
    "light.guadeng": {
        "state": "off",
        "attributes": {
            "friendly_name": "挂灯",
            "brightness": 255,
            "supported_color_modes": ["brightness"],
        },
        "last_changed": datetime.now().isoformat(),
    },
    "light.kongtiao": {
        "state": "off",
        "attributes": {
            "friendly_name": "空调",
            "brightness": 128,
            "supported_color_modes": ["brightness"],
        },
        "last_changed": datetime.now().isoformat(),
    },
}

# 中文名 → entity_id 映射
NAME_TO_ENTITY = {
    "挂灯": "light.guadeng",
    "电脑灯": "light.guadeng",
    "空调": "light.kongtiao",
}

# 操作 → HA service 映射
ACTION_TO_SERVICE = {
    "打开": "turn_on",
    "关闭": "turn_off",
    "调高": "turn_on",
    "调低": "turn_off",
    "调暗": "turn_off",
    "调亮": "turn_on",
}

# 操作日志
operation_log = []
LOG_MAX = 100


def log_operation(op_type, message):
    """记录操作日志"""
    timestamp = datetime.now().strftime("%H:%M:%S")
    entry = f"[{timestamp}] [{op_type}] {message}"
    operation_log.append(entry)
    if len(operation_log) > LOG_MAX:
        operation_log.pop(0)
    print(f"  📋 {entry}")


# ============================================================
#  Mock Home Assistant HTTP Server
# ============================================================
class MockHAHandler(http.server.BaseHTTPRequestHandler):
    """模拟 Home Assistant REST API"""

    def log_message(self, format, *args):
        """静默日志，不输出HTTP请求行"""
        pass

    def _send_json(self, data, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode())

    def _read_body(self):
        length = int(self.headers.get("Content-Length", 0))
        if length > 0:
            return json.loads(self.rfile.read(length))
        return {}

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")

        # ---- GET /api/states - 获取所有设备状态 ----
        if path == "/api/states":
            states = []
            for entity_id, info in SIMULATED_DEVICES.items():
                states.append({"entity_id": entity_id, **info})
            self._send_json(states)
            log_operation("📡", f"查询所有设备状态 ({len(states)} 个设备)")

        # ---- GET /api/states/<entity_id> - 获取单个设备状态 ----
        elif path.startswith("/api/states/"):
            entity_id = path[len("/api/states/"):]
            if entity_id in SIMULATED_DEVICES:
                self._send_json({
                    "entity_id": entity_id,
                    **SIMULATED_DEVICES[entity_id],
                })
                name = SIMULATED_DEVICES[entity_id]["attributes"]["friendly_name"]
                log_operation("📡", f"查询设备状态: {name} ({entity_id})")
            else:
                self._send_json({"error": "Entity not found"}, 404)

        # ---- GET / - Web 仪表盘 ----
        elif path == "" or path == "/":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            html = self._render_dashboard()
            self.wfile.write(html.encode("utf-8"))

        else:
            self._send_json({"error": "Not found"}, 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")

        # ---- POST /api/services/<domain>/<service> ----
        if path.startswith("/api/services/"):
            segments = path[len("/api/services/"):].split("/")
            if len(segments) == 2:
                domain, service = segments
                body = self._read_body()
                entity_id = body.get("entity_id", "")
                self._handle_service(domain, service, entity_id)
                self._send_json({"result": "ok"})
            else:
                self._send_json({"error": "Invalid path"}, 400)
        else:
            self._send_json({"error": "Not found"}, 404)

    def do_OPTIONS(self):
        """CORS 预检请求"""
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()

    def _handle_service(self, domain, service, entity_id):
        """处理设备控制请求"""
        if entity_id not in SIMULATED_DEVICES:
            log_operation("❌", f"未知设备: {entity_id}")
            return

        device = SIMULATED_DEVICES[entity_id]
        name = device["attributes"]["friendly_name"]
        old_state = device["state"]

        # 更新设备状态
        if service == "turn_on":
            device["state"] = "on"
        elif service == "turn_off":
            device["state"] = "off"
        else:
            log_operation("⚠️", f"未知服务: {service}")
            return

        device["last_changed"] = datetime.now().isoformat()

        # 操作映射回中文
        action_cn = "打开" if service == "turn_on" else "关闭"
        log_operation("🔧", f"{name} ({entity_id}): {old_state} → {device['state']}  [{action_cn}]")

    def _render_dashboard(self):
        """生成 HTML 仪表盘"""
        rows = ""
        for entity_id, info in SIMULATED_DEVICES.items():
            state = info["state"]
            name = info["attributes"]["friendly_name"]
            color = "#4CAF50" if state == "on" else "#f44336"
            status_text = "🟢 开启" if state == "on" else "🔴 关闭"
            rows += f"""
            <tr>
                <td>{name}</td>
                <td>{entity_id}</td>
                <td><span style="color:{color};font-weight:bold">{status_text}</span></td>
            </tr>"""

        log_rows = ""
        for entry in reversed(operation_log[-30:]):
            log_rows += f"<tr><td style='font-family:monospace;font-size:12px'>{entry}</td></tr>"

        return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>🏠 OOL 智能家居仿真</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
               background: #1a1a2e; color: #eee; padding: 30px; }}
        h1 {{ color: #e94560; margin-bottom: 20px; }}
        .container {{ max-width: 900px; margin: auto; }}
        .card {{ background: #16213e; border-radius: 12px; padding: 20px; margin-bottom: 20px; }}
        .card h2 {{ color: #0f3460; margin-bottom: 15px; font-size: 18px; color: #e94560; }}
        table {{ width: 100%; border-collapse: collapse; }}
        th, td {{ padding: 12px 15px; text-align: left; border-bottom: 1px solid #0f3460; }}
        th {{ color: #aaa; font-weight: normal; text-transform: uppercase; font-size: 12px; letter-spacing: 1px; }}
        .status-bar {{ background: #0f3460; padding: 10px 15px; border-radius: 8px; margin-top: 10px;
                      font-size: 14px; color: #aaa; }}
        .status-bar span {{ color: #4CAF50; }}
        .badge {{ background: #e94560; color: #fff; padding: 2px 10px; border-radius: 12px; font-size: 12px; }}
        .log-table {{ max-height: 400px; overflow-y: auto; }}
        .log-table td {{ padding: 6px 15px; }}
        .footer {{ text-align: center; color: #555; font-size: 12px; margin-top: 30px; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>🏠 OOL 智能家居仿真系统</h1>
        <div class="card">
            <h2>📊 设备状态</h2>
            <table>
                <tr><th>设备</th><th>实体 ID</th><th>状态</th></tr>
                {rows}
            </table>
            <div class="status-bar">
                🟢 仿真运行中 · 端口 18123 ·
                共 {len(SIMULATED_DEVICES)} 个设备 ·
                <span>{sum(1 for d in SIMULATED_DEVICES.values() if d['state'] == 'on')}</span> 个开启
            </div>
        </div>
        <div class="card">
            <h2>📋 操作日志</h2>
            <div class="log-table">
                <table>{log_rows}</table>
            </div>
        </div>
        <div class="footer">
            OOL Simulator · 代替真实 Home Assistant · 在终端中运行 ha_simulator.py 输入命令
        </div>
    </div>
    <script>
        // 自动刷新
        setTimeout(() => location.reload(), 3000);
    </script>
</body>
</html>"""


def start_mock_ha_server(port=18123):
    """在后台线程启动 Mock HA 服务器"""
    server = http.server.HTTPServer(("0.0.0.0", port), MockHAHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print(f"\n  🌐 Mock Home Assistant → http://localhost:{port}")
    print(f"  📊 Web 仪表盘    → http://localhost:{port}")
    return server


# ============================================================
#  模拟设备控制（直接替代 control.py）
# ============================================================
def simulate_control(intent):
    """模拟设备控制，直接操作模拟设备"""
    entity = intent.get("设备", "")
    action = intent.get("操作", "")
    entity_id = NAME_TO_ENTITY.get(entity)

    if not entity_id:
        print(f"  ❌ 未知设备: {entity}")
        return False

    service = ACTION_TO_SERVICE.get(action)
    if not service:
        print(f"  ❌ 未知操作: {action}")
        return False

    # 模拟 HA API 调用
    if entity_id not in SIMULATED_DEVICES:
        print(f"  ❌ 模拟设备不存在: {entity_id}")
        return False

    device = SIMULATED_DEVICES[entity_id]
    old_state = device["state"]

    if service == "turn_on":
        device["state"] = "on"
    elif service == "turn_off":
        device["state"] = "off"

    device["last_changed"] = datetime.now().isoformat()
    name = device["attributes"]["friendly_name"]

    icon = "💡" if "light" in entity_id else "❄️"
    print(f"\n  {icon} === 设备控制 ===")
    print(f"     设备: {name} ({entity_id})")
    print(f"     操作: {action}")
    print(f"     状态: {old_state} → {device['state']}")
    print(f"  {'✅ 控制成功' if device['state'] != old_state else '⚠️ 状态未变'}")
    return True


def simulate_query(device_name):
    """模拟设备状态查询"""
    entity_id = NAME_TO_ENTITY.get(device_name)
    if not entity_id or entity_id not in SIMULATED_DEVICES:
        print(f"  ❌ 未知设备: {device_name}")
        return None

    device = SIMULATED_DEVICES[entity_id]
    name = device["attributes"]["friendly_name"]
    state = device["state"]
    status_text = "🟢 开启" if state == "on" else "🔴 关闭"

    print(f"\n  📡 === 状态查询 ===")
    print(f"     设备: {name}")
    print(f"     状态: {status_text}")
    return device


def simulate_history():
    """模拟查看历史记录"""
    print(f"\n  📋 === 命令历史 ===")
    if not operation_log:
        print(f"     (暂无操作记录)")
        return
    for entry in operation_log[-5:]:
        print(f"    {entry}")


# ============================================================
#  交互式 CLI 测试
# ============================================================
def print_banner():
    print("""
    ╔══════════════════════════════════════════╗
    ║     🏠 OOL 智能家居 仿真测试系统         ║
    ║                                          ║
    ║  输入文字命令来测试语音控制效果           ║
    ║  输入下面命令试试：                       ║
    ║                                          ║
    ║   打开挂灯     关闭空调                   ║
    ║   查询挂灯状态  查看历史                  ║
    ║   调亮挂灯     调暗挂灯                  ║
    ║   退出                                   ║
    ╚══════════════════════════════════════════╝
    """)


def simple_intent_parse(text):
    """
    简易本地意图解析（不依赖 DeepSeek API）
    当 DeepSeek API 不可用时自动降级使用
    """
    text = text.strip()

    # 历史查询
    if text in ["历史", "历史记录", "查看历史", "最近做了什么", "查看历史记录"]:
        return {"类型": "历史"}

    # 设备识别
    device = None
    for name in NAME_TO_ENTITY:
        if name in text:
            device = name
            break

    # 操作识别（控制 vs 查询）
    if "状态" in text or "怎么样" in text or "查询" in text:
        if device:
            return {"类型": "查询", "设备": device}
        return {"错误": "未识别设备"}

    # 控制操作识别
    action = None
    for act in ["打开", "关闭", "调高", "调低", "调暗", "调亮"]:
        if act in text:
            action = act
            break

    if device and action:
        return {"类型": "控制", "设备": device, "操作": action}

    return "无效指令"


def run_interactive():
    """交互式 CLI 主循环"""
    print_banner()

    # 尝试使用 DeepSeek API
    try:
        dotenv_path = os.path.join(os.path.dirname(__file__), ".env")
        if os.path.exists(dotenv_path):
            with open(dotenv_path) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        os.environ.setdefault(k.strip(), v.strip())

        api_key = os.environ.get("DEEPSEEK_API_KEY", "")
        if api_key and api_key != "your_api_key_here":
            from LLM import get_intent
            use_deepseek = True
            print(f"  🤖 意图解析: DeepSeek API ✅")
        else:
            use_deepseek = False
            print(f"  🤖 意图解析: 本地简易解析器 (未配置 DeepSeek API)")
    except Exception:
        use_deepseek = False
        print(f"  🤖 意图解析: 本地简易解析器")

    print(f"  🌐 Mock HA: http://localhost:18123")
    print(f"  📊 仪表盘:  http://localhost:18123")
    print(f"  💡 模拟设备: {', '.join(NAME_TO_ENTITY.keys())}")
    print()

    while True:
        try:
            cmd = input("  🎤 你说 > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n\n  👋 再见主人！")
            break

        if not cmd:
            continue

        if cmd in ("退出", "exit", "quit", "q"):
            print("\n  👋 再见主人！")
            break

        if cmd in ("状态", "devices", "设备"):
            print(f"\n  📊 === 当前设备状态 ===")
            for name, eid in NAME_TO_ENTITY.items():
                if eid in SIMULATED_DEVICES:
                    d = SIMULATED_DEVICES[eid]
                    s = "🟢 开" if d["state"] == "on" else "🔴 关"
                    print(f"    {name} ({eid}): {s}")
            continue

        # --- 意图解析 ---
        print(f"\n  🔍 解析指令: 「{cmd}」")
        try:
            if use_deepseek:
                intent = get_intent(cmd)
            else:
                intent = simple_intent_parse(cmd)
        except Exception as e:
            print(f"  ⚠️ 解析失败: {e}")
            intent = simple_intent_parse(cmd)  # 降级到本地解析
            use_deepseek = False

        print(f"  📝 意图: {json.dumps(intent, ensure_ascii=False)}")

        # --- 处理意图 ---
        if intent == "无效指令" or "error" in intent:
            print(f"  🤷 无效指令，无法处理")
            continue

        intent_type = intent.get("类型", "")

        if intent_type == "控制":
            simulate_control(intent)
        elif intent_type == "查询":
            simulate_query(intent.get("设备", ""))
        elif intent_type == "历史":
            simulate_history()
        else:
            print(f"  ⚠️ 未知意图类型: {intent_type}")

        print()


# ============================================================
#  主入口
# ============================================================
if __name__ == "__main__":
    print("""
    ╔══════════════════════════════════════════╗
    ║     🏠 OOL 智能家居 仿真系统 启动中...   ║
    ╚══════════════════════════════════════════╝
    """)

    # 启动 Mock HA 服务器
    server = start_mock_ha_server(18123)

    try:
        run_interactive()
    finally:
        server.shutdown()
        print("\n  🛑 仿真系统已关闭\n")
