"""通用知识记录提醒（UserPromptSubmit）：识别纠正、意见或业务事实，提醒按知识协议记录。"""
import argparse
import json
import re
import sys

SIGNAL = re.compile(
    r"不对|不是|错了|应该|不要|别|下次|记住|以后|注意|改成|其实|口径|规则是"
    r"|表|字段|含义|代表|对应|是指|取值|枚举"
    r"|为什么|为啥|为何|干嘛|凭什么|谁让|没让|没要求|不该|不用|不需要|多余|漏了|少了|不能这样|怎么又|我说过"
)


def reminder(prompt, skill):
    if not SIGNAL.search(prompt or ""):
        return ""
    return (f"[{skill} 知识记录] 这条消息可能含纠正、意见或业务事实（表、字段含义、口径等）："
            "按 ~/.claude/knowledge/README.md 的知识协议分类——业务知识写共享库 business/，"
            f"{skill} 自己的做法写本 skill 目录的 learned/；本 skill 若有补充规则（如暂存、复盘升级），按其执行。")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--skill", required=True)
    args = parser.parse_args(argv)
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        return 0
    prompt = payload.get("prompt") if isinstance(payload, dict) else None
    out = reminder(prompt if isinstance(prompt, str) else "", args.skill)
    if out:
        print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
