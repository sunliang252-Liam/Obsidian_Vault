# -*- coding: utf-8 -*-
"""send_report_mail.py — 通用日报邮件发送器（复用 ~/.dsh/config/mail.json 与 ann-daily 的渲染逻辑）。

与 ann-daily 那个 send_mail.py 的区别：**保留全部小节**（不按公告日报的白名单裁剪），
适合龙虎榜、行业、复盘等任意 Markdown 日报。

用法:
    python tools/send_report_mail.py --report raw/daily/2026-12-10_龙虎榜日报.md
    python tools/send_report_mail.py --report <md> --subject "自定义标题" --to a@b.com
    python tools/send_report_mail.py --report <md> --dry-run     # 只生成 HTML 预览
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import smtplib
import ssl
import sys
from email.header import Header
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr, formatdate
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

MAIL_CFG = Path.home() / ".dsh" / "config" / "mail.json"
ANN_SCRIPT = Path.home() / ".dsh" / "skills" / "ann-daily" / "scripts" / "send_mail.py"


def load_cfg() -> dict:
    cfg = {}
    if MAIL_CFG.exists():
        cfg = json.loads(MAIL_CFG.read_text(encoding="utf-8"))
    for k, env in (("host", "MAIL_HOST"), ("port", "MAIL_PORT"), ("user", "MAIL_USER"),
                   ("password", "MAIL_PASSWORD")):
        if os.environ.get(env):
            cfg[k] = os.environ[env]
    if os.environ.get("MAIL_TO"):
        cfg["to"] = [x.strip() for x in os.environ["MAIL_TO"].split(",") if x.strip()]
    if isinstance(cfg.get("port"), str):
        cfg["port"] = int(cfg["port"])
    return cfg


def load_renderer():
    """复用 ann-daily 的 Markdown→HTML 渲染，但改成「保留全部小节」。"""
    spec = importlib.util.spec_from_file_location("ann_send_mail", ANN_SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.pick_sections = lambda body: body.strip()  # 不裁剪
    return m


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", required=True)
    ap.add_argument("--subject", default=None)
    ap.add_argument("--to", nargs="*", default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    report = Path(args.report)
    if not report.exists():
        raise SystemExit(f"报告不存在: {report}")

    cfg = load_cfg()
    renderer = load_renderer()
    to = args.to or cfg.get("to") or []
    if isinstance(to, str):
        to = [to]
    missing = [k for k in ("host", "user", "password") if not cfg.get(k)]
    if not to:
        missing.append("to")

    subj, html, _ = renderer.build(str(report), to, cfg, args.subject)
    if not args.subject:
        # 用报告自己的 H1 当标题（避免 ann-daily 的公告日报默认标题）
        m = re.search(r"^#\s+(.+)$", report.read_text(encoding="utf-8-sig"), re.M)
        subj = m.group(1).strip() if m else report.stem

    if args.dry_run or missing:
        preview = report.with_suffix(".mail-preview.html")
        preview.write_text(html, encoding="utf-8")
        print(json.dumps({"ok": not missing, "dry_run": True, "missing": missing,
                          "subject": subj, "to": to, "preview": str(preview)},
                         ensure_ascii=False, indent=1))
        return 0 if not missing else 3

    msg = MIMEMultipart("mixed")
    msg["Subject"] = Header(subj, "utf-8")
    msg["From"] = formataddr((str(Header(cfg.get("from_name", "数据日报"), "utf-8")), cfg["user"]))
    msg["To"] = ", ".join(to)
    msg["Date"] = formatdate(localtime=True)

    alt = MIMEMultipart("alternative")
    alt.attach(MIMEText(re.sub(r"<[^>]+>", "", html), "plain", "utf-8"))
    alt.attach(MIMEText(html, "html", "utf-8"))
    msg.attach(alt)

    att = MIMEApplication(report.read_bytes(), _subtype="octet-stream")
    att.add_header("Content-Disposition", "attachment", filename=("utf-8", "", report.name))
    msg.attach(att)

    try:
        if cfg.get("ssl", True):
            srv = smtplib.SMTP_SSL(cfg["host"], int(cfg.get("port", 465)), timeout=30,
                                   context=ssl.create_default_context())
        else:
            srv = smtplib.SMTP(cfg["host"], int(cfg.get("port", 587)), timeout=30)
            srv.starttls()
        srv.login(cfg["user"], cfg["password"])
        srv.sendmail(cfg["user"], to, msg.as_string())
        srv.quit()
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": f"{type(e).__name__}: {e}", "to": to},
                         ensure_ascii=False))
        return 1

    print(json.dumps({"ok": True, "sent_to": to, "subject": subj, "attachment": report.name},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
