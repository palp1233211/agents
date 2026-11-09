"""demand_development 门控 hook：拦截越级改代码、未经「通过」推进 STATE。"""
import json
import os
import re
import sys
import tempfile

ACTION_RE = re.compile(r"^(start_step_[01345]|start_step_2_substep_[1-9]\d*_(plan|impl)|completed)$")
ACTION_IN_STATE = re.compile(r"\*\*allowed_next_action\*\*\s*\|\s*`([^`]+)`")
SUBSTEP_RE = re.compile(r"^start_step_2_substep_(\d+)_(plan|impl)$")
STEP_RE = re.compile(r"^start_step_(\d)$")
CODE_EDIT_ACTIONS = re.compile(r"^(start_step_2_substep_\d+_impl|start_step_3)$")
LITE_MODE = re.compile(r"\|\s*模式\s*\|\s*lite\s*\|")
NEGATED_PASS = re.compile(r"(不|没|未|别|无法|难以)[^，。,.!！?？\s]{0,3}通过"
                          r"|通过\s*(不了|不行)|通过[^，。,.!！\s]{0,2}[吗么嘛?？]")
SYSTEM_TAG = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
COMMAND_ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.S)
STATE_NAME = re.compile(r"STATE-[^\s/'\"]*\.md")
SHELL_WRITE = re.compile(r"\b(sed|perl)\b[^|;&]*\s-[a-zA-Z]*i"
                         r"|>\s*\S*STATE-[^\s/'\"]*\.md\b"
                         r"|\b(tee|truncate)\b[^|;&]*STATE-[^\s/'\"]*\.md\b")
SESSION_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
SHELL_WRITE_CURRENT = re.compile(r"(>|\btee\b)[^|;&]*\.current\b")
GATE_OFF = "off"
GATE_OFF_PHRASE = "关闭门控"
ROLLBACK_PHRASE = "回退"
FILE_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
TAG = "[demand_development 门控]"
ALLOW = (0, "", "")


class Ctx:
    def __init__(self, payload, skill_dir, home, tmp_roots):
        self.payload = payload
        self.skill_dir = os.path.realpath(skill_dir)
        self.states = os.path.join(self.skill_dir, "workspace", "states")
        repo_root = os.path.dirname(os.path.dirname(self.skill_dir))
        self.free_roots = [os.path.join(repo_root, "skills"), os.path.join(repo_root, "memory"),
                           os.path.realpath(os.path.join(home, ".claude"))]
        self.free_roots += [os.path.realpath(p) for p in tmp_roots]
        sid = str(payload.get("session_id") or "")
        self.session = sid if SESSION_ID.match(sid) else None

    def session_file(self):
        return os.path.join(self.states, ".sessions", self.session)

    def current_num(self):
        pointer = self.session_file() if self.session else os.path.join(self.states, ".current")
        return read_text(pointer).strip() or None

    def remember(self, num):
        if not self.session:
            return
        os.makedirs(os.path.dirname(self.session_file()), exist_ok=True)
        with open(self.session_file(), "w", encoding="utf-8") as f:
            f.write(num)

    def state_path(self, num):
        return os.path.join(self.states, f"STATE-{num}.md")

    def current_action(self):
        num = self.current_num()
        if not num or num == GATE_OFF:
            return num, None
        return num, extract_action(read_text(self.state_path(num)))

    def last_message(self):
        return last_human_message(self.payload.get("transcript_path") or "")


def read_text(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, ValueError):
        return ""


def extract_action(text):
    m = ACTION_IN_STATE.search(text or "")
    return m.group(1).strip() if m else None


def is_under(path, root):
    try:
        return os.path.commonpath([path, root]) == root
    except ValueError:
        return False


def block(msg):
    return 2, f"{TAG} {msg}", ""


def message_text(row):
    content = (row.get("message") or {}).get("content")
    if isinstance(content, str):
        text = content
    elif isinstance(content, list):
        text = "".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    else:
        return ""
    text = SYSTEM_TAG.sub("", text).strip()
    if text.startswith("<command-"):
        m = COMMAND_ARGS.search(text)
        return m.group(1).strip() if m else ""
    return "" if text.startswith(("<local-command", "<task-notification")) else text


def last_human_message(transcript_path):
    for line in reversed(read_text(transcript_path).splitlines()):
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not isinstance(row, dict) or row.get("type") != "user":
            continue
        if row.get("isMeta") or row.get("isCompactSummary"):
            continue
        origin = row.get("origin")
        if isinstance(origin, dict) and origin.get("kind") != "human":
            continue
        text = message_text(row)
        if text:
            return row.get("uuid"), text
    return None, ""


def user_passed(text):
    return "通过" in NEGATED_PASS.sub("", text)


def proposed_content(tool, tool_input, path):
    if tool == "Write":
        return tool_input.get("content", "")
    text = read_text(path)
    edits = tool_input.get("edits") if tool == "MultiEdit" else [tool_input]
    for e in edits or []:
        old, new = e.get("old_string", ""), e.get("new_string", "")
        if not old:
            if text:
                return None
            text = new
            continue
        if old not in text:
            return None
        text = text.replace(old, new) if e.get("replace_all") else text.replace(old, new, 1)
    return text


def rank(action):
    if action == "completed":
        return (9, 0, 0)
    m = SUBSTEP_RE.match(action)
    if m:
        return (2, int(m.group(1)), 0 if m.group(2) == "plan" else 1)
    return (int(STEP_RE.match(action).group(1)), 0, 0)


def next_actions(old, lite):
    m = SUBSTEP_RE.match(old)
    if m:
        n = int(m.group(1))
        if m.group(2) == "plan":
            return {f"start_step_2_substep_{n}_impl"}
        return {f"start_step_2_substep_{n + 1}_plan", "start_step_3"}
    table = {
        "start_step_0": {"start_step_1"} | ({"start_step_2_substep_1_impl"} if lite else set()),
        "start_step_1": {"start_step_2_substep_1_plan"},
        "start_step_3": {"start_step_4"},
        "start_step_4": {"start_step_5", "completed"},
        "start_step_5": {"completed"},
    }
    return table.get(old, set())


def is_free_transition(old, new):
    m_old, m_new = SUBSTEP_RE.match(old), SUBSTEP_RE.match(new)
    return bool(m_old and m_new and m_old.group(2) == "impl" and m_new.group(2) == "plan"
                and int(m_new.group(1)) == int(m_old.group(1)) + 1)


def consume_auth(ctx, num, new, uuid):
    record_path = os.path.join(ctx.states, ".gate_auth")
    try:
        record = json.loads(read_text(record_path) or "{}")
    except ValueError:
        record = {}
    record = record if isinstance(record, dict) else {}
    if uuid and record.get("uuid") == uuid and (record.get("num"), record.get("to")) != (num, new):
        return block(f"用户这条消息已用于把需求 {record.get('num')} 推进到 {record.get('to')}，"
                     "一次确认只能推进一步。请输出当前步骤交付物，等用户再次确认。")
    with open(record_path, "w", encoding="utf-8") as f:
        json.dump({"uuid": uuid, "num": num, "to": new}, f)
    return ALLOW


def check_forward(ctx, num, old, new, content):
    allowed = next_actions(old, bool(LITE_MODE.search(content)))
    if new not in allowed:
        return block(f"需求 {num} 只能从 {old} 推进到 {' / '.join(sorted(allowed)) or '（无）'}，"
                     f"不能直接到 {new}。轻量模式跳转需先在 STATE 把「模式」记为 lite。")
    uuid, text = ctx.last_message()
    if not user_passed(text):
        return block(f"推进需求 {num} 到 {new} 需要用户在最新一条消息里明确回复「通过」。"
                     "回应疑问、提修改、说「好的」都不算。请先输出交付物和验收确认语，等用户回复。")
    return consume_auth(ctx, num, new, uuid)


def check_rollback(ctx, num, old, new):
    uuid, text = ctx.last_message()
    if ROLLBACK_PHRASE not in text:
        return block(f"把需求 {num} 从 {old} 回退到 {new} 需要用户明确说「{ROLLBACK_PHRASE}」。")
    return consume_auth(ctx, num, new, uuid)


def check_state_edit(ctx, tool, tool_input, path):
    num = os.path.basename(path)[len("STATE-"):-len(".md")]
    content = proposed_content(tool, tool_input, path)
    if content is None:
        return ALLOW
    old, new = extract_action(read_text(path)), extract_action(content)
    if new is None or new == old:
        return ALLOW
    if not ACTION_RE.match(new):
        return block(f"allowed_next_action 取值 {new} 不合法，合法值见 reference/checklist.md。")
    if old is None or not ACTION_RE.match(old):
        return ALLOW if new == "start_step_0" else block("新建 STATE 必须从 start_step_0 开始。")
    if is_free_transition(old, new):
        return ALLOW
    if rank(new) < rank(old):
        return check_rollback(ctx, num, old, new)
    return check_forward(ctx, num, old, new, content)


def check_current_edit(ctx, tool, tool_input, path):
    content = proposed_content(tool, tool_input, path)
    if content is None:
        return ALLOW
    num = content.strip()
    if num == GATE_OFF and GATE_OFF_PHRASE not in ctx.last_message()[1]:
        return block(f"关闭门控需要用户明确回复「{GATE_OFF_PHRASE}」。")
    ctx.remember(num)
    return ALLOW


def check_code_edit(ctx, path):
    num, action = ctx.current_action()
    if num == GATE_OFF:
        return ALLOW
    if not num:
        return block("未选定需求：先按 SKILL.md 选择或创建 STATE，并把需求编号写入 "
                     "workspace/states/.current，再改项目代码。")
    if action and CODE_EDIT_ACTIONS.match(action):
        return ALLOW
    return block(f"需求 {num} 当前 allowed_next_action = {action}，此阶段禁止修改项目代码 "
                 f"({path})。改代码只允许在 start_step_2_substep_N_impl 或 start_step_3。"
                 f"若是与本需求无关的临时改动，请用户回复「{GATE_OFF_PHRASE}」后把 .current 写成 off。")


def check_file_tool(ctx, tool, tool_input):
    raw = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not raw:
        return ALLOW
    base = ctx.payload.get("cwd") or os.getcwd()
    path = os.path.realpath(os.path.join(base, os.path.expanduser(raw)))
    name = os.path.basename(path)
    if os.path.dirname(path) == ctx.states:
        if name.startswith("STATE-") and name.endswith(".md"):
            return check_state_edit(ctx, tool, tool_input, path)
        if name == ".current":
            return check_current_edit(ctx, tool, tool_input, path)
    if any(is_under(path, root) for root in ctx.free_roots):
        return ALLOW
    return check_code_edit(ctx, path)


def check_bash(command):
    if STATE_NAME.search(command) and SHELL_WRITE.search(command):
        return block("禁止用 shell 改写 STATE 文件，请用 Edit/Write 工具（门控需要校验用户确认）。")
    if SHELL_WRITE_CURRENT.search(command):
        return block("禁止用 shell 写 .current，请用 Write 工具（hook 需要按会话记录当前需求）。")
    return ALLOW


def remind(ctx):
    num, action = ctx.current_action()
    if num == GATE_OFF:
        return ALLOW
    if not num:
        return 0, "", f"{TAG} 尚未选定需求（workspace/states/.current 为空）。"
    return 0, "", (f"{TAG} 当前需求 {num}，allowed_next_action = {action}。"
                   "只做这一步；推进 STATE 需要用户在本条消息里明确确认。")


def run(payload, skill_dir, home, tmp_roots=None):
    if tmp_roots is None:
        tmp_roots = ("/tmp", "/private/tmp", tempfile.gettempdir())
    ctx = Ctx(payload, skill_dir, home, tmp_roots)
    if payload.get("hook_event_name") == "UserPromptSubmit":
        return remind(ctx)
    tool, tool_input = payload.get("tool_name"), payload.get("tool_input") or {}
    if tool == "Bash":
        return check_bash(tool_input.get("command", ""))
    if tool in FILE_TOOLS:
        return check_file_tool(ctx, tool, tool_input)
    return ALLOW


def main():
    payload = {}
    try:
        payload = json.load(sys.stdin)
        skill_dir = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
        code, err, out = run(payload, skill_dir, os.path.expanduser("~"))
    except Exception as exc:  # 文件工具 fail-closed，其余放行，避免 hook 故障卡死会话
        fail_closed = isinstance(payload, dict) and payload.get("tool_name") in FILE_TOOLS
        code, out = (2 if fail_closed else 0), ""
        err = f"{TAG} hook 异常（{type(exc).__name__}: {exc}），请检查 hooks/gate.py。"
    if out:
        print(out)
    if err:
        print(err, file=sys.stderr)
    sys.exit(code)


if __name__ == "__main__":
    main()
