#!/usr/bin/env python3
"""
TELEGRAM PUSH CARDS — Binance Hunter trade telemetry.
Professional dark-theme cards for: SIGNAL, PRE-PUMP COIL, ENTRY, EXIT,
DAILY/WEEKLY RESULT, CATCH, ALERT, BOOT.
"""

import os
import threading
import time
from datetime import datetime, timedelta, timezone
import requests

try:
    from zoneinfo import ZoneInfo
except Exception:
    ZoneInfo = None

API = "https://api.telegram.org/bot%s/%s"

# ──────────────────────────────────────────────────────────────────────────────
# Formatting helpers
# ──────────────────────────────────────────────────────────────────────────────

def _tv(sym: str) -> str:
    """TradingView chart link for a Binance USDT symbol."""
    return f'<a href="https://www.tradingview.com/chart/?symbol=BINANCE%3A{sym}" target="_blank">{sym}</a>'

def _px(v) -> str:
    """Format price with appropriate precision."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "—"
    if v >= 1000:
        return f"{v:,.2f}"
    if v >= 1:
        return f"{v:.5f}"
    if v >= 0.01:
        return f"{v:.6f}"
    return f"{v:.8f}"

def _pct(v) -> str:
    """Format percentage with sign."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "—"
    return f"{v:+.2f}%"

def _usd(v) -> str:
    """Format USD with sign."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "—"
    sign = "−" if v < 0 else "+"
    return f"{sign}${abs(v):,.2f}"

def _stamp(ts=None) -> str:
    """Local timestamp with timezone offset."""
    d = datetime.fromtimestamp(ts or time.time())
    off = time.timezone if d.dst() == timedelta(0) else time.altzone
    total = -off
    sign = "+" if total >= 0 else "−"
    hh, mm = divmod(abs(total) // 3600, 60)
    tail = f"{sign}{hh:02d}" if mm == 0 else f"{sign}{hh:02d}:{mm:02d}"
    return f"{d.strftime('%Y-%m-%d %H:%M:%S')} {tail}"

def _icon(side: str) -> str:
    return "🟢" if str(side).upper() == "BUY" else "🔴"

def _bar(score: float, width: int = 10) -> str:
    """Visual score bar: ████░░░░░░ 70/100"""
    n = max(0, min(width, int(round(float(score) / 100 * width))))
    return "█" * n + "░" * (width - n) + f"  <b>{int(score)}/100</b>"

def _kv(label: str, value: str) -> str:
    return f"<b>{label}</b> <code>{value}</code>"

def _row(*pairs) -> str:
    """Join key-value pairs with spacing."""
    return "   ".join(f"<b>{k}</b> <code>{v}</code>" for k, v in pairs if v != "—")

def _section(title: str) -> str:
    return f"\n<b>── {title} ──</b>"

# ──────────────────────────────────────────────────────────────────────────────
# Card builders
# ──────────────────────────────────────────────────────────────────────────────

def card_signal(symbol: str, direction: str, score: int, source: str = "scanner", **kw) -> str:
    """SIGNAL card — order-flow / structure / catalyst entry signal."""
    d = _icon(direction)
    lines = [
        f"<b>◆ SIGNAL  ·  {_tv(symbol)}  ·  {d} {direction.upper()}</b>",
        "",
        f"⚡ <b>Confidence</b>  {_bar(score)}",
    ]

    # Market snapshot
    snap = _row(
        ("Price", _px(kw.get("price"))),
        ("Vol", f"{float(kw.get('vol', 0)):.2f}x"),
        ("5m", _pct(kw.get("mom"))),
        ("Imbal", f"{float(kw.get('imb', 0)):.2f}"),
    )
    if snap:
        lines.append(snap)

    # Technical structure
    if kw.get("ta_bias"):
        lines.append(f"🕯 <b>Fib/Gann</b>  <code>{kw['ta_bias']}</code>  <code>{kw.get('ta_score', '—')}</code>")
    if kw.get("flags"):
        fl = kw["flags"] if isinstance(kw["flags"], (list, tuple)) else [kw["flags"]]
        lines.append(f"🏁 <b>Flags</b>  <code>{', '.join(fl)[:50]}</code>")
    if kw.get("structure"):
        lines.append(f"🏗 <b>Struct</b>  <code>{str(kw['structure'])[:30]}</code>")
    if kw.get("tf"):
        lines.append(f"⏱ <b>TF</b>  <code>{kw['tf']}</code>")

    # Trade plan
    pl = kw.get("plan") or {}
    if pl.get("entry") is not None:
        lines.append(_section("TRADE PLAN"))
        lines.append(_row(("Entry", _px(pl.get("entry"))), ("Stop", f"{_px(pl.get('stop'))} ({_pct(pl.get('risk_pct'))})")))
        lines.append(_row(("TP1", _px(pl.get("tp1"))), ("TP2", _px(pl.get("tp2"))), ("TP3", _px(pl.get("tp3")))))
        lines.append(f"⚖ <b>R:R</b>  <code>{float(pl.get('rr', 0)):.2f}</code>")

    lines.append("")
    lines.append(f"📡 <b>Source</b>  <code>{source}</code>")
    lines.append(f"<i>BINANCE HUNTER · PAPER · {_stamp()}</i>")
    return "\n".join(lines)


def card_prepump(symbol: str, score: int, reasons=None, **kw) -> str:
    """PRE-PUMP COIL card — coiled setup before the move."""
    d = _icon(kw.get("direction", "BUY"))
    coiled = bool(kw.get("coiled", score >= 40))
    pl = kw.get("plan") or {}
    gates = kw.get("gates", [])

    lines = [
        f"<b>◇ PRE-PUMP COIL  ·  {_tv(symbol)}  ·  {d} {kw.get('direction', 'BUY').upper()}</b>",
        "",
        f"⚡ <b>Score</b>  {_bar(score)}  {d} <b>{kw.get('direction', 'BUY').upper()}</b>",
        "",
        f"💳 <b>Token</b>  {_tv(symbol)}  |  <code>{_px(kw.get('price'))}</code>",
        "",
        _row(
            ("Flow", f"${float(kw.get('bid_liq', 0)) + float(kw.get('ask_liq', 0)):,.0f}"),
            ("Spread", f"{float(kw.get('spread', 0)):.3f}%"),
            ("Vol", f"{float(kw.get('vol', 0)):.2f}x"),
        ),
        f"⏱ <b>5m</b>  <code>{kw.get('mom_pct', '—')}</code>   <b>TF</b>  <code>1m</code>",
        "",
    ]

    if pl.get("entry") is not None:
        lines.append(_section("PLAN"))
        lines.append(_row(("Entry", _px(pl.get("entry"))), ("Stop", f"{_px(pl.get('stop'))} ({_pct(pl.get('risk_pct'))})")))
        lines.append(_row(("TP1", _px(pl.get("tp1"))), ("TP2", _px(pl.get("tp2"))), ("TP3", _px(pl.get("tp3")))))
        lines.append(f"⚖ <b>R:R</b>  <code>{float(pl.get('rr', 0)):.2f}</code>")
        lines.append("")

    if gates:
        gate_str = "  ".join(
            f"{'✅' if g[0] == 'PASS' else '❌'} {g[1]}" for g in gates
        )
        lines.append(f"🚪 <b>Gates</b>  {gate_str}")
        lines.append("")

    lines.append(f"{'🔒' if coiled else '🔓'} <b>Coil</b>  <code>{'COILED' if coiled else 'BUILDING'}</code>")
    lines.append("")

    if reasons:
        lines.append(f"📝  {' · '.join(str(r) for r in reasons[:4])}")
        lines.append("")

    lines.append(f"<i>BINANCE HUNTER · PAPER · {_stamp()}</i>")
    return "\n".join(lines)


def card_entry(pos: dict, analysis: dict = None, entry_type: str = "order-flow") -> str:
    """ENTRY FILLED card — live/paper fill confirmation."""
    a = analysis or {}
    d = _icon(pos.get("side", ""))
    pl = pos.get("plan") or a.get("plan") or {}
    notional = (pos.get("quantity") or 0) * (pos.get("entry_price") or 0)

    lines = [
        f"<b>▲ ENTRY FILLED  ·  BINANCE HUNTER  ·  {_tv(pos.get('symbol', ''))}  ·  {d} {str(pos.get('side', '')).upper()}</b>",
        "",
        _row(("Price", _px(pos.get("entry_price"))), ("Qty", f"{pos.get('quantity', '—')}")),
        f"💵 <b>Notional</b>  <code>{_usd(notional)}</code>",
    ]

    if pos.get("order_flow_score") is not None:
        lines.append(f"⚡ <b>Score</b>  <code>{pos['order_flow_score']}/100</code>")
    if pos.get("volume_ratio"):
        lines.append(f"📊 <b>Volume</b>  <code>{float(pos['volume_ratio']):.2f}x</code>")

    tf = a.get("hunt_tf") or (a.get("struct") or {}).get("tf")
    if tf:
        lines.append(f"⏱ <b>TF</b>  <code>{tf}</code>")

    lines.append(f"📡 <b>Path</b>  <code>{entry_type}</code>")

    if a.get("ta"):
        t = a["ta"]
        lines.append(f"🕯 <b>Fib/Gann</b>  <code>{t.get('bias', '—')}  {t.get('score', '—')}/100</code>")
    if a.get("struct", {}).get("state"):
        s = a["struct"]
        lines.append(f"🏗 <b>Struct</b>  <code>{s.get('state')}  {s.get('score')}/100</code>")
    if a.get("feed_flags"):
        lines.append(f"🏁 <b>Flags</b>  <code>{', '.join(a['feed_flags'])[:50]}</code>")
    if a.get("catalyst"):
        lines.append(f"📰 <b>Catalyst</b>  <code>{float(a['catalyst']):.1f}</code>")

    if pl.get("entry") is not None:
        lines.append("")
        lines.append(_section("PLAN"))
        lines.append(_row(("Entry", _px(pl.get("entry"))), ("Stop", f"{_px(pl.get('stop'))} ({_pct(pl.get('risk_pct'))})")))
        lines.append(_row(("TP1", _px(pl.get("tp1"))), ("TP2", _px(pl.get("tp2")))))
        lines.append(f"⚖ <b>R:R</b>  <code>{float(pl.get('rr', 0)):.2f}</code>")

    lines.append("")
    lines.append(f"🆔 <b>Order ID</b>  <code>{pos.get('order_id', '—')}</code>")
    lines.append(f"📌 <b>Status</b>  <code>{pos.get('status', '—')}</code>")
    lines.append(f"<i>BINANCE HUNTER · PAPER · {_stamp()}</i>")
    return "\n".join(lines)


def card_exit(pos: dict, pnl: float, pnl_pct: float, reason: str) -> str:
    """POSITION CLOSED card — exit with P&L."""
    d = _icon(pos.get("side", ""))
    pnl_str = f"{pnl_pct:+.2f}%"

    lines = [
        f"<b>▼ POSITION CLOSED  ·  BINANCE HUNTER</b>",
        "",
        f"💱 <b>Symbol</b>  {_tv(pos.get('symbol', ''))}",
        f"📐 <b>Side</b>  <code>{pos.get('side', '')}</code>",
        _row(("Entry", _px(pos.get("entry_price"))), ("Exit", _px(pos.get("exit_price", pos.get("current_price"))))),
        f"📦 <b>Qty</b>  <code>{pos.get('quantity', '—')}</code>",
        f"💸 <b>P&L</b>  <code>{pnl_str}</code>  ({_usd(pnl)})",
        f"⚖ <b>R:R</b>  <code>{float(pos.get('rr', 0)):.2f}</code>",
        f"⚠ <b>Reason</b>  <code>{reason}</code>",
        f"<i>BINANCE HUNTER · PAPER · {_stamp()}</i>",
    ]
    return "\n".join(lines)


def card_result(period: str, s: dict) -> str:
    """DAILY / WEEKLY RESULT card — performance summary."""
    lines = [
        f"<b>📊 {period.upper()} RESULT  ·  BINANCE HUNTER</b>",
        "",
        _row(("Balance", f"${s.get('balance', 0):,.2f}"), ("P&L", f"{s.get('pnl_pct', 0):+.2f}%")),
        _row(("Trades", str(s.get("trades", 0))), ("Wins", str(s.get("wins", 0))), ("Win Rate", f"{(s.get('win_rate') or 0):.1f}%")),
        _row(("Avg R", f"{(s.get('avg_r') or 0):.2f}"), ("Best", f"{s.get('best', 0):+.2f}%"), ("Worst", f"{s.get('worst', 0):+.2f}%")),
        f"<i>BINANCE HUNTER · PAPER · {_stamp()}</i>",
    ]
    return "\n".join(lines)


def card_catch(symbol: str, action: str, **kw) -> str:
    """CATCH card — notable event (whale, wall, volume surge, etc.)."""
    lines = [
        f"<b>📋 CATCH  ·  BINANCE HUNTER</b>",
        "",
        f"💱 <b>Symbol</b>  {_tv(symbol)}",
        f"⚡ <b>Action</b>  <code>{action}</code>",
    ]
    if kw.get("price") is not None:
        lines.append(f"💰 <b>Price</b>  <code>{_px(kw['price'])}</code>")
    if kw.get("amount") is not None:
        lines.append(f"💵 <b>Amount</b>  <code>{kw['amount']}</code>")
    lines.append(f"<i>BINANCE HUNTER · PAPER · {_stamp()}</i>")
    return "\n".join(lines)


def card_alert(symbol: str, direction: str, price, alert_type: str, pct=None, note=None) -> str:
    """ALERT card — armed price/time alert triggered."""
    d = _icon(direction)
    lines = [
        f"<b>🚨 ALERT  ·  BINANCE HUNTER</b>",
        "",
        f"💱 <b>Symbol</b>  {_tv(symbol)}  {d}",
        f"⚠ <b>Alert</b>  <code>{alert_type}</code>",
    ]
    if price is not None:
        lines.append(f"💰 <b>Price</b>  <code>{_px(price)}</code>")
    if pct is not None:
        lines.append(f"📉 <b>Trigger</b>  <code>{_pct(pct)}</code>")
    if note:
        lines.append(f"📝 <b>Note</b>  <code>{note}</code>")
    lines.append(f"<i>BINANCE HUNTER · PAPER · {_stamp()}</i>")
    return "\n".join(lines)


def card_alert_armed(a: dict) -> str:
    return card_alert(a["symbol"], a["alert_type"], a.get("price"), a.get("alert_type"),
                      pct=a.get("pct"), note=a.get("note"))


def card_alert_fired(a: dict, price=None) -> str:
    return card_alert(a["symbol"], a["alert_type"], a.get("price") or price,
                      a.get("alert_type") or "",
                      pct=a.get("pct"), note=a.get("note"))


def card_boot(port: int, balance: float, target: float, sources: str = "") -> str:
    """BOOT card — hunter started."""
    lines = [
        f"<b>🚀 HUNTER ONLINE  ·  BINANCE HUNTER</b>",
        "",
        _row(("Port", str(port)), ("Balance", f"${balance:,.2f}"), ("Target", f"${target:,.2f}")),
    ]
    if sources:
        lines.append(f"📡 <b>Sources</b>  <code>{sources}</code>")
    lines.append(f"<i>BINANCE HUNTER · PAPER · {_stamp()}</i>")
    return "\n".join(lines)

# ──────────────────────────────────────────────────────────────────────────────
# NOTIFIER CLASS — Telegram push transport
# ──────────────────────────────────────────────────────────────────────────────

class Notifier:
    """Throttled Telegram push. Fail-closed: never breaks a hunting cycle."""

    def __init__(self, env_path=None):
        if env_path:
            self._load_env(env_path)
        self.bot = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
        self.chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
        self.lock = threading.Lock()
        self.sent = 0
        self.last_error = ""
        self.last_sent = 0.0
        self._botname = ""
        self._botname_ts = 0.0

        # Pre-pump-only audience (extra chat IDs that receive PRE-PUMP cards only)
        pp = os.environ.get("TELEGRAM_PREPUMP_CHAT_ID", "").strip()
        raw_chats = [c.strip() for c in pp.split(",") if c.strip()] if pp else []
        self.prepump_chats = []
        for cid in raw_chats:
            try:
                r = requests.post(API % (self.bot, "getChat"),
                                  json={"chat_id": cid}, timeout=5)
                if (r.json() or {}).get("ok"):
                    self.prepump_chats.append(cid)
            except Exception:
                pass

    @staticmethod
    def _load_env(path):
        try:
            if os.path.exists(path):
                with open(path, "r") as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith("#") and "=" in line:
                            k, v = line.split("=", 1)
                            v = v.split("#")[0].strip()  # strip inline comments
                            os.environ.setdefault(k.strip(), v.strip())
        except Exception:
            pass

    @property
    def enabled(self):
        return bool(self.bot and self.chat)

    def _call(self, method, payload, timeout=10):
        if not self.bot:
            self.last_error = "no bot token"
            return None
        try:
            r = requests.post(API % (self.bot, method), json=payload, timeout=timeout)
            j = r.json() if r.content else {}
            if not j.get("ok"):
                self.last_error = str(j.get("description", f"HTTP {r.status_code}"))[:120]
            return j
        except Exception as e:
            self.last_error = type(e).__name__
            return None

    def send(self, text: str, silent: bool = False, extra=None) -> bool:
        """Push one card. Fail-closed: never raises, never blocks the engine."""
        if not self.enabled:
            return False
        with self.lock:
            ok = self._send_to(self.chat, text, silent)
            for cid in (extra or []):
                try:
                    self._send_to(cid, text, True)
                except Exception:
                    pass
            return ok

    def _send_to(self, chat_id: str, text: str, silent: bool = False) -> bool:
        res = self._call("sendMessage", {
            "chat_id": chat_id, "text": text, "parse_mode": "HTML",
            "disable_web_page_preview": True, "disable_notification": bool(silent)
        })
        ok = bool((res or {}).get("ok"))
        if ok:
            self.sent += 1
            self.last_sent = time.time()
        return ok

    def send_prepump(self, text: str) -> bool:
        """PRE-PUMP only fan-out: primary chat plus the pre-pump-only audience."""
        return self.send(text, silent=False, extra=self.prepump_chats or [])

    def status(self) -> dict:
        return {
            "bot": self.bot[:10] + "..." if self.bot else "",
            "chat": self.chat,
            "enabled": self.enabled,
            "last_error": self.last_error or "",
            "last_sent": self.last_sent,
            "sent": self.sent,
            "prepump_chats": self.prepump_chats,
        }

    def discover_chat(self) -> bool:
        """Resolve chat id from the newest inbound update (user must message the bot once)."""
        j = self._call("getUpdates", {"limit": 20, "timeout": 0})
        best = None
        for u in (j or {}).get("result", []) or []:
            for key in ("message", "edited_message", "channel_post", "my_chat_member"):
                c = u.get(key) or {}
                ch = (c.get("chat") or {}).get("id")
                if ch:
                    best = ch
        if best:
            self.chat = str(best)
            self.enabled = True
        return bool(self.enabled)