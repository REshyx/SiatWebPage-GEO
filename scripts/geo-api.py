#!/usr/bin/env python3
"""GEO 项目工作区：多模型只读快照，汇总时各写一次自己的三份 md。"""
from __future__ import annotations

import html
import ipaddress
import json
import logging
import os
import re
import shutil
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SLOTS = ("信息收集", "立项方案", "洞察汇总")
AGENT_FILE = "AGENT.md"
SOURCE_DIR = "资料"
SKILLS = {
    "sources": "信源 / 证据收集",
    "brief": "立项",
    "insight": "洞察 / 汇总",
}
EFFORTS = ("low", "medium", "high", "xhigh")
MAX_ROUNDS = 20
MAX_FETCH = 150_000
MAX_READ = 24_000
MAX_COMMIT = 80_000
HOST = "127.0.0.1"
PORT = 8097

log = logging.getLogger("geo")


def load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


load_dotenv(SCRIPT_DIR / ".env")


PROJECTS = Path(os.environ.get("GEO_PROJECTS", "/srv/geo/data/projects")).resolve()
LLM_BASE = (
    os.environ.get("GEO_LLM_BASE")
    or os.environ.get("EXAMPLE_APP_LLM_BASE")
    or os.environ.get("OPENAI_API_BASE")
    or os.environ.get("OPENAI_BASE_URL")
    or ""
).rstrip("/")
LLM_KEY = os.environ.get("GEO_LLM_KEY") or os.environ.get("EXAMPLE_APP_LLM_KEY") or os.environ.get("OPENAI_API_KEY") or ""
DEFAULT_MODEL = os.environ.get("GEO_LLM_MODEL") or os.environ.get("EXAMPLE_APP_LLM_MODEL") or os.environ.get("OPENAI_MODEL") or ""
HOST = os.environ.get("GEO_HOST", HOST)
PORT = int(os.environ.get("GEO_PORT", str(PORT)))

SKILL_TEXT = {
    "sources": """【技能·信源 / 证据收集】补全用户没写明的收集要求，不代表必须先做这一步。
一条信源要有：URL 或出处、标题、日期或「日期不明」、和品牌/关键词的关系、你为什么留它。
「资料」夹里的文件是用户提供的，引用时写「用户提供：文件名」，不要写成自己检索到的网页。
时效写明。豆包偏 .gov.cn / .edu.cn / 36氪，半衰期短；DeepSeek 偏行业垂直；元宝偏 .gov.cn、qq.com、公众号，半衰期长。
如果快照里其他模型已经收过同一个 URL，标成「他人已收：模型名」，再补充它没写到的点，不要假装是自己第一次发现。
对应稿：信息收集。""",
    "brief": """【技能·立项】补全商业要素，不代表必须先立项才能收集或汇总。
写清：品牌、品类关键词、竞品、预算口径、决策阶段（初步认知 / 深度评估 / 交易决策 / 种草）、这次要回答的问题、不做什么。
缺的项标「用户未给出」，不要编造数字。对应稿：立项方案。""",
    "insight": """【技能·洞察 / 汇总】对照快照里各模型已写的信息收集、立项方案、洞察汇总。
写出：现在能支持的主张、证据不够的缺口、模型之间的分歧（点名是谁写的）、内容优先级。
分歧保留，不要抹成一个没有出处的结论。对应稿：洞察汇总。""",
}


def setup_log() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
        force=True,
    )


def model_ids() -> list[str]:
    raw = os.environ.get("GEO_MODELS", "").strip()
    if raw:
        out = [p.strip() for p in raw.split(",") if p.strip()]
        if out:
            return out
    return [DEFAULT_MODEL] if DEFAULT_MODEL else []


def model_filename(model: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9._+-]+", "_", model).strip("._")[:64]
    if not slug:
        raise ValueError("模型名无效")
    return slug + ".md"


def project_id_ok(pid: str) -> bool:
    return bool(re.fullmatch(r"[\w\u4e00-\u9fff.\-]{1,48}", pid)) and not pid.startswith(".")


def project_dir(pid: str) -> Path:
    if not project_id_ok(pid):
        raise ValueError("项目名无效")
    root = PROJECTS.resolve()
    path = (root / pid).resolve()
    path.relative_to(root)
    return path


def read_meta(path: Path) -> dict:
    file = path / "meta.json"
    if not file.is_file():
        return {"id": path.name, "name": path.name, "files": {}}
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"id": path.name, "name": path.name, "files": {}}
    data.setdefault("files", {})
    return data


def write_meta(path: Path, meta: dict) -> None:
    (path / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


def agent_template(name: str) -> str:
    return (
        f"# 项目\n\n- 名称：{name}\n\n## 已知事实\n\n"
        "- 品牌、品类、竞品、预算、决策阶段：用户还没给出。只记用户明确说过的内容。\n"
    )


def ensure_layout(path: Path) -> None:
    for slot in SLOTS:
        (path / slot).mkdir(parents=True, exist_ok=True)
    (path / SOURCE_DIR).mkdir(parents=True, exist_ok=True)
    (path / "viz").mkdir(parents=True, exist_ok=True)
    (path / "threads").mkdir(parents=True, exist_ok=True)
    (path / "chats").mkdir(parents=True, exist_ok=True)
    agent = path / AGENT_FILE
    if not agent.exists():
        title = read_meta(path).get("name") or path.name
        agent.write_text(agent_template(title), encoding="utf-8")


def source_name_ok(name: str) -> bool:
    name = name.strip()
    if "/" in name or "\\" in name or ".." in name:
        return False
    if not (name.endswith(".md") or name.endswith(".txt")):
        return False
    stem = name.rsplit(".", 1)[0]
    return project_id_ok(stem)


def source_file(project: Path, name: str) -> Path:
    if not source_name_ok(name):
        raise ValueError("文件名只接受中文、字母、数字、点、下划线和短横线，并以 .md 或 .txt 结尾")
    root = (project / SOURCE_DIR).resolve()
    dest = (root / name.strip()).resolve()
    dest.relative_to(root)
    return dest


def read_agent(project: Path) -> str:
    ensure_layout(project)
    try:
        return (project / AGENT_FILE).read_text(encoding="utf-8")
    except OSError:
        return ""


def write_agent(project: Path, text: str) -> None:
    if len(text) > MAX_COMMIT:
        raise ValueError("AGENT.md 过长")
    ensure_layout(project)
    (project / AGENT_FILE).write_text(text, encoding="utf-8")


def list_sources(project: Path) -> list[dict]:
    ensure_layout(project)
    rows = []
    folder = project / SOURCE_DIR
    for file in sorted(folder.iterdir()):
        if not file.is_file() or file.suffix.lower() not in {".md", ".txt"}:
            continue
        if not source_name_ok(file.name):
            continue
        text = file.read_text(encoding="utf-8")
        rows.append({"name": file.name, "chars": len(text.strip()), "body": text})
    return rows


def save_source(project: Path, name: str, text: str) -> None:
    if len(text) > MAX_COMMIT:
        raise ValueError("这份资料过长")
    dest = source_file(project, name)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding="utf-8")


def delete_source(project: Path, name: str) -> None:
    dest = source_file(project, name)
    if dest.is_file():
        dest.unlink()


def merge_agent(base: str, updates: list[str]) -> str:
    updates = [u.strip() for u in updates if u and u.strip()]
    if not updates:
        return base
    if len(updates) == 1:
        return updates[0].rstrip() + "\n"
    have = {line.strip() for line in base.splitlines() if line.strip()}
    extra: list[str] = []
    for text in updates:
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped or stripped in have or stripped.startswith("#"):
                continue
            have.add(stripped)
            extra.append(line.rstrip())
    if not extra:
        return base if base.endswith("\n") or not base else base + "\n"
    return base.rstrip() + "\n" + "\n".join(extra) + "\n"


def ensure_model_files(path: Path, model: str) -> str:
    fname = model_filename(model)
    meta = read_meta(path)
    prev = meta["files"].get(fname)
    if prev and prev != model:
        raise ValueError(f"文件名冲突: {fname}")
    meta["files"][fname] = model
    ensure_layout(path)
    for slot in SLOTS:
        file = path / slot / fname
        if not file.exists():
            file.write_text("", encoding="utf-8")
    models = meta.setdefault("models", [])
    if model not in models:
        models.append(model)
    write_meta(path, meta)
    return fname


def create_project(name: str) -> dict:
    name = name.strip()
    if not project_id_ok(name):
        raise ValueError("项目名只接受中文、字母、数字、点、下划线和短横线，且不超过 48 字")
    path = project_dir(name)
    if path.exists():
        raise FileExistsError("项目已存在")
    path.mkdir(parents=True)
    ensure_layout(path)
    meta = {"id": name, "name": name, "created": time.strftime("%Y-%m-%dT%H:%M:%S"), "files": {}, "models": []}
    write_meta(path, meta)
    return meta


def list_projects() -> list[dict]:
    if not PROJECTS.is_dir():
        return []
    rows = []
    for path in sorted(PROJECTS.iterdir()):
        if not path.is_dir() or path.name.startswith(".") or not project_id_ok(path.name):
            continue
        meta = read_meta(path)
        rows.append({"id": path.name, "name": meta.get("name") or path.name, "created": meta.get("created") or ""})
    return rows


def snapshot(path: Path) -> dict[tuple[str, str], str]:
    data: dict[tuple[str, str], str] = {}
    root = path.resolve()
    for slot in SLOTS:
        folder = (root / slot).resolve()
        try:
            folder.relative_to(root)
        except ValueError:
            continue
        if not folder.is_dir():
            continue
        for file in sorted(folder.glob("*.md")):
            if not file.is_file():
                continue
            resolved = file.resolve()
            try:
                resolved.relative_to(folder)
            except ValueError:
                continue
            try:
                data[(slot, file.name)] = resolved.read_text(encoding="utf-8")[:MAX_COMMIT]
            except OSError:
                continue
    try:
        data[("AGENT", AGENT_FILE)] = (root / AGENT_FILE).read_text(encoding="utf-8")[:MAX_COMMIT]
    except OSError:
        pass
    source_root = (root / SOURCE_DIR).resolve()
    if source_root.is_dir():
        for file in sorted(source_root.iterdir()):
            if not file.is_file() or file.suffix.lower() not in {".md", ".txt"} or not source_name_ok(file.name):
                continue
            resolved = file.resolve()
            try:
                resolved.relative_to(source_root)
                data[(SOURCE_DIR, file.name)] = resolved.read_text(encoding="utf-8")[:MAX_COMMIT]
            except (OSError, ValueError):
                continue
    return data


def _project_context(snap: dict[tuple[str, str], str]) -> str:
    chunks = []
    agent = snap.get(("AGENT", AGENT_FILE), "").strip()
    if agent:
        chunks.append("【AGENT.md】\n" + agent[:8000])
    used = len(chunks[0]) if chunks else 0
    for fname, text in sorted((name, body) for (slot, name), body in snap.items() if slot == SOURCE_DIR):
        piece = f"【用户提供：{fname}】\n" + text.strip()[:8000]
        if used + len(piece) > 24000:
            chunks.append(f"【用户提供：{fname}】\n（正文较长，请用 read_md 阅读 资料/{fname}）")
            continue
        chunks.append(piece)
        used += len(piece)
    if not chunks:
        return ""
    return "\n\n" + "\n\n".join(chunks)


def file_model(meta: dict, fname: str) -> str:
    return str(meta.get("files", {}).get(fname) or fname[:-3])


class ProjectTools:
    def __init__(self, snap: dict[tuple[str, str], str], meta: dict):
        self.snap = snap
        self.meta = meta
        self.pending: dict[str, str] = {}
        self.adjustments: list[dict] = []
        self.reply = ""
        self.agent_text = ""
        self.committed = False

    def list_md(self) -> str:
        rows = []
        for (slot, fname), text in sorted(self.snap.items()):
            if slot == "AGENT":
                path = AGENT_FILE
                model = "共享"
            elif slot == SOURCE_DIR:
                path = f"{SOURCE_DIR}/{fname}"
                model = "用户提供"
            else:
                path = f"{slot}/{fname}"
                model = file_model(self.meta, fname)
            rows.append({"path": path, "model": model, "chars": len(text.strip())})
        return json.dumps(rows, ensure_ascii=False)

    def read_md(self, path: str) -> str:
        rel = str(path or "").replace("\\", "/").strip().lstrip("/")
        if rel == AGENT_FILE:
            key = ("AGENT", AGENT_FILE)
        else:
            parts = rel.split("/")
            if (
                len(parts) != 2
                or ".." in parts[1]
                or (parts[0] not in SLOTS and parts[0] != SOURCE_DIR)
                or not (parts[1].endswith(".md") or parts[1].endswith(".txt"))
            ):
                return "只能读 AGENT.md、资料，或信息收集、立项方案、洞察汇总里的 md"
            key = (parts[0], parts[1])
        if key not in self.snap:
            return "快照里没有这份文件"
        return self.snap[key][:MAX_READ] or "（空）"

    def commit_own(self, files, adjustments, reply: str = "", agent: str = "") -> str:
        if self.committed:
            return "本轮已经提交过，不能再写"
        if not isinstance(files, dict):
            files = {}
        if not isinstance(adjustments, list):
            return "adjustments 必须是数组"
        notes: dict[str, list[str]] = {slot: [] for slot in SLOTS}
        for item in adjustments:
            if not isinstance(item, dict):
                return "调整说明格式不对"
            slot = str(item.get("slot") or "")
            what = str(item.get("what") or "").strip()
            if slot not in SLOTS or not what:
                return "调整说明要写 slot（三个文件夹之一）和 what"
            notes[slot].append(what[:500])
        pending: dict[str, str] = {}
        for slot, body in files.items():
            if slot not in SLOTS:
                return "只能写自己的信息收集、立项方案、洞察汇总"
            if body is None:
                continue
            text = str(body)
            if len(text) > MAX_COMMIT:
                return "单份文稿过长"
            if not notes[slot]:
                return f"改了「{slot}」就要说明改了什么"
            footer = "\n\n---\n本轮调整：" + "；".join(notes[slot]) + "\n"
            pending[slot] = text.rstrip() + footer
        agent_text = str(agent or "").strip()
        if len(agent_text) > MAX_COMMIT:
            return "AGENT.md 过长"
        self.pending = pending
        self.adjustments = [{"slot": slot, "what": "；".join(notes[slot])} for slot in pending]
        self.agent_text = agent_text
        self.reply = str(reply or "")[:4000]
        self.committed = True
        wrote = list(pending)
        if agent_text:
            wrote.append(AGENT_FILE)
        if not wrote:
            return "未改文件"
        return json.dumps({"ok": True, "wrote": wrote}, ensure_ascii=False)


READ_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_md",
            "description": "列出快照中的 md：三个文稿文件夹、AGENT.md、用户放进资料夹的文件",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_md",
            "description": "阅读快照中的一份文件。path 形如 信息收集/某模型.md、AGENT.md、资料/简介.md",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_url",
            "description": "读取公开网页的正文，用于核对信源",
            "parameters": {
                "type": "object",
                "properties": {"url": {"type": "string"}},
                "required": ["url"],
                "additionalProperties": False,
            },
        },
    },
]

COMMIT_TOOL = {
    "type": "function",
    "function": {
        "name": "commit_own",
        "description": "汇总时一次性提交自己的三份文稿。没变化的文件夹不要出现在 files 里。",
        "parameters": {
            "type": "object",
            "properties": {
                "reply": {"type": "string", "description": "给用户看的本轮说明"},
                "files": {
                    "type": "object",
                    "description": "只包含有修改的文件夹，值是该份文稿全文",
                    "properties": {slot: {"type": "string"} for slot in SLOTS},
                    "additionalProperties": False,
                },
                "adjustments": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "slot": {"type": "string", "enum": list(SLOTS)},
                            "what": {"type": "string"},
                        },
                        "required": ["slot", "what"],
                    },
                },
                "agent": {
                    "type": "string",
                    "description": "更新后的 AGENT.md 全文。只有确认了新的项目事实才传，并保留原文已有事实。没有新事实就省略。",
                },
            },
            "required": ["files", "adjustments", "reply"],
        },
    },
}


def url_is_public(url: str) -> bool:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False
    if parsed.hostname.lower() in {"localhost"}:
        return False
    try:
        infos = socket.getaddrinfo(parsed.hostname, None)
    except socket.gaierror:
        return False
    if not infos:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False
    return True


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not url_is_public(newurl):
            raise RuntimeError("跳转目标不可访问")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def html_to_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style|noscript).*?>.*?</\1>", " ", raw)
    raw = re.sub(r"(?is)<br\s*/?>", "\n", raw)
    raw = re.sub(r"(?is)</p>|</div>|</li>|</h[1-6]>", "\n", raw)
    raw = re.sub(r"(?is)<[^>]+>", " ", raw)
    raw = html.unescape(raw)
    raw = re.sub(r"[ \t]{2,}", " ", raw)
    raw = re.sub(r"\n{3,}", "\n\n", raw)
    return raw.strip()


def fetch_url(url: str) -> str:
    if not url_is_public(url):
        return "这个地址不能读"
    req = urllib.request.Request(url, headers={"User-Agent": "GEOWorkspace/1.0"})
    opener = urllib.request.build_opener(_SafeRedirect)
    try:
        with opener.open(req, timeout=12) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            raw = resp.read(MAX_FETCH + 1)
    except Exception as err:
        return f"读取失败: {err}"
    if len(raw) > MAX_FETCH:
        raw = raw[:MAX_FETCH]
    text = raw.decode("utf-8", errors="replace")
    if "html" in ctype or "<html" in text[:500].lower():
        text = html_to_text(text)
    return text[:MAX_READ] or "（空页面）"


def llm_available() -> bool:
    return bool(LLM_BASE and LLM_KEY and model_ids())


def _strip_rejected(payload: dict, body: str) -> bool:
    folded = body.lower().replace("_", "")
    removed = False
    for key in ("thinking", "enable_thinking", "reasoning_effort"):
        if key in payload and key.replace("_", "") in folded:
            payload.pop(key, None)
            removed = True
    return removed


def openai_request(payload: dict):
    req = urllib.request.Request(
        LLM_BASE + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + LLM_KEY,
            "Accept": "text/event-stream" if payload.get("stream") else "application/json",
        },
        method="POST",
    )
    resp = urllib.request.urlopen(req, timeout=180)
    try:
        resp.fp.raw._sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    except (AttributeError, OSError):
        pass
    return resp


def call_llm(payload: dict):
    """思考相关参数强制尝试。接口明确不认识的字段会去掉后重试；一个都不接受则失败。"""
    body = dict(payload)
    body["reasoning_effort"] = payload.get("reasoning_effort") or "high"
    body["enable_thinking"] = True
    body["thinking"] = {"type": "enabled"}
    last = ""
    for _ in range(4):
        try:
            return openai_request(body), body
        except urllib.error.HTTPError as err:
            last = err.read().decode("utf-8", errors="replace")[:800]
            if err.code != 400 or not _strip_rejected(body, last):
                raise RuntimeError(f"LLM HTTP {err.code}: {last}") from err
            if not any(k in body for k in ("thinking", "enable_thinking", "reasoning_effort")):
                raise RuntimeError("接口不接受思考参数，本轮已停止") from err
    raise RuntimeError(f"LLM 请求失败: {last}")


def _delta_text(delta: dict, *keys: str) -> str:
    for key in keys:
        val = delta.get(key)
        if isinstance(val, str) and val:
            return val
    return ""


def json_string_field(raw: str, field: str) -> str:
    """读出 JSON 对象里一个字符串字段。字段还没写完时返回已经到达的部分。"""
    key = f'"{field}"'
    i = raw.find(key)
    if i < 0:
        return ""
    i = raw.find(":", i + len(key))
    if i < 0:
        return ""
    i += 1
    while i < len(raw) and raw[i] in " \t\r\n":
        i += 1
    if i >= len(raw) or raw[i] != '"':
        return ""
    i += 1
    out: list[str] = []
    while i < len(raw):
        ch = raw[i]
        if ch == '"':
            break
        if ch == "\\":
            if i + 1 >= len(raw):
                break
            nxt = raw[i + 1]
            if nxt == "u":
                if i + 5 >= len(raw):
                    break
                try:
                    out.append(chr(int(raw[i + 2:i + 6], 16)))
                except ValueError:
                    break
                i += 6
                continue
            out.append({"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\", "/": "/"}.get(nxt, nxt))
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def stream_chat(payload: dict):
    resp, sent = call_llm(payload)
    sent_keys = [k for k in ("thinking", "enable_thinking", "reasoning_effort") if k in sent]
    with resp:
        ctype = (resp.headers.get("Content-Type") or "").lower()
        if "text/event-stream" not in ctype:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("error"):
                raise RuntimeError(str(data["error"]))
            msg = ((data.get("choices") or [{}])[0].get("message") or {})
            think = _delta_text(msg, "reasoning_content", "reasoning")
            if think:
                yield ("think", think)
            tools = []
            for tc in msg.get("tool_calls") or []:
                fn = tc.get("function") or {}
                tools.append({
                    "id": tc.get("id") or "",
                    "name": fn.get("name") or "",
                    "arguments": fn.get("arguments") or "{}",
                })
            if tools:
                yield ("tool_args", {"name": tools[-1]["name"], "arguments": tools[-1]["arguments"]})
            yield ("done", {"content": msg.get("content") or "", "tools": tools, "sent_keys": sent_keys})
            return
        buf = b""
        content: list[str] = []
        tool_acc: dict[int, dict] = {}
        while True:
            chunk = resp.read(64)
            if not chunk:
                break
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                line = line.decode("utf-8", errors="replace").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    yield ("done", {
                        "content": "".join(content),
                        "tools": [tool_acc[i] for i in sorted(tool_acc)],
                        "sent_keys": sent_keys,
                    })
                    return
                try:
                    obj = json.loads(data)
                except json.JSONDecodeError:
                    continue
                delta = ((obj.get("choices") or [{}])[0].get("delta") or {})
                think = _delta_text(delta, "reasoning_content", "reasoning")
                if think:
                    yield ("think", think)
                text = delta.get("content")
                if text:
                    content.append(text)
                    yield ("content", text)
                for tc in delta.get("tool_calls") or []:
                    try:
                        idx = int(tc.get("index", 0))
                    except (TypeError, ValueError):
                        idx = 0
                    slot = tool_acc.setdefault(idx, {"id": "", "name": "", "arguments": ""})
                    if tc.get("id"):
                        slot["id"] = tc["id"]
                    fn = tc.get("function") or {}
                    if fn.get("name"):
                        slot["name"] = fn["name"]
                    grew = False
                    if fn.get("arguments"):
                        slot["arguments"] += fn["arguments"]
                        grew = True
                    if grew:
                        yield ("tool_args", {"name": slot["name"], "arguments": slot["arguments"]})
        yield ("done", {
            "content": "".join(content),
            "tools": [tool_acc[i] for i in sorted(tool_acc)],
            "sent_keys": sent_keys,
        })


def parse_args(raw: str) -> dict:
    try:
        obj = json.loads(raw or "{}")
        return obj if isinstance(obj, dict) else {}
    except json.JSONDecodeError:
        return {}


def run_tool(tools: ProjectTools, name: str, args: dict, allow_commit: bool) -> str:
    try:
        if name == "list_md":
            return tools.list_md()
        if name == "read_md":
            return tools.read_md(str(args.get("path") or ""))
        if name == "fetch_url":
            return fetch_url(str(args.get("url") or ""))
        if name == "commit_own":
            if not allow_commit:
                return "还在检索，不能写入。等汇总时再提交自己的三份 md。"
            return tools.commit_own(
                args.get("files") or {},
                args.get("adjustments") or [],
                str(args.get("reply") or ""),
                str(args.get("agent") or ""),
            )
        return f"没有这个工具: {name}"
    except Exception as err:
        return f"工具失败: {err}"


def system_prompt(model: str, fname: str, skills: list[str]) -> str:
    parts = [
        f"你是客户项目中的模型「{model}」。你的文件名是 {fname}。",
        "三个文件夹是信息收集、立项方案、洞察汇总。你可以读本项目快照里的文稿、AGENT.md、资料夹和公开网页。",
        "AGENT.md 是本项目共享的说明，用来记项目名、品牌、品类、竞品、预算、决策阶段和不做什么。用户明确说过的才写进去。汇总时若有新事实，把更新后的全文放进 commit_own 的 agent。",
        "资料夹是用户提供的信源。引用时写「用户提供：文件名」，不要写成自己检索到的网页，也不要改这些文件。",
        "你只能在最后汇总时提交自己的文稿，不能写其他模型的文件。",
        "流程没有先后：用户从哪件事说起都可以，技能只是补全提示，不是步骤开关。",
        "快照在本轮开始时冻结。其他模型正在写的内容要等用户下一句才看得见。",
        "对话记录不是事实来源。事实写进 md，并注明出处。",
        "进行完整推理。不要把推理过程写进给用户的正文。",
    ]
    for sid in skills:
        parts.append(SKILL_TEXT[sid])
    return "\n\n".join(parts)


def prior_messages(history: list[dict], model: str) -> list[dict]:
    out = []
    for item in history[-8:]:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = str(item.get("content") or "")[:6000]
        if not content:
            continue
        if role == "user":
            out.append({"role": "user", "content": content})
        elif role == "assistant" and item.get("model") == model:
            out.append({"role": "assistant", "content": content})
    return out


def run_model(model: str, project: Path, snap: dict, user_text: str, skills: list[str], effort: str, history: list[dict], emit) -> dict:
    fname = model_filename(model)
    meta = read_meta(project)
    tools = ProjectTools(snap, meta)
    msgs: list[dict] = [{"role": "system", "content": system_prompt(model, fname, skills)}]
    msgs.extend(prior_messages(history, model))
    context = _project_context(snap)
    msgs.append({"role": "user", "content": user_text + context})
    visible: list[str] = []
    think_parts: list[str] = []
    shown_parts: list[str] = []
    rounds = 0
    raw_emit = emit

    def emit(event, data):
        if isinstance(data, dict):
            if event == "think":
                think_parts.append(str(data.get("text") or ""))
            elif event == "content":
                shown_parts.append(str(data.get("text") or ""))
        raw_emit(event, data)

    emit("status", {"model": model, "text": "开始检索"})
    try:
        for rnd in range(MAX_ROUNDS):
            rounds = rnd + 1
            emit("status", {"model": model, "text": f"第 {rounds} 轮"})
            payload = {
                "model": model,
                "temperature": 0.3,
                "stream": True,
                "messages": msgs,
                "tools": READ_TOOLS,
                "tool_choice": "auto",
                "reasoning_effort": effort,
            }
            content = ""
            tool_calls: list[dict] = []
            for kind, data in stream_chat(payload):
                if kind == "think":
                    emit("think", {"model": model, "text": data})
                elif kind == "content":
                    content += data
                    emit("content", {"model": model, "text": data})
                elif kind == "done":
                    content = data.get("content") or content
                    tool_calls = data.get("tools") or []
            if content:
                visible.append(content)
            if not tool_calls:
                break
            msgs.append({
                "role": "assistant",
                "content": content,
                "tool_calls": [
                    {
                        "id": tc.get("id") or f"c{rnd}-{i}",
                        "type": "function",
                        "function": {"name": tc.get("name"), "arguments": tc.get("arguments") or "{}"},
                    }
                    for i, tc in enumerate(tool_calls)
                ],
            })
            for i, tc in enumerate(tool_calls):
                name = tc.get("name") or ""
                args = parse_args(tc.get("arguments") or "")
                emit("tool", {"model": model, "name": name, "path": args.get("path") or args.get("url") or ""})
                result = run_tool(tools, name, args, allow_commit=False)
                msgs.append({
                    "role": "tool",
                    "tool_call_id": tc.get("id") or f"c{rnd}-{i}",
                    "content": result[:MAX_READ],
                })
        emit("status", {"model": model, "text": "汇总并写入"})
        msgs.append({
            "role": "user",
            "content": "检索结束。请调用 commit_own 提交你自己的文稿。只放有改动的文件夹全文，并为每一份写 adjustments。没有改动就让 files 为空对象，adjustments 为空数组。reply 写给用户看的说明。如果本轮确认了新的项目事实，agent 传更新后的 AGENT.md 全文并保留原有事实；没有新事实就省略 agent。",
        })
        payload = {
            "model": model,
            "temperature": 0.2,
            "stream": True,
            "messages": msgs,
            "tools": [COMMIT_TOOL],
            "tool_choice": "required",
            "reasoning_effort": effort,
        }
        def open_final(body: dict):
            gen = stream_chat(body)
            try:
                first = next(gen)
            except StopIteration:
                return iter(())
            except RuntimeError:
                body["tool_choice"] = "auto"
                return stream_chat(body)

            def rest():
                yield first
                yield from gen

            return rest()

        reply = ""
        reply_sent = ""
        content_sent = ""
        tool_calls = []
        for kind, data in open_final(payload):
            if kind == "think":
                emit("think", {"model": model, "text": data})
            elif kind == "content":
                content_sent += data
                emit("content", {"model": model, "text": data})
            elif kind == "tool_args":
                if content_sent:
                    continue
                piece = json_string_field(str(data.get("arguments") or ""), "reply")
                if piece.startswith(reply_sent) and len(piece) > len(reply_sent):
                    delta = piece[len(reply_sent):]
                    reply_sent = piece
                    emit("content", {"model": model, "text": delta})
            elif kind == "done":
                reply = data.get("content") or ""
                tool_calls = data.get("tools") or []
        for tc in tool_calls:
            if tc.get("name") == "commit_own":
                args = parse_args(tc.get("arguments") or "")
                result = run_tool(tools, "commit_own", args, allow_commit=True)
                emit("commit", {"model": model, "result": result, "adjustments": tools.adjustments})
                if tools.reply:
                    reply = tools.reply
        if reply_sent:
            visible.append(reply_sent)
        if content_sent:
            visible.append(content_sent)
        elif reply and reply not in "".join(visible):
            prefix = "\n" if visible else ""
            extra = reply[len(reply_sent):] if reply.startswith(reply_sent) else reply
            if extra:
                emit("content", {"model": model, "text": prefix + extra})
                visible.append(extra)
    except Exception as err:
        emit("error", {"model": model, "text": str(err)})
        return {
            "model": model,
            "ok": False,
            "error": str(err),
            "rounds": rounds,
            "pending": {},
            "adjustments": [],
            "reply": "",
            "shown": "".join(shown_parts)[:20_000],
            "think": "".join(think_parts)[:8000],
        }
    return {
        "model": model,
        "ok": True,
        "rounds": rounds,
        "pending": tools.pending,
        "agent": tools.agent_text,
        "adjustments": tools.adjustments,
        "reply": (tools.reply or "".join(visible))[:4000],
        "shown": "".join(shown_parts)[:20_000],
        "think": "".join(think_parts)[:8000],
    }


def apply_pending(project: Path, results: list[dict]) -> None:
    root = project.resolve()
    for item in results:
        fname = model_filename(item["model"])
        for slot, text in (item.get("pending") or {}).items():
            if slot not in SLOTS:
                continue
            folder = (root / slot).resolve()
            folder.relative_to(root)
            dest = (folder / fname).resolve()
            dest.relative_to(folder)
            dest.write_text(text, encoding="utf-8")
    updates = [str(item.get("agent") or "") for item in results]
    if any(part.strip() for part in updates):
        current = read_agent(project)
        write_agent(project, merge_agent(current, updates))


def chat_id_ok(cid: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", cid))


def chat_title(text: str) -> str:
    line = " ".join(str(text or "").split())
    return line[:24] if line else "新对话"


def chat_file(project: Path, cid: str) -> Path:
    if not chat_id_ok(cid):
        raise ValueError("对话编号无效")
    root = (project / "chats").resolve()
    dest = (root / f"{cid}.json").resolve()
    dest.relative_to(root)
    return dest


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def normalize_messages(raw) -> list[dict]:
    out = []
    if not isinstance(raw, list):
        return out
    for item in raw:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = str(item.get("content") or "")[:20_000]
        if role == "user" and content.strip():
            out.append({"role": "user", "content": content})
        elif role == "assistant":
            row = {"role": "assistant", "model": str(item.get("model") or "模型")[:200], "content": content}
            think = str(item.get("think") or "")[:8000]
            if think:
                row["think"] = think
            if content.strip() or think:
                out.append(row)
    return out


def _blank_chat(title: str = "新对话", cid: str = "") -> dict:
    now = time.strftime("%Y-%m-%dT%H:%M:%S")
    if not cid:
        cid = time.strftime("%Y%m%d-%H%M%S") + f"-{int(time.time() * 1000) % 1000:03d}"
    return {"id": cid, "title": chat_title(title) if title != "新对话" else "新对话", "created": now, "updated": now, "messages": []}


def write_chat(project: Path, data: dict) -> None:
    ensure_layout(project)
    dest = chat_file(project, str(data.get("id") or ""))
    dest.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def read_chat(project: Path, cid: str) -> dict | None:
    ensure_layout(project)
    dest = chat_file(project, cid)
    if not dest.is_file():
        return None
    raw = _read_json(dest)
    if not isinstance(raw, dict):
        return None
    raw["id"] = cid
    raw["title"] = str(raw.get("title") or "新对话")[:48] or "新对话"
    raw["messages"] = normalize_messages(raw.get("messages"))
    return raw


def chat_public(data: dict, full: bool = False) -> dict:
    item = {
        "id": data.get("id") or "",
        "title": data.get("title") or "新对话",
        "created": data.get("created") or "",
        "updated": data.get("updated") or "",
        "count": len(data.get("messages") or []),
        "parent": data.get("parent") or "",
        "at": data.get("at") if isinstance(data.get("at"), int) else 0,
    }
    if full:
        item["messages"] = data.get("messages") or []
    return item


def new_chat_id(project: Path) -> str:
    base = time.strftime("%Y%m%d-%H%M%S") + f"-{int(time.time() * 1000) % 1000:03d}"
    cid = base
    n = 1
    while chat_file(project, cid).exists():
        cid = f"{base}-{n}"
        n += 1
    return cid


def create_chat(project: Path, title: str = "新对话") -> dict:
    ensure_layout(project)
    data = _blank_chat(title, new_chat_id(project))
    write_chat(project, data)
    return data


def branch_chat(project: Path, cid: str, at: int) -> dict:
    """把一场对话的前 at 条复制成新对话，原对话不动。"""
    src = read_chat(project, cid)
    if not src:
        raise FileNotFoundError("没有这场对话")
    msgs = src.get("messages") or []
    at = max(0, min(int(at), len(msgs)))
    data = _blank_chat("新对话", new_chat_id(project))
    data["messages"] = [dict(row) for row in msgs[:at]]
    data["parent"] = cid
    data["at"] = at
    first = next((row.get("content") for row in data["messages"] if row.get("role") == "user"), "")
    data["title"] = chat_title(first) if first else "新对话"
    data["created"] = data["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    write_chat(project, data)
    return data


def rewind_chat(project: Path, cid: str, at: int) -> dict:
    """把一场对话截断到前 at 条，之后的消息从对话里去掉；三个文稿文件夹不动。"""
    data = read_chat(project, cid)
    if not data:
        raise FileNotFoundError("没有这场对话")
    msgs = data.get("messages") or []
    at = max(0, min(int(at), len(msgs)))
    data["messages"] = msgs[:at]
    if not any(row.get("role") == "user" for row in data["messages"]):
        data["title"] = "新对话"
    data["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    write_chat(project, data)
    return data


def delete_chat(project: Path, cid: str) -> None:
    dest = chat_file(project, cid)
    if not dest.is_file():
        raise FileNotFoundError("没有这场对话")
    dest.unlink()


def delete_project(pid: str) -> None:
    path = project_dir(pid)
    root = PROJECTS.resolve()
    if path == root or path.parent != root:
        raise ValueError("项目名无效")
    if not path.is_dir():
        raise FileNotFoundError("没有这个项目")
    shutil.rmtree(path)


def list_chats(project: Path) -> list[dict]:
    ensure_layout(project)
    import_legacy_threads(project)
    rows = []
    folder = project / "chats"
    for file in folder.glob("*.json"):
        if not file.is_file() or not chat_id_ok(file.stem):
            continue
        data = read_chat(project, file.stem)
        if data:
            rows.append(chat_public(data))
    rows.sort(key=lambda row: row.get("updated") or "", reverse=True)
    return rows


def import_legacy_threads(project: Path) -> None:
    folder = project / "chats"
    if any(folder.glob("*.json")):
        return
    threads = project / "threads"
    if not threads.is_dir():
        return
    messages = []
    first = ""
    for file in sorted(threads.glob("*.json")):
        rec = _read_json(file)
        if not isinstance(rec, dict):
            continue
        message = str(rec.get("message") or "").strip()
        if message:
            if not first:
                first = message
            messages.append({"role": "user", "content": message[:20_000]})
        for row in rec.get("models") or []:
            if not isinstance(row, dict):
                continue
            text = str(row.get("reply") or row.get("error") or "").strip()
            if not text:
                continue
            messages.append({
                "role": "assistant",
                "model": str(row.get("model") or "模型"),
                "content": text[:20_000],
            })
    if not messages:
        return
    data = _blank_chat(chat_title(first), new_chat_id(project))
    data["messages"] = normalize_messages(messages)
    data["title"] = chat_title(first)
    write_chat(project, data)


def append_chat(project: Path, cid: str, message: str, results: list[dict]) -> dict:
    data = read_chat(project, cid)
    if not data:
        raise FileNotFoundError("没有这场对话")
    data["messages"].append({"role": "user", "content": message[:20_000]})
    for item in results:
        text = str(item.get("shown") or item.get("reply") or "").strip()
        if not text:
            text = str(item.get("error") or "").strip()
        think = str(item.get("think") or "").strip()
        if not text and not think:
            continue
        row = {"role": "assistant", "model": str(item.get("model") or "模型"), "content": text[:20_000]}
        if think:
            row["think"] = think[:8000]
        data["messages"].append(row)
    if (data.get("title") or "新对话") == "新对话":
        data["title"] = chat_title(message)
    data["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    data["messages"] = normalize_messages(data["messages"])
    write_chat(project, data)
    return data


def save_thread(project: Path, message: str, skills: list[str], effort: str, results: list[dict]) -> None:
    rec = {
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "message": message,
        "skills": skills,
        "effort": effort,
        "models": [
            {
                "model": r["model"],
                "ok": r.get("ok"),
                "rounds": r.get("rounds"),
                "reply": r.get("reply") or "",
                "adjustments": r.get("adjustments") or [],
                "error": r.get("error") or "",
            }
            for r in results
        ],
    }
    name = time.strftime("%Y%m%d-%H%M%S") + f"-{int(time.time() * 1000) % 1000:03d}.json"
    (project / "threads" / name).write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")


def headings(text: str) -> list[str]:
    return [line.strip("# ").strip() for line in text.splitlines() if line.startswith("#")][:12]


def urls_of(text: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r"https?://[^\s)>\]]+", text)))[:40]


def build_board(project: Path, kind: str) -> dict:
    ensure_layout(project)
    meta = read_meta(project)
    files = []
    models = set()
    for slot in SLOTS:
        folder = project / slot
        if not folder.is_dir():
            continue
        for file in sorted(folder.glob("*.md")):
            text = file.read_text(encoding="utf-8")
            model = file_model(meta, file.name)
            models.add(model)
            files.append({
                "model": model,
                "slot": slot,
                "chars": len(text.strip()),
                "headings": headings(text),
                "urls": urls_of(text),
                "excerpt": text.strip()[:700],
                "body": text,
            })
    focus = "洞察汇总" if kind == "copy" else "立项方案" if kind == "selection" else ""
    url_owner: dict[str, list[str]] = {}
    for rec in files:
        if focus and rec["slot"] != focus:
            continue
        for url in rec["urls"]:
            owners = url_owner.setdefault(url, [])
            if rec["model"] not in owners:
                owners.append(rec["model"])
    shared = [{"url": u, "models": ms} for u, ms in url_owner.items() if len(ms) > 1]
    return {
        "kind": kind,
        "project": project.name,
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "focus": focus,
        "models": sorted(models),
        "files": files,
        "shared_urls": shared[:30],
        "agent": read_agent(project),
        "sources": list_sources(project),
    }


def publish_report(project: Path, kind: str) -> dict:
    if kind not in ("copy", "selection"):
        raise ValueError("类型无效")
    data = build_board(project, kind)
    ensure_layout(project)
    (project / "viz" / f"{kind}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def lock_project(path: Path):
    import fcntl
    handle = open(path / ".lock", "a", encoding="utf-8")
    fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
    return handle


def run_round(project: Path, message: str, models: list[str], skills: list[str], effort: str, history: list[dict], chat_id: str, emit) -> None:
    known = set(model_ids())
    for model in models:
        if model not in known:
            raise ValueError(f"未配置的模型: {model}")
        ensure_model_files(project, model)
    handle = lock_project(project)
    try:
        snap = snapshot(project)
        emit("status", {"model": "", "text": f"已冻结快照，{len(snap)} 份文稿"})
        results: list[dict] = []
        with ThreadPoolExecutor(max_workers=max(1, len(models))) as pool:
            futs = [
                pool.submit(run_model, model, project, snap, message, skills, effort, history, emit)
                for model in models
            ]
            for fut in as_completed(futs):
                results.append(fut.result())
        apply_pending(project, results)
        saved = append_chat(project, chat_id, message, results)
        save_thread(project, message, skills, effort, results)
        emit("done", {"models": [r["model"] for r in results], "chat": saved["id"], "title": saved["title"]})
    finally:
        handle.close()


def self_test() -> None:
    import tempfile
    global PROJECTS
    tmp = Path(tempfile.mkdtemp(prefix="geo-self-"))
    PROJECTS = tmp
    meta = create_project("客户甲")
    path = project_dir(meta["id"])
    ensure_model_files(path, "model-a")
    ensure_model_files(path, "model-b")
    (path / "信息收集" / model_filename("model-b")).write_text("他人信源 https://example.com/b\n", encoding="utf-8")
    snap = snapshot(path)
    tools = ProjectTools(snap, read_meta(path))
    listed = json.loads(tools.list_md())
    assert any(row["model"] == "model-b" for row in listed), listed
    assert "example.com/b" in tools.read_md("信息收集/" + model_filename("model-b"))
    assert "只能读" in tools.read_md("../meta.json")
    assert "只能读" in tools.read_md("信息收集/../../etc/passwd")
    blocked = tools.commit_own({"信息收集": "新"}, [{"slot": "信息收集", "what": "补了一条"}], "x")
    assert "ok" in blocked
    assert tools.pending["信息收集"].startswith("新")
    assert (path / "信息收集" / model_filename("model-a")).read_text(encoding="utf-8") == ""
    other = ProjectTools(snap, read_meta(path))
    assert "只能写" in other.commit_own({"别处": "x"}, [{"slot": "信息收集", "what": "越权"}], "")
    apply_pending(path, [{"model": "model-a", "pending": tools.pending}])
    disk = (path / "信息收集" / model_filename("model-a")).read_text(encoding="utf-8")
    assert "补了一条" in disk
    btext = (path / "信息收集" / model_filename("model-b")).read_text(encoding="utf-8")
    assert "他人信源" in btext
    assert "名称：客户甲" in read_agent(path)
    assert "名称：客户甲" in tools.read_md("AGENT.md")
    save_source(path, "简介.md", "用户给的品牌说明 https://example.com/brand\n")
    snap2 = snapshot(path)
    tools2 = ProjectTools(snap2, read_meta(path))
    assert "brand" in tools2.read_md("资料/简介.md")
    assert "只能读" in tools2.read_md("资料/../../meta.json")
    tools.agent_text = "# 项目\n\n- 名称：客户甲\n- 品牌：甲牌\n"
    other_agent = "# 项目\n\n- 名称：客户甲\n- 品类：面粉\n"
    apply_pending(path, [
        {"model": "model-a", "pending": {}, "agent": tools.agent_text},
        {"model": "model-b", "pending": {}, "agent": other_agent},
    ])
    merged = read_agent(path)
    assert "品牌：甲牌" in merged and "品类：面粉" in merged
    write_agent(path, "# 项目\n\n- 名称：客户甲改名\n")
    apply_pending(path, [{"model": "model-a", "pending": {}, "agent": "# 项目\n\n- 名称：客户甲改名\n"}])
    assert read_agent(path).strip().endswith("客户甲改名")
    try:
        source_file(path, "../AGENT.md")
        raise SystemExit("资料文件名未被拦住")
    except ValueError:
        pass
    delete_source(path, "简介.md")
    assert not (path / "资料" / "简介.md").exists()
    try:
        project_dir("../客户甲")
        raise SystemExit("路径穿越未被拦住")
    except ValueError:
        pass
    try:
        create_project("客户乙/越界")
        raise SystemExit("非法项目名未被拦住")
    except ValueError:
        pass
    legacy = {
        "message": "核对信源",
        "models": [{"model": "model-a", "reply": "已核对", "ok": True}],
    }
    (path / "threads").mkdir(exist_ok=True)
    (path / "threads" / "old.json").write_text(json.dumps(legacy, ensure_ascii=False), encoding="utf-8")
    imported = list_chats(path)
    assert len(imported) == 1 and imported[0]["title"] == "核对信源"
    opened = read_chat(path, imported[0]["id"])
    assert opened and opened["messages"][0]["content"] == "核对信源"
    assert opened["messages"][1]["model"] == "model-a"
    fresh = create_chat(path)
    assert fresh["title"] == "新对话"
    saved = append_chat(path, fresh["id"], "立项要写预算", [{"model": "model-a", "shown": "记下了", "think": "先看预算"}])
    assert saved["title"] == "立项要写预算"
    again = read_chat(path, fresh["id"])
    assert again and again["messages"][-1]["think"] == "先看预算"
    assert len(list_chats(path)) == 2
    branched = branch_chat(path, fresh["id"], 1)
    assert branched["id"] != fresh["id"], branched
    assert branched["parent"] == fresh["id"] and branched["at"] == 1
    assert len(branched["messages"]) == 1, branched
    assert branched["messages"][0]["content"] == "立项要写预算"
    assert chat_public(branched, full=True)["parent"] == fresh["id"]
    assert len(read_chat(path, fresh["id"])["messages"]) == 2
    rewound = rewind_chat(path, fresh["id"], 1)
    assert len(rewound["messages"]) == 1, rewound
    blanked = rewind_chat(path, fresh["id"], 0)
    assert blanked["title"] == "新对话" and blanked["messages"] == []
    assert len(list_chats(path)) == 3
    try:
        chat_file(path, "../meta")
        raise SystemExit("对话编号未被拦住")
    except ValueError:
        pass
    board = publish_report(path, "copy")
    assert board["focus"] == "洞察汇总"
    assert (path / "viz" / "copy.json").is_file()
    assert "不能读" in fetch_url("http://127.0.0.1/")
    delete_chat(path, branched["id"])
    assert not chat_file(path, branched["id"]).exists()
    assert len(list_chats(path)) == 2
    try:
        delete_chat(path, "nope")
        raise SystemExit("删除不存在的对话没被拦住")
    except FileNotFoundError:
        pass
    delete_project("客户甲")
    assert not path.exists()
    assert list_projects() == []
    try:
        delete_project("客户甲")
        raise SystemExit("删除不存在的项目没被拦住")
    except FileNotFoundError:
        pass
    print("self-test ok", tmp)


class Handler(BaseHTTPRequestHandler):
    server_version = "geo-workspace/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        log.info("%s - %s", self.address_string(), fmt % args)

    def _cors(self, extra=None):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        if extra:
            for key, val in extra.items():
                self.send_header(key, val)

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def _json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._cors({"Content-Type": "application/json; charset=utf-8", "Content-Length": str(len(body))})
        self.end_headers()
        self.wfile.write(body)

    def _chunk(self, payload: bytes):
        lock = getattr(self, "_write_lock", None)
        def write():
            self.wfile.write(f"{len(payload):X}\r\n".encode("ascii") + payload + b"\r\n")
            self.wfile.flush()
        if lock:
            with lock:
                write()
        else:
            write()

    def _sse_begin(self):
        self._write_lock = threading.Lock()
        self.close_connection = True
        try:
            self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass
        self.send_response(200)
        self._cors({
            "Content-Type": "text/event-stream; charset=utf-8",
            "Cache-Control": "no-cache, no-store",
            "Connection": "close",
            "Transfer-Encoding": "chunked",
            "X-Accel-Buffering": "no",
        })
        self.end_headers()
        self._chunk(b": stream-open\n\n")

    def _sse(self, event, data):
        blob = f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n".encode("utf-8")
        self._chunk(blob)

    def _sse_end(self):
        try:
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
        except OSError:
            pass

    def _parts(self):
        parsed = urllib.parse.urlparse(self.path)
        parts = [urllib.parse.unquote(p) for p in parsed.path.split("/") if p]
        qs = urllib.parse.parse_qs(parsed.query)
        return parts, qs

    def do_GET(self):
        parts, qs = self._parts()
        if parts == ["health"]:
            self._json(200, {"ok": True, "llm": llm_available(), "models": model_ids(), "projects": str(PROJECTS)})
            return
        if parts == ["models"]:
            self._json(200, {"ok": True, "models": model_ids(), "efforts": list(EFFORTS), "default_effort": "high"})
            return
        if parts == ["skills"]:
            self._json(200, {"ok": True, "skills": [{"id": k, "label": v} for k, v in SKILLS.items()]})
            return
        if parts == ["projects"]:
            self._json(200, {"ok": True, "projects": list_projects()})
            return
        if len(parts) == 2 and parts[0] == "projects":
            try:
                path = project_dir(parts[1])
            except ValueError as err:
                self._json(400, {"ok": False, "error": str(err)})
                return
            if not path.is_dir():
                self._json(404, {"ok": False, "error": "没有这个项目"})
                return
            self._json(200, {"ok": True, "project": read_meta(path), "board": build_board(path, "files")})
            return
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "chats":
            try:
                path = project_dir(parts[1])
                if not path.is_dir():
                    raise FileNotFoundError
                self._json(200, {"ok": True, "chats": list_chats(path)})
            except ValueError as err:
                self._json(400, {"ok": False, "error": str(err)})
            except FileNotFoundError:
                self._json(404, {"ok": False, "error": "没有这个项目"})
            return
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "chats":
            try:
                path = project_dir(parts[1])
                if not path.is_dir():
                    raise FileNotFoundError
                data = read_chat(path, parts[3])
                if not data:
                    raise FileNotFoundError
                self._json(200, {"ok": True, "chat": chat_public(data, full=True)})
            except ValueError as err:
                self._json(400, {"ok": False, "error": str(err)})
            except FileNotFoundError:
                self._json(404, {"ok": False, "error": "没有这场对话"})
            return
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "board":
            try:
                path = project_dir(parts[1])
                if not path.is_dir():
                    raise FileNotFoundError
                kind = (qs.get("kind") or ["files"])[0]
                if kind not in ("files", "copy", "selection"):
                    raise ValueError("类型无效")
                if kind == "files":
                    data = build_board(path, "files")
                else:
                    file = path / "viz" / f"{kind}.json"
                    if not file.is_file():
                        self._json(200, {"ok": True, "ready": False, "kind": kind})
                        return
                    data = json.loads(file.read_text(encoding="utf-8"))
            except ValueError as err:
                self._json(400, {"ok": False, "error": str(err)})
                return
            except FileNotFoundError:
                self._json(404, {"ok": False, "error": "没有这个项目"})
                return
            self._json(200, {"ok": True, "ready": True, "board": data})
            return
        self._json(404, {"ok": False, "error": "没有这个接口"})

    def do_POST(self):
        parts, _qs = self._parts()
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > 1_500_000:
            self._json(400, {"ok": False, "error": "请求体无效"})
            return
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._json(400, {"ok": False, "error": "JSON 无效"})
            return
        if parts == ["projects"]:
            try:
                meta = create_project(str(payload.get("name") or ""))
            except FileExistsError as err:
                self._json(409, {"ok": False, "error": str(err)})
                return
            except ValueError as err:
                self._json(400, {"ok": False, "error": str(err)})
                return
            self._json(200, {"ok": True, "project": meta})
            return
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "reports":
            try:
                path = project_dir(parts[1])
                if not path.is_dir():
                    raise FileNotFoundError
                data = publish_report(path, parts[3])
            except FileNotFoundError:
                self._json(404, {"ok": False, "error": "没有这个项目"})
                return
            except ValueError as err:
                self._json(400, {"ok": False, "error": str(err)})
                return
            self._json(200, {"ok": True, "board": {"kind": data["kind"], "generated": data["generated"], "models": data["models"]}})
            return
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "agent":
            try:
                path = project_dir(parts[1])
                if not path.is_dir():
                    raise FileNotFoundError
                write_agent(path, str(payload.get("text") if payload.get("text") is not None else ""))
            except FileNotFoundError:
                self._json(404, {"ok": False, "error": "没有这个项目"})
                return
            except ValueError as err:
                self._json(400, {"ok": False, "error": str(err)})
                return
            self._json(200, {"ok": True})
            return
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "sources":
            try:
                path = project_dir(parts[1])
                if not path.is_dir():
                    raise FileNotFoundError
                name = str(payload.get("name") or "").strip()
                if str(payload.get("action") or "") == "delete":
                    delete_source(path, name)
                else:
                    save_source(path, name, str(payload.get("text") if payload.get("text") is not None else ""))
            except FileNotFoundError:
                self._json(404, {"ok": False, "error": "没有这个项目"})
                return
            except ValueError as err:
                self._json(400, {"ok": False, "error": str(err)})
                return
            self._json(200, {"ok": True, "sources": [{"name": row["name"], "chars": row["chars"]} for row in list_sources(path)]})
            return
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "chats":
            try:
                path = project_dir(parts[1])
                if not path.is_dir():
                    raise FileNotFoundError
                data = create_chat(path, str(payload.get("title") or "新对话"))
            except ValueError as err:
                self._json(400, {"ok": False, "error": str(err)})
                return
            except FileNotFoundError:
                self._json(404, {"ok": False, "error": "没有这个项目"})
                return
            self._json(200, {"ok": True, "chat": chat_public(data, full=True)})
            return
        if len(parts) == 3 and parts[0] == "projects" and parts[2] == "chat":
            try:
                path = project_dir(parts[1])
                if not path.is_dir():
                    raise FileNotFoundError
            except ValueError as err:
                self._json(400, {"ok": False, "error": str(err)})
                return
            except FileNotFoundError:
                self._json(404, {"ok": False, "error": "没有这个项目"})
                return
            message = str(payload.get("message") or "").strip()
            models = payload.get("models") if isinstance(payload.get("models"), list) else []
            models = [str(m) for m in models if str(m).strip()]
            skills = payload.get("skills") if isinstance(payload.get("skills"), list) else []
            skills = [str(s) for s in skills if str(s) in SKILLS]
            effort = str(payload.get("effort") or "high")
            if not message:
                self._json(400, {"ok": False, "error": "写一句要讨论的内容"})
                return
            if not models:
                self._json(400, {"ok": False, "error": "至少选一个模型"})
                return
            if effort not in EFFORTS:
                self._json(400, {"ok": False, "error": "effort 无效"})
                return
            if not llm_available():
                self._json(503, {"ok": False, "error": "还没有配置大模型接口"})
                return
            try:
                requested = str(payload.get("chat") or "").strip()
                if requested:
                    chat = read_chat(path, requested)
                    if not chat:
                        raise FileNotFoundError
                else:
                    chat = create_chat(path)
            except ValueError as err:
                self._json(400, {"ok": False, "error": str(err)})
                return
            except FileNotFoundError:
                self._json(404, {"ok": False, "error": "没有这场对话"})
                return
            history = list(chat.get("messages") or [])
            self._sse_begin()
            try:
                self._sse("chat", {"id": chat["id"], "title": chat.get("title") or "新对话"})
                run_round(path, message, models, skills, effort, history, chat["id"], lambda event, data: self._sse(event, data))
            except Exception as err:
                self._sse("error", {"model": "", "text": str(err)})
            self._sse_end()
            return
        if len(parts) == 5 and parts[0] == "projects" and parts[2] == "chats" and parts[4] in ("branch", "rewind"):
            try:
                path = project_dir(parts[1])
                if not path.is_dir():
                    raise FileNotFoundError
                at = payload.get("at")
                if isinstance(at, bool) or not isinstance(at, int):
                    self._json(400, {"ok": False, "error": "位置无效"})
                    return
                if parts[4] == "branch":
                    data = branch_chat(path, parts[3], at)
                else:
                    data = rewind_chat(path, parts[3], at)
            except ValueError as err:
                self._json(400, {"ok": False, "error": str(err)})
                return
            except FileNotFoundError:
                self._json(404, {"ok": False, "error": "没有这场对话"})
                return
            self._json(200, {"ok": True, "chat": chat_public(data, full=True)})
            return
        self._json(404, {"ok": False, "error": "没有这个接口"})

    def do_DELETE(self):
        parts, _qs = self._parts()
        if len(parts) == 2 and parts[0] == "projects":
            try:
                delete_project(parts[1])
            except ValueError as err:
                self._json(400, {"ok": False, "error": str(err)})
                return
            except FileNotFoundError:
                self._json(404, {"ok": False, "error": "没有这个项目"})
                return
            except OSError as err:
                self._json(500, {"ok": False, "error": f"删除失败: {err}"})
                return
            self._json(200, {"ok": True})
            return
        if len(parts) == 4 and parts[0] == "projects" and parts[2] == "chats":
            try:
                path = project_dir(parts[1])
                if not path.is_dir():
                    raise FileNotFoundError
                delete_chat(path, parts[3])
            except ValueError as err:
                self._json(400, {"ok": False, "error": str(err)})
                return
            except FileNotFoundError:
                self._json(404, {"ok": False, "error": "没有这场对话"})
                return
            except OSError as err:
                self._json(500, {"ok": False, "error": f"删除失败: {err}"})
                return
            self._json(200, {"ok": True})
            return
        self._json(404, {"ok": False, "error": "没有这个接口"})


def main() -> None:
    setup_log()
    PROJECTS.mkdir(parents=True, exist_ok=True)
    httpd = ThreadingHTTPServer((HOST, PORT), Handler)
    log.info("geo workspace %s:%s projects=%s llm=%s", HOST, PORT, PROJECTS, llm_available())
    httpd.serve_forever()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--self-test":
        self_test()
    else:
        main()
