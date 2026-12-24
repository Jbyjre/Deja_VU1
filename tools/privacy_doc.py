#!/usr/bin/env python3
"""
Writes docs/privacy.md from frontend/privacy.json, the one list of what can leave this computer.

    python3 tools/privacy_doc.py

tests/test_privacy.py fails when the file and the list disagree, and when the code can reach an address the list does not name.
"""

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "frontend", "privacy.json")
TARGET = os.path.join(ROOT, "docs", "privacy.md")


def render(data):
    lines = [
        "# What leaves this computer", "", data["summary"], "",
        "This page is made from `frontend/privacy.json`, the list the Settings card shows. "
        "`tests/test_privacy.py` fails when the code can reach an address that is not on it.", "",
        "Deja Vu1 never sends:", ""
    ]
    lines += [f"- {item}" for item in data["never"]]
    for scope, heading in (("internet", "Connections to the internet"),
                           ("your network", "Connections on your own network")):
        lines += ["", f"## {heading}", ""]
        for item in data["connections"]:
            if item["scope"] != scope:
                continue
            lines += [f"### {item['title']}", "",
                      f"- **Where:** {', '.join(item['hosts'])}",
                      f"- **When:** {item['when']}",
                      f"- **What is sent:** {item['sends']}",
                      f"- **How to stop it:** {item['stop']}"]
            if item["code"]:
                lines.append("- **Code:** "
                             + ", ".join(f"`backend/{name}`" for name in item["code"]))
            lines.append("")
    while lines and lines[-1] == "":
        lines.pop()
    lines += ["", f"List last updated {data['updated']}.", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    with open(SOURCE, encoding="utf-8") as fh:
        text = render(json.load(fh))
    with open(TARGET, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print("wrote docs/privacy.md")
