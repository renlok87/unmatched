"""Executable reference model of FS08CueDispatcher (CUE-DISPATCHER.md §3)."""
from __future__ import annotations

from .constants import fighter_clip, hero_entry, rows_by_id, short_name
from .table import move_params, move_schedule


class ReferenceDispatcher:
    """Исполняемая спецификация FS08CueDispatcher (CUE-DISPATCHER.md §3). Детерминирована, без мира."""

    def __init__(self, table, assets_present=None, assets_unloadable=()):
        self.rows = rows_by_id(table)
        self.present = assets_present or {}
        self.unloadable = set(assets_unloadable)
        self.lines = []
        self.seen = set()
        self.high_water = None
        self.recovered_seq = None
        self.reduced = False
        self.disconnected = False
        self.active = []  # {"id","subject","seq","start","end"}
        self.sfx_active = {}  # id -> [{"subject","seq","end"}]
        self.sfx_last = {}
        self.now = 0

    # -- helpers
    def _asset(self, cid, channel, subject=None):
        row = self.rows[cid]
        spec = row.get(channel)
        if not spec:
            return "none"
        key = {"vfx": "system", "sfx": "sound", "clip": "sequence"}[channel]
        # AU-S4: the sound of a CUE is played by FS08CueSound (`CUE sound` lines, banks of the table); the dispatcher's
        # sfx slot is filled only by a fixture's assets_present - like the C++ fixture resolver (S08CueDispatcherTests)
        # FX-01: vfx.system при status missing — плановый путь (ассета ещё нет), показ остаётся fallback
        planned = channel == "vfx" and spec.get("status") != "present"
        path = self.present.get(cid, {}).get(channel) or (spec.get(key) if channel != "sfx" and not planned else None)
        if not path and channel == "vfx" and not planned:
            hero = hero_entry(spec.get("by_hero"), subject)  # VS-6 F3 FX-28: система героя
            path = hero["system"] if hero else None
        if not path and channel == "clip":
            path = fighter_clip(spec, subject)
        if not path or path in self.unloadable:
            return "missing"
        return short_name(path)

    def _duration(self, row, event):
        if event.get("duration_ms") is not None:
            dur = int(event["duration_ms"])  # DE-018: показ с длиной постановки (скорость анимации)
        elif row.get("duration_per_step_ms"):
            # CUE-007: расписание 04 §6.3 — по всем перемещениям seq (seq_moves + order) или по одному этому
            moves = event.get("seq_moves") or [{"kind": event.get("move_kind", "move"), "steps": int(event.get("steps", 1))}]
            dur = int(round(move_schedule(moves, move_params(row))[int(event.get("order", 0))]["ms"]))
        elif event.get("duration_ms") is None:
            dur = row["duration_ms"] or 0
        rm = row["reduced_motion"]
        reduced = self.reduced and rm["mode"] != "keep"
        if reduced:
            dur = 0 if rm["mode"] == "snap" else min(dur, rm["max_ms"])
        return dur, reduced

    def _done(self, inst, t, cut):
        line = ("CUE fx done id=%s subject=%s seq=%s t=%d ms=%d cut=%s"
                % (inst["id"], inst["subject"], inst["seq"], t, t - inst["start"], cut))
        if inst.get("hold"):
            # DE-018 (§4 D12): пропускаемое удержание внутри показа; G5 меряет блокировку как ms − hold
            line += " hold=%d" % min(inst["hold"], t - inst["start"])
        self.lines.append(line)

    def _flush(self, t):
        due = sorted((i for i in self.active if i["end"] <= t), key=lambda i: (i["end"], i["order"]))
        for inst in due:
            self._done(inst, inst["end"], "0")
            self.active.remove(inst)
        for cid in list(self.sfx_active):
            self.sfx_active[cid] = [s for s in self.sfx_active[cid] if s["end"] > t]

    def _cut(self, pred, t, cut):
        for inst in sorted((i for i in self.active if pred(i)), key=lambda i: i["order"]):
            self._done(inst, t, cut)
            self.active.remove(inst)

    # -- API
    def feed(self, event):
        t = int(event["t"])
        if t < self.now:
            raise ValueError("время событий должно не убывать: %d < %d" % (t, self.now))
        self.now = t
        self._flush(t)
        kind = event["kind"]
        if kind == "advance":
            return
        if kind == "combat":
            # DE-018: строка постановки боя (CUE-DISPATCHER.md §5) — порядок полей как в событии
            extra = "".join(" %s=%s" % (k, v) for k, v in (event.get("fields") or {}).items())
            self.lines.append("CUE combat seq=%d stage=%s t=%d%s" % (int(event["seq"]), event["stage"], t, extra))
            return
        if kind == "settings":
            self.reduced = bool(event["reduced_motion"])
            self.lines.append("CUE settings reduced_motion=%d t=%d" % (int(self.reduced), t))
            return
        if kind == "reconnect":
            r = int(event["recovered_seq"])
            self.lines.append("CUE reconnect recovered_seq=%d t=%d" % (r, t))
            self._cut(lambda i: True, t, "reconnect")
            self.sfx_active.clear()
            self.recovered_seq = r
            self.high_water = r if self.high_water is None else max(self.high_water, r)
            self.disconnected = False
            return
        if kind != "cue":
            raise ValueError("unknown event kind %s" % kind)
        cid = event["id"]
        row = self.rows[cid]
        subject = event.get("subject") or row["subject"]
        seq = event.get("seq")
        seq_tok = "-" if seq is None else str(int(seq))
        head = "CUE fx id=%s subject=%s seq=%s t=%d" % (cid, subject, seq_tok, t)
        if row["source"] == "server":
            if seq is None:
                raise ValueError("%s: серверному CUE нужен seq" % cid)
            key = (cid, subject, int(seq))
            if key in self.seen:
                self.lines.append(head + " result=duplicate")
                return
            self.seen.add(key)
            # staged: CUE постановки (контакт DE-018, падение DE-019) идёт с seq своего боя после более новых
            # снапшотов — D3 к нему не применяется, D2 и D4 применяются (прогон C G-LIVE, 2026-10-05)
            if (self.recovered_seq is not None and seq <= self.recovered_seq) or (
                    not event.get("staged") and self.high_water is not None and seq < self.high_water):
                self.lines.append(head + " result=stale")
                return
            self.high_water = seq if self.high_water is None else max(self.high_water, seq)
        elif row["trigger"] == "net.disconnected":
            if self.disconnected:
                self.lines.append(head + " result=duplicate")
                return
            self.disconnected = True
        # прерывания и замена
        self._cut(lambda i: cid in self.rows[i["id"]]["interrupted_by"], t, "interrupt")
        if row["on_new_event"] != "cascade":
            cut = "jump" if row["on_new_event"] == "jump_to_final" else "replace"
            per_cue = row["replace_scope"] == "cue"
            self._cut(lambda i: i["id"] == cid and (per_cue or i["subject"] == subject), t, cut)
        dur, reduced = self._duration(row, event)
        vfx, clip = self._asset(cid, "vfx", subject), self._asset(cid, "clip", subject)
        sfx = self._asset(cid, "sfx")
        if sfx not in ("none", "missing"):
            conc = row["sfx"]["concurrency"]
            last = self.sfx_last.get(cid)
            if last is not None and conc["retrigger_ms"] and t - last < conc["retrigger_ms"]:
                sfx = "throttled"
            else:
                act = self.sfx_active.setdefault(cid, [])
                if conc["max_count"] and len(act) >= conc["max_count"]:
                    if conc["resolution"] == "PreventNew":
                        sfx = "limited"
                    else:
                        old = act.pop(0)
                        self.lines.append("CUE sfx stop id=%s subject=%s seq=%s t=%d reason=concurrency"
                                          % (cid, old["subject"], old["seq"], t))
                if sfx != "limited":
                    act.append({"subject": subject, "seq": seq_tok, "end": t + dur + int(event.get("hold_ms", 0))})
                    self.sfx_last[cid] = t
        mat = (row.get("material") or {}).get("cpd_param", "none")
        v = row.get("vfx")
        socket = v["socket"] if v and v["attach"] == "socket" else "-"
        hero = hero_entry((v or {}).get("by_hero"), subject) if socket != "-" else None
        if hero:
            socket = hero["socket"]  # VS-6 F3 FX-28: сокет — поле героя
        result = "fallback" if "missing" in (vfx, sfx, clip) else "spawned"
        self.lines.append(head + " vfx=%s sfx=%s clip=%s mat=%s socket=%s reduced=%d result=%s"
                          % (vfx, sfx, clip, mat, socket, int(reduced), result))
        hold = max(0, int(event.get("hold_ms", 0)))
        inst = {"id": cid, "subject": subject, "seq": seq_tok, "start": t, "end": t + dur + hold, "order": len(self.lines),
                "hold": hold}
        if dur + hold == 0:
            self._done(inst, t, "0")
        else:
            self.active.append(inst)

    def finish(self):
        self._flush(float("inf"))
        return self.lines


def run_reference(table, fixture):
    d = ReferenceDispatcher(table, fixture.get("assets_present"), fixture.get("assets_unloadable", ()))
    for e in fixture["events"]:
        d.feed(e)
    return d.finish()
