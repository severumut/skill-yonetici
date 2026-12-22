#!/usr/bin/env python3
"""skill-yonetici: find-skills'in arama adımı (npx skills find), telemetri kapalı ve sürüm sabit.

Sorgu skills.sh'ye gider. Sorguya şirket içi proje, müşteri ya da kişi adı yazılmaz.
Hiçbir şey kurmaz. Ham çıktıdaki her sonuç satırı ya "sonuclar"a ya da "taninmayan_satirlar"a girer;
böylece elenen her aday sayılabilir. Çıktıdaki skills.sh bağlantısı sayısı sonuç sayısıyla karşılaştırılır,
tutmazsa "uyarilar"a yazılır.

Kullanım:
  ara.py "sorgu kelimeleri" [--owner SAHIP] [--ham]
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True  # skill klasörüne __pycache__ yazılmasın
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ortak as o  # noqa: E402

ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07")
# skills@1.10.1 find çıktısı (dist/cli.mjs): her sonuç için "<kaynak>@<ad>[ <N> installs]" ve "└ https://skills.sh/<slug>".
# Kaynak GitHub deposu (sahip/depo) ya da alan adı (well-known) olabilir; kurulum sayısı 0 ise satırda hiç yazmaz.
SONUC = re.compile(r"^(?P<kaynak>[^\s@]+)@(?P<skill>\S(?:.*?\S)?)(?:\s+(?P<kurulum>[\d.,]+\s*[KMB]?)\s+installs?)?$")
URL = re.compile(r"^[└`|\\-]*\s*(?P<url>https?://\S+)$")
SKILLS_SH_URL = re.compile(r"^└\s*https://skills\.sh/\S+$")
GITHUB = re.compile(r"^[A-Za-z0-9-]+/[A-Za-z0-9_.-]+$")  # GitHub sahip adında nokta olmaz
ALAN_ADI = re.compile(r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)*\.(?:[a-z]{2,}|xn--[a-z0-9-]{2,})(?::\d+)?$", re.I)
DIGER = re.compile(r"^[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+$")
KISMI = re.compile(r'^(?:No skills matched every term in ".*"\. Partial matches:|Partial matches \(some terms of ".*"\):)$')
BILINEN = (re.compile(r"^Install with\b"), re.compile(r"^No skills found", re.I), re.compile(r"^Searching", re.I), KISMI)


def kaynak_turu(kaynak: str) -> str | None:
    """github: sahip/depo (getir.py indirebilir) · alan-adi: well-known kaynak (getir.py indiremez) · diger."""
    if GITHUB.match(kaynak):
        return "github"
    if ALAN_ADI.match(kaynak):
        return "alan-adi"
    if DIGER.match(kaynak):
        return "diger"
    return None


def kurulum_sayisi(metin: str) -> int | None:
    m = re.fullmatch(r"([\d.,]+)\s*([KMB]?)", metin.strip())
    if not m:
        return None
    try:
        sayi = float(m.group(1).replace(",", ""))
    except ValueError:
        return None
    return int(round(sayi * {"": 1, "K": 1_000, "M": 1_000_000, "B": 1_000_000_000}[m.group(2)]))


def cozumle(cikti: str) -> dict:
    sonuclar, taninmayan, bilinen = [], [], []
    kismi = False
    url_satiri = 0
    for ham in cikti.splitlines():
        satir = ANSI.sub("", ham).strip()
        if not satir:
            continue
        if any(b.match(satir) for b in BILINEN):
            bilinen.append(satir[:300])
            kismi = kismi or bool(KISMI.match(satir))
            continue
        if SKILLS_SH_URL.match(satir):
            url_satiri += 1
        m = SONUC.match(satir)
        tur = kaynak_turu(m.group("kaynak")) if m else None
        if m and tur:
            metin = re.sub(r"\s+", "", m.group("kurulum") or "")
            sonuclar.append({"sira": len(sonuclar) + 1, "kaynak": m.group("kaynak"), "kaynak_turu": tur,
                             "skill": m.group("skill"), "kurulum_metin": metin or "0",
                             "kurulum": kurulum_sayisi(metin) if metin else 0,
                             "eslesme": "kismi" if kismi else "tam", "url": None})
            continue
        u = URL.match(satir)
        if u and sonuclar and sonuclar[-1]["url"] is None:
            sonuclar[-1]["url"] = u.group("url")
            continue
        taninmayan.append(satir[:300])
    turler: dict[str, int] = {}
    for s in sonuclar:
        turler[s["kaynak_turu"]] = turler.get(s["kaynak_turu"], 0) + 1
    uyarilar = []
    if url_satiri != len(sonuclar):
        uyarilar.append(f"Çıktıda {url_satiri} skills.sh bağlantısı var ama {len(sonuclar)} sonuç ayrıştırıldı; "
                        "eksik ya da fazla sayılmış sonuç olabilir, taninmayan_satirlar'a bak")
    if taninmayan:
        uyarilar.append(f"{len(taninmayan)} satır tanınmadı (taninmayan_satirlar); bunları kullanıcıya göster")
    return {"sonuclar": sonuclar, "taninmayan_satirlar": taninmayan, "bilgi_satirlari": bilinen,
            "url_satiri": url_satiri, "kaynak_turleri": turler,
            "kismi_eslesme": sum(1 for s in sonuclar if s["eslesme"] == "kismi"), "uyarilar": uyarilar}


def ara(sorgu: str, sahip: str | None) -> dict:
    komut = ["npx", "--yes", o.NPX_SKILLS, "find", sorgu] + (["--owner", sahip] if sahip else [])
    try:
        with o.npx_klasoru() as k:
            r = subprocess.run(komut, env=o.npx_ortami(), stdin=subprocess.DEVNULL, capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=120, cwd=str(k))
    except FileNotFoundError:
        raise o.Hata("npx bulunamadı (Node.js gerekli)") from None
    except subprocess.TimeoutExpired:
        raise o.Hata("Arama 120 saniyede tamamlanmadı") from None
    cikti = (r.stdout or "") + ("\n" + r.stderr if r.stderr else "")
    c = cozumle(cikti)
    return {"komut": " ".join(komut), "telemetri": "kapalı (DISABLE_TELEMETRY=1, DO_NOT_TRACK=1)",
            "cikis_kodu": r.returncode, "ham_satir": len(cikti.splitlines()), "sonuc_sayisi": len(c["sonuclar"]),
            **c, "_ham": cikti}


def main() -> int:
    ap = argparse.ArgumentParser(description="npx skills find (telemetri kapalı, sürüm sabit). Hiçbir şey kurmaz.")
    ap.add_argument("sorgu")
    ap.add_argument("--owner", help="Yalnızca bu GitHub sahibinin skill'leri")
    ap.add_argument("--ham", action="store_true", help="Ham çıktıyı da ekle (eşdeğerlik testi için)")
    a = ap.parse_args()
    if not a.sorgu.strip():
        o.cikti({"hata": "Sorgu boş"})
        return 1
    try:
        s = ara(a.sorgu.strip(), a.owner)
    except o.Hata as e:
        o.cikti({"hata": str(e)})
        return 1
    ham = s.pop("_ham")
    if a.ham:
        s["ham_cikti"] = ANSI.sub("", ham)
    o.cikti(s)
    return 0 if s["cikis_kodu"] == 0 else 1


if __name__ == "__main__":
    sys.exit(o.json_ana(main))
