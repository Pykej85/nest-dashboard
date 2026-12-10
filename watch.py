"""Hlídač dashboardu pro Nest Hub.

Běží na pozadí na počítači doma a každou minutu zkontroluje, co Hub zobrazuje:
  * Hub je nečinný (spořič, hodiny, nic neběží) → pošle na něj dashboard,
  * na Hubu běží něco jiného (hudba, YouTube, …) → nechá ho být; až to skončí, dashboard vrátí,
  * v nočních hodinách (výchozí 23–6) dashboard vypne, aby Hub mohl zhasnout podle vlastního nastavení.

Spuštění:   pythonw watch.py              (bez okna)
            python  watch.py --once       (jen jedna kontrola, pro test)
            python3 watch.py --app-id XXXXXXXX   (vlastní Cast aplikace receiver.html místo DashCastu,
                                                  doporučeno – hlavně na Raspberry Pi, viz NAVOD-BEZ-PC.md)
Volby:      --device "Kuchyně"  --walk 5  --quiet 23-6  --interval 60  --app-id XXXXXXXX
            --host 192.168.4.113        Hub rovnou podle IP (bez hledání v síti – spolehlivější na Androidu)
            --hdo-url http://127.0.0.1:8765/api/plan   časy nízkého tarifu (HDO) z mostu → záložka HDO na dashboardu
            --active "po-pa 6:00-8:30 15:00-22:00; so-ne 7:30-22:00"
                                        rozvrh: dashboard jen v těchto časech, mimo ně ho vypne (nahrazuje --quiet)
Log:        watch.log vedle skriptu.

Běží na Windows i na Linuxu (Raspberry Pi). Potřebuje: pip install pychromecast
"""
import argparse
import datetime
import json
import logging
import os
import sys
import threading
import time
import urllib.parse
import urllib.request
import uuid

import pychromecast
from pychromecast.config import APP_BACKDROP, APP_DASHCAST
from pychromecast.controllers import BaseController
from pychromecast.controllers.dashcast import DashCastController

HERE = os.path.dirname(os.path.abspath(__file__))
BASE_URL = "https://pykej85.github.io/nest-dashboard/"
TOKEN_FILE = os.path.join(HERE, "golemio-token.txt")
NS = "urn:x-cast:cz.pykej.nestdashboard"  # stejný kanál jako v receiver.html a spustit.html

log = logging.getLogger("watch")


HDO_URL = None        # nastaví se z --hdo-url
_hdo_last: dict = {}  # poslední úspěšně načtené HDO (když most zrovna neodpovídá)


def hdo_params() -> dict:
    """Načte z mostu časy nízkého tarifu a převede je na parametry hdo / hdod / hdos pro index.html."""
    global _hdo_last
    if not HDO_URL:
        return {}
    try:
        with urllib.request.urlopen(HDO_URL, timeout=5) as r:
            tariff = (json.load(r) or {}).get("tariff") or {}
        auto = tariff.get("auto") or {}
        days = auto.get("days") if len(auto.get("days") or []) == 7 and any(auto["days"]) else tariff.get("days")
        q = {}
        if days and len(days) == 7 and any(days):
            q["hdo"] = "|".join((d or "").replace(" ", "") for d in days)
        today = datetime.date.today()
        upcoming = [(today + datetime.timedelta(days=i)).isoformat() for i in range(9)]
        dates = auto.get("dates") or {}
        sel = [f"{k}~{dates[k].replace(' ', '')}" for k in upcoming if k in dates]
        if sel:
            q["hdod"] = "|".join(sel)
            q.setdefault("hdo", "|".join([""] * 7))   # jen konkrétní dny z ČEZ, bez týdenního vzoru
        if q and tariff.get("signal"):
            q["hdos"] = str(tariff["signal"])
        _hdo_last = q
    except Exception as e:  # most neběží / síť – použít poslední známé časy
        log.warning("HDO z mostu nenačteno (%s) – používám poslední známé", e)
    return dict(_hdo_last)


def dashboard_params(walk: int) -> dict:
    q = {}
    try:
        with open(TOKEN_FILE, encoding="utf-8") as fh:
            tok = fh.read().strip()
        if tok:
            q["token"] = tok
    except FileNotFoundError:
        pass
    if walk:
        q["walk"] = str(walk)
    q.update(hdo_params())
    return q


def dashboard_url(walk: int) -> str:
    q = dashboard_params(walk)
    q["v"] = str(int(time.time()))  # jiná adresa pokaždé → Hub nevezme starou verzi z mezipaměti
    return BASE_URL + "?" + urllib.parse.urlencode(q)


class ReceiverController(BaseController):
    """Ovladač pro naši Cast aplikaci (receiver.html): spustí ji a pošle jí nastavení."""

    def __init__(self, app_id: str) -> None:
        super().__init__(NS, app_id)

    def receive_message(self, _message, _data) -> bool:
        return True  # receiver nic neposílá zpět


def in_quiet(rng, hour: int) -> bool:
    if not rng:
        return False
    a, b = rng
    return a <= hour < b if a <= b else (hour >= a or hour < b)


DAYS = {"po": 0, "ut": 1, "út": 1, "st": 2, "ct": 3, "čt": 3, "pa": 4, "pá": 4, "so": 5, "ne": 6}


def parse_active(spec: str) -> list:
    """„po-pa 6:00-8:30 15:00-22:00; so-ne 7:30-22:00“ → [(množina dnů, od_min, do_min), …]."""
    def minutes(t: str) -> int:
        h, _, m = t.partition(":")
        return int(h) * 60 + int(m or 0)

    rules = []
    for part in spec.lower().split(";"):
        words = part.split()
        if not words:
            continue
        days = set(range(7))
        if words[0][0].isalpha():
            a, _, b = words.pop(0).partition("-")
            a, b = DAYS[a], DAYS[b or a]
            days = {d % 7 for d in range(a, (b if b >= a else b + 7) + 1)}
        for w in words:
            f, t = w.split("-")
            rules.append((days, minutes(f), minutes(t)))
    if not rules:
        raise ValueError("prázdný rozvrh")
    return rules


def in_active(rules, now: datetime.datetime) -> bool:
    m, wd = now.hour * 60 + now.minute, now.weekday()
    for days, f, t in rules:
        if f <= t:
            if wd in days and f <= m < t:
                return True
        elif (wd in days and m >= f) or ((wd - 1) % 7 in days and m < t):  # přes půlnoc
            return True
    return False


def find_hub(name: str | None, host: str | None = None):
    """Vrátí (hub, browser). Browser (mDNS) musí běžet, dokud jsme připojení – používá ho i pro znovupřipojení."""
    if host:  # rovnou na IP – bez hledání v síti (mDNS na Androidu/Termuxu nemusí fungovat)
        info = pychromecast.models.CastInfo(
            services={pychromecast.models.HostServiceInfo(host, 8009)}, uuid=uuid.uuid5(uuid.NAMESPACE_DNS, host),
            model_name=None, friendly_name=name or host, host=host, port=8009, cast_type=None, manufacturer=None)
        hub = pychromecast.get_chromecast_from_cast_info(info, zconf=None, tries=1, timeout=10)
        hub.wait(timeout=20)
        return hub, None
    casts, browser = pychromecast.get_chromecasts(timeout=10)
    if name:
        casts = [c for c in casts if c.cast_info.friendly_name == name]
    else:
        casts = [c for c in casts if "hub" in (c.cast_info.model_name or "").lower()]
    if not casts:
        browser.stop_discovery()
        return None, None
    hub = casts[0]
    hub.wait(timeout=20)
    return hub, browser


def send_dashboard(hub, dash, url: str) -> bool:
    """Spustí DashCast a pošle do něj adresu. Čeká na spuštění – jinak by na Hubu zůstalo jen logo DashCastu."""
    # Běžící DashCast novou adresu nemusí načíst (drží starou stránku) → zavřít a spustit načisto.
    if hub.status and hub.status.app_id == APP_DASHCAST:
        hub.quit_app()
        for _ in range(20):
            time.sleep(0.5)
            if not hub.status or hub.status.app_id != APP_DASHCAST:
                break
        time.sleep(1)
    # Na potvrzení zprávy s adresou čekat nejde (DashCast na ni neodpovídá), čekáme tedy na spuštění aplikace
    # a adresu odešleme hned po něm sami – stejná zpráva, jakou posílá DashCastController.load_url(force=True).
    done, ok = threading.Event(), [False]

    def launched(success: bool, _resp=None) -> None:
        if success:
            dash.send_message({"url": url, "force": True, "reload": False, "reload_time": 0}, inc_session_id=True)
        ok[0] = success
        done.set()

    dash.launch(callback_function=launched)
    done.wait(timeout=30)
    return ok[0]


def send_receiver(hub, ctrl: ReceiverController, walk: int) -> bool:
    """Spustí vlastní Cast aplikaci (když už běží, jen pošle nastavení – není třeba ji zavírat)."""
    params = urllib.parse.urlencode(dashboard_params(walk))
    if hub.status and hub.status.app_id == ctrl.supporting_app_id:
        ctrl.send_message({"type": "config", "params": params})
        return True
    done, ok = threading.Event(), [False]

    def launched(success: bool, _resp=None) -> None:
        if success:
            ctrl.send_message({"type": "config", "params": params})
        ok[0] = success
        done.set()

    ctrl.launch(callback_function=launched)
    done.wait(timeout=30)
    return ok[0]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", help="název zařízení v Google Home (výchozí: první Nest Hub v síti)")
    ap.add_argument("--walk", type=int, default=5)
    ap.add_argument("--quiet", default="23-6", help="noční hodiny bez dashboardu, např. 23-6; 0 = nikdy")
    ap.add_argument("--interval", type=int, default=60)
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--app-id", help="App ID vlastní Cast aplikace (receiver.html); bez něj se použije DashCast")
    ap.add_argument("--host", help="IP adresa Hubu (přeskočí hledání v síti)")
    ap.add_argument("--hdo-url", help="adresa /api/plan mostu s tarifem HDO, např. http://127.0.0.1:8765/api/plan")
    ap.add_argument("--active", help='rozvrh, kdy má dashboard běžet, např. "po-pa 6:00-8:30 15:00-22:00; so-ne 7:30-22:00"')
    a = ap.parse_args()

    quiet = None if a.quiet == "0" else tuple(int(x) for x in a.quiet.split("-"))
    active = parse_active(a.active) if a.active else None
    global HDO_URL
    HDO_URL = a.hdo_url
    handlers = [logging.FileHandler(os.path.join(HERE, "watch.log"), encoding="utf-8")]
    if sys.stdout:  # pythonw nemá konzoli
        handlers.append(logging.StreamHandler(sys.stdout))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%d.%m. %H:%M:%S", handlers=handlers)
    log.info("Hlídač startuje (%s, kontrola po %s s, aplikace %s)",
             f"rozvrh {a.active}" if active else f"noc {a.quiet}", a.interval, a.app_id or "DashCast")
    our_app = a.app_id or APP_DASHCAST

    hub, browser, dash, last_cast, fails, need_send = None, None, None, 0.0, 0, True
    while True:
        try:
            if hub is None:
                hub, browser = find_hub(a.device, a.host)
                if hub is None:
                    log.info("Nest Hub v síti nenalezen – zkusím později")
                    raise LookupError
                dash = ReceiverController(a.app_id) if a.app_id else DashCastController()
                hub.register_handler(dash)
                log.info("Připojeno k %s (%s)", hub.cast_info.friendly_name, hub.cast_info.host)
                need_send = True   # po (znovu)připojení nevíme, jestli DashCast opravdu ukazuje stránku

            st = hub.status
            app = st.app_id if st else None
            name = st.display_name if st else None
            now = datetime.datetime.now()
            off = not in_active(active, now) if active else in_quiet(quiet, now.hour)

            if off:
                if app == our_app:
                    hub.quit_app()
                    log.info("%s – dashboard vypnut", "Mimo rozvrh" if active else "Noc")
            elif app in (None, APP_BACKDROP) or (app == our_app and need_send):
                if time.time() - last_cast > 45:
                    why = "Dashboard už běží – posílám nastavení znovu" if app == our_app else f"Hub byl nečinný ({name or 'nic'})"
                    if a.app_id:
                        ok = send_receiver(hub, dash, a.walk)
                    else:
                        ok = send_dashboard(hub, dash, dashboard_url(a.walk))
                    last_cast = time.time()
                    need_send = not ok
                    log.info("%s – dashboard %s", why, "zobrazen" if ok else "NEPOTVRZEN, zkusím znovu")
            elif app != our_app:
                log.debug("Na Hubu běží %s – nechávám být", name)
            fails = 0
        except LookupError:
            pass
        except Exception as e:  # síť, restart Hubu, …
            fails += 1
            log.warning("Chyba (%s): %s", fails, e)
            if fails >= 3 and hub is not None:
                try:
                    hub.disconnect(timeout=5)
                    if browser:
                        browser.stop_discovery()
                except Exception:
                    pass
                hub, browser, fails = None, None, 0
        if a.once:
            if browser:
                browser.stop_discovery()
            break
        time.sleep(a.interval)


if __name__ == "__main__":
    main()
