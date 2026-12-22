#!/usr/bin/env python3
"""skill-yonetici: oturum kayıtlarından skill kullanımını sayar (salt okunur).

Claude Code her oturumu ~/.claude/projects/<proje>/<oturum>.jsonl dosyasına yazar; alt ajanlar
<proje>/<oturum>/subagents/*.jsonl altındadır. Bu script yalnızca skill adlarını, sayıları ve
zamanları okur. Konuşma içeriği çıktıya girmez, hiçbir yere yazılmaz.

Kullanım:
  oturum.py --oturum ID [--proje YOL] [--tablo | --ozet]
  oturum.py --oturum ID --gun 30 [...]    bu projenin son N gündeki bütün oturumları
  oturum.py --dosya KAYIT.jsonl [...]     belirli bir kayıt dosyası (test)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.dont_write_bytecode = True  # skill klasörüne __pycache__ yazılmasın
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ortak as o  # noqa: E402
import envanter  # noqa: E402

KOMUT = re.compile(r"<command-name>/([^<\s]{1,100})</command-name>")
KENDI = "skill-yonetici"


def kayit_bul(claude: Path, oturum: str | None, proje: Path):
    """(oturum dosyası, proje kayıt klasörü, uyarı)"""
    kok = claude / "projects"
    if oturum and re.fullmatch(r"[A-Za-z0-9-]{8,80}", oturum):
        bulunan = sorted(kok.glob(f"*/{oturum}.jsonl"))
        if bulunan:
            return bulunan[0], bulunan[0].parent, None
    slug = kok / re.sub(r"[^A-Za-z0-9]", "-", str(proje))
    if slug.is_dir():
        adaylar = sorted(slug.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
        if adaylar:
            return adaylar[0], slug, "Oturum kimliği bilinmiyor ya da bulunamadı; bu projenin en son değişen kaydı kullanıldı."
    raise o.Hata("Bu oturumun kaydı bulunamadı")


def dosyalar_topla(ana: list[Path]) -> list[tuple[Path, bool]]:
    sonuc = []
    for f in ana:
        sonuc.append((f, False))
        alt = f.parent / f.stem / "subagents"
        if alt.is_dir():
            sonuc += [(p, True) for p in sorted(alt.glob("*.jsonl"))]
    return sonuc


def say(dosyalar: list[tuple[Path, bool]], sinir: datetime | None = None) -> tuple[dict, int]:
    """(ad -> {claude, kullanici, alt_ajan, ilk, son}, okunamayan satır sayısı)

    sinir verilirse yalnızca o andan sonraki satırlar sayılır: eski bir oturum yeni devam ettirilmiş olabilir."""
    skills: dict[str, dict] = {}
    bozuk = 0

    def kaydet(ad: str, kim: str, zaman):
        s = skills.setdefault(ad, {"claude": 0, "kullanici": 0, "alt_ajan": 0, "ilk": None, "son": None})
        s[kim] += 1
        if zaman:
            s["ilk"] = min(filter(None, [s["ilk"], zaman]))
            s["son"] = max(filter(None, [s["son"], zaman]))

    for dosya, alt_ajan in dosyalar:
        try:
            satirlar = dosya.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for satir in satirlar:
            if '"Skill"' not in satir and "command-name" not in satir:
                continue
            try:
                d = json.loads(satir)
            except ValueError:
                bozuk += 1
                continue
            icerik = (d.get("message") or {}).get("content")
            zaman = d.get("timestamp")
            if sinir:
                an = o.zaman_coz(zaman)
                if an is None or an < sinir:
                    continue
            if d.get("type") == "assistant" and isinstance(icerik, list):
                for c in icerik:
                    if isinstance(c, dict) and c.get("type") == "tool_use" and c.get("name") == "Skill":
                        ad = (c.get("input") or {}).get("skill")
                        if isinstance(ad, str) and ad.strip():
                            kaydet(ad.strip().lstrip("/"), "alt_ajan" if alt_ajan or d.get("isSidechain") else "claude", zaman)
            elif d.get("type") == "user" and not d.get("isMeta") and not alt_ajan:
                metin = icerik if isinstance(icerik, str) else " ".join(
                    c.get("text", "") for c in icerik or [] if isinstance(c, dict) and c.get("type") == "text")
                if "<command-message>" not in metin:
                    continue
                for m in KOMUT.finditer(metin):
                    kaydet(m.group(1), "kullanici", zaman)
    return skills, bozuk


def kayit_projesi(dosya: Path) -> Path | None:
    """Kaydın ait olduğu proje klasörü (satırlardaki cwd alanı; içerik okunmaz)."""
    try:
        with open(dosya, encoding="utf-8", errors="replace") as f:
            for i, satir in enumerate(f):
                if i > 200:
                    break
                if '"cwd"' in satir:
                    try:
                        cwd = json.loads(satir).get("cwd")
                    except ValueError:
                        continue
                    if isinstance(cwd, str) and Path(cwd).is_dir():
                        return Path(cwd).resolve()
    except OSError:
        pass
    return None


def dizin_kur(t: dict) -> dict[str, dict]:
    """çağrı adı -> envanter girdisi"""
    dizin = {}
    for s in t["skills"]:
        adlar = [s["ad"]]
        if s["yer"] == "claude.ai":
            adlar.insert(0, f"anthropic-skills:{s['ad']}")
        for ad in adlar:
            dizin.setdefault(ad, s)
    return dizin


def rapor(claude: Path, proje: Path, oturum: str | None, dosya: str | None, gun: int | None,
          proje_acik: bool = True) -> dict:
    uyarilar = []
    sinir = datetime.now().astimezone() - timedelta(days=gun) if gun and not dosya else None
    if dosya:
        ana, kapsam = [Path(dosya).expanduser()], "dosya"
        if not proje_acik:
            proje = kayit_projesi(ana[0]) or proje
    else:
        f, klasor, uyari = kayit_bul(claude, oturum, proje)
        if uyari:
            uyarilar.append(uyari)
        if sinir:  # dosya tarihi yalnızca ön eleme; asıl süzme satırların kendi zamanıyla
            ana = sorted(p for p in klasor.glob("*.jsonl") if p.stat().st_mtime >= sinir.timestamp())
            kapsam = f"son {gun} gün"
        else:
            ana, kapsam = [f], "oturum"
    dosyalar = dosyalar_topla(ana)
    sayim, bozuk = say(dosyalar, sinir)
    if bozuk:
        uyarilar.append(f"{bozuk} kayıt satırı okunamadı (sayılmadı)")
    t = envanter.tara(claude, proje)
    dizin = dizin_kur(t)
    kullanilan, komutlar, kullanilan_yollar = [], {}, set()
    for ad, s in sorted(sayim.items(), key=lambda x: -(x[1]["claude"] + x[1]["kullanici"] + x[1]["alt_ajan"])):
        e = dizin.get(ad)
        if e is None and s["claude"] == 0 and s["alt_ajan"] == 0:
            komutlar["/" + ad] = s["kullanici"]  # yerleşik ya da skill olmayan komut (/compact, /model …)
            continue
        if e:
            kullanilan_yollar.add(e["yol"])
        kullanilan.append({
            "ad": e["ad"] if e else ad, "cagri_adi": ad, "yer": e["yer"] if e else "yerlesik-ya-da-bilinmiyor",
            "acilis": e["acilis"] if e else None, "toplam": s["claude"] + s["kullanici"] + s["alt_ajan"],
            "claude": s["claude"], "kullanici": s["kullanici"], "alt_ajan": s["alt_ajan"], "ilk": s["ilk"], "son": s["son"],
        })
    bekleyen = sorted(
        ({"ad": s["ad"], "yer": s["yer"], "acilis": s["acilis"], "aciklama_uzunlugu": s["aciklama_uzunlugu"]}
         for s in t["skills"] if s["acilis"] in ("claude-gerektiginde", "sadece-ad") and s["yol"] not in kullanilan_yollar),
        key=lambda x: -x["aciklama_uzunlugu"])
    return {
        "kapsam": kapsam, "oturum": oturum if not dosya else None, "oturum_sayisi": len(ana),
        "dosya_sayisi": len(dosyalar), "alt_ajan_dosyasi": sum(1 for _, alt in dosyalar if alt),
        "kullanilanlar": kullanilan, "bekleyenler": bekleyen,
        "bekleyen_aciklama_toplami": sum(min(b["aciklama_uzunlugu"], o.LIMIT_ACIKLAMA) for b in bekleyen if b["acilis"] == "claude-gerektiginde"),
        "komutlar": komutlar, "uyarilar": uyarilar,
    }


def ozet(r: dict) -> dict:
    digerleri = [k for k in r["kullanilanlar"] if k["ad"].split(":")[-1] != KENDI]  # plugin adıyla da (skill-yonetici:skill-yonetici)
    return {"kapsam": r["kapsam"], "kullanilan_skill": len(digerleri), "toplam_cagri": sum(k["toplam"] for k in digerleri),
            "bekleyen": len(r["bekleyenler"]), "uyarilar": r["uyarilar"]}


def tablo(r: dict) -> str:
    s = [f"Kapsam: {r['kapsam']} · {r['oturum_sayisi']} oturum · {r['alt_ajan_dosyasi']} alt ajan kaydı"]
    s.append("")
    s.append("Kullanılanlar:" if r["kullanilanlar"] else "Kullanılan skill yok.")
    gen = max([len(k["ad"]) for k in r["kullanilanlar"]] + [len(b["ad"]) for b in r["bekleyenler"]] + [20])
    for k in r["kullanilanlar"]:
        kim = ", ".join(x for x in (f"sen {k['kullanici']}" if k["kullanici"] else "",
                                     f"Claude {k['claude']}" if k["claude"] else "",
                                     f"alt ajan {k['alt_ajan']}" if k["alt_ajan"] else "") if x)
        yer = o.YER_ETIKETI.get(k["yer"], k["yer"])
        s.append(f"  {k['ad']:<{gen}} {k['toplam']:>3} kez ({kim}) · {yer} · son: {o.tr_tarih_saat(k['son'])}")
    s.append("")
    s.append("Hazırda bekleyip kullanılmayanlar (Claude kendiliğinden açabilir):" if r["bekleyenler"] else "Hazırda bekleyen skill yok.")
    for b in r["bekleyenler"]:
        s.append(f"  {b['ad']:<{gen}} {o.YER_ETIKETI.get(b['yer'], b['yer']):<10} açıklama {b['aciklama_uzunlugu']} karakter")
    if r["bekleyenler"]:
        s.append(f"  Toplam: her oturumda ~{r['bekleyen_aciklama_toplami']} karakter açıklama yükleniyor")
    if r["komutlar"]:
        s.append("")
        s.append("Diğer komutlar: " + ", ".join(f"{k} ({v})" for k, v in r["komutlar"].items()))
    for u in r["uyarilar"]:
        s.append(f"Uyarı: {u}")
    return "\n".join(s)


def main() -> int:
    ap = argparse.ArgumentParser(description="Oturum kayıtlarından skill kullanımı (salt okunur, yalnızca adlar ve sayılar).")
    ap.add_argument("--oturum", help="Oturum kimliği (${CLAUDE_SESSION_ID})")
    ap.add_argument("--dosya", help="Belirli bir kayıt dosyası")
    ap.add_argument("--gun", type=int, help="Bu projenin son N gündeki bütün oturumları")
    ap.add_argument("--proje", help="Proje klasörü (varsayılan: çalışma klasörü)")
    ap.add_argument("--tablo", action="store_true")
    ap.add_argument("--ozet", action="store_true")
    a = ap.parse_args()
    oturum = a.oturum if a.oturum and "${" not in a.oturum else None
    try:
        r = rapor(o.claude_dizini(), o.proje_dizini(a.proje), oturum, a.dosya, a.gun,
                  proje_acik=bool(a.proje and "${" not in a.proje))
    except o.Hata as e:
        o.cikti({"hata": str(e)})
        return 1
    if a.ozet:
        o.cikti(ozet(r))
    elif a.tablo:
        print(tablo(r))
    else:
        o.cikti(r)
    return 0


if __name__ == "__main__":
    sys.exit(o.json_ana(main))
