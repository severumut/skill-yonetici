#!/usr/bin/env python3
"""skill-yonetici: popüler skill listeleri. Yalnızca herkese açık iki sayfayı okur; hiçbir şey kurmaz, dosya bırakmaz.

Kullanım:
  populer.py yildiz  [--donem gun|hafta|ay]          GitHub'ın trend sayfalarında o dönemde en çok yıldız alan depolar
  populer.py kurulum [--sirala hafta|toplam|yeni]    skills.sh'de en çok kurulan skill'ler
             [--resmi]                               yalnızca skills.sh'nin resmi saydığı kaynaklar
Ortak: --kelime K (depo ve skill adında, yildiz'da açıklamada da süzer; dışarıya gönderilmez), --adet N (varsayılan 20)
       Birden çok kelimede hepsi geçmeli; boşluk, tire ve alt çizgi eşdeğerdir ("code review" = "code-review").

Kapsam sınırlıdır ve çıktıda "kapsam" alanında yazar: yildiz yalnızca trend sayfalarına girmiş depoları,
kurulum yalnızca skills.sh ana sayfasındaki listeyi (toplam kuruluma göre ilk birkaç yüz skill) görür.
Sayfaların yapısı değişirse ya da sıralama ölçüsü okunamazsa liste dönmez, "hata" döner.
"""
from __future__ import annotations

import argparse
import html
import http.client
import json
import os
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True  # skill klasörüne __pycache__ yazılmasın
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import getir  # noqa: E402
import ortak as o  # noqa: E402

HAFTA = 8  # skills.sh'nin skill başına verdiği haftalık kurulum sayısı
LIMIT_SAYFA = 5 * 1024 * 1024
TREND = "https://github.com/trending"
SKILLS_SH = "https://www.skills.sh/"
DONEMLER = {"gun": ("daily", "today"), "hafta": ("weekly", "this week"), "ay": ("monthly", "this month")}
DILLER = ("", "python", "typescript", "javascript", "shell", "html")  # genel liste ve skill depolarının sık göründüğü diller
MAKALE = re.compile(r'<article class="Box-row">.*?</article>', re.S)
DEPO = re.compile(r'<h2.*?href="/([A-Za-z0-9-]+/[A-Za-z0-9_.-]+)"', re.S)
ACIKLAMA = re.compile(r'<p class="col-9[^"]*">(.*?)</p>', re.S)
TOPLAM_YILDIZ = re.compile(r'/stargazers"[^>]*>.*?</svg>\s*([\d,]+)', re.S)
SKILL_IZI = re.compile(r"skill", re.I)
AKIS = re.compile(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)')


def sayfa(url: str) -> str:
    istek = urllib.request.Request(url, headers={"User-Agent": "skill-yonetici"})
    try:
        with urllib.request.build_opener(getir._YalnizcaHttps).open(istek, timeout=25) as r:
            ham = r.read(LIMIT_SAYFA + 1)
    except (OSError, http.client.HTTPException) as e:  # ikincisi: yarıda kesilen yanıt
        raise o.Hata(f"{url} okunamadı: {e}") from None
    if len(ham) > LIMIT_SAYFA:
        raise o.Hata(f"{url} beklenenden büyük, okunmadı")
    return ham.decode("utf-8", "replace")


def _sayi(m: re.Match | None) -> int | None:
    return int(m.group(1).replace(",", "")) if m else None


def _duz(metin: str) -> str:
    return re.sub(r"[\s_-]+", " ", metin.casefold()).strip()


def eslesir(kelime: str | None, metin: str) -> bool:
    metin = _duz(metin)
    return all(k in metin for k in _duz(kelime or "").split())


def trend_coz(metin: str, donem: str) -> list[dict]:
    kazanilan = re.compile(r"([\d,]+)\s+stars?\s+" + DONEMLER[donem][1])
    sonuc = []
    for a in MAKALE.findall(metin):
        depo = DEPO.search(a)
        if depo:
            acik = ACIKLAMA.search(a)
            # Açıklamayı depo sahibi yazar; "9,999 stars this week" gibi bir metin sayaç sanılmasın
            sayaclar = ACIKLAMA.sub("", a)
            sonuc.append({"depo": depo.group(1), "donem_yildizi": _sayi(next(reversed([*kazanilan.finditer(sayaclar)]), None)),
                          "toplam_yildiz": _sayi(TOPLAM_YILDIZ.search(sayaclar)),
                          "aciklama": html.unescape(re.sub(r"<[^>]+>|\s+", " ", acik.group(1))).strip()[:300] if acik else ""})
    return sonuc


def kurulum_coz(metin: str) -> list[dict]:
    """skills.sh ana sayfasına gömülü liste. weeklyInstalls 8 haftadır, eskiden yeniye; sonuncusu tamamlanmış son hafta."""
    try:
        akis = "".join(json.loads(p) for p in AKIS.findall(metin))
        ham, _ = json.JSONDecoder().raw_decode(akis[akis.index('"initialSkills":') + len('"initialSkills":'):])
        sonuc = []
        for x in ham:
            h = x.get("weeklyInstalls") or []
            sonuc.append({"skill": x["skillId"], "kaynak": x["source"], "toplam": int(x["installs"]),
                          "son_hafta": h[-1] if h else None, "onceki_hafta": h[-2] if len(h) > 1 else None, "hafta_sayisi": len(h),
                          "resmi": bool(x.get("isOfficial")),
                          # ilk haftası boş ve kurulumlarının çoğu bu 8 haftada: listeye yeni girmiş
                          "yeni": len(h) == HAFTA and h[0] == 0 and h[-1] > 0 and sum(h) * 2 > x["installs"]})
    except (ValueError, KeyError, TypeError, AttributeError):
        raise o.Hata("skills.sh sayfasının yapısı değişmiş, liste okunamadı") from None
    if not sonuc:
        raise o.Hata("skills.sh sayfasında liste bulunamadı")
    return sonuc


def yildiz(donem: str, kelime: str | None, adet: int) -> dict:
    def al(dil):
        try:
            liste = trend_coz(sayfa(f"{TREND}{'/' + dil if dil else ''}?since={DONEMLER[donem][0]}"), donem)
            return liste, None if liste else f"trend/{dil or 'genel'}: listede depo bulunamadı"
        except o.Hata as e:
            return [], str(e)
    def bilinen_kaynaklar():
        try:
            return {s["kaynak"].casefold() for s in kurulum_coz(sayfa(SKILLS_SH))}, None
        except o.Hata as e:
            return set(), f"skills.sh ile eşleştirilemedi, adında 'skill' geçmeyen skill depoları diger_depolar'da olabilir: {e}"
    with ThreadPoolExecutor(max_workers=len(DILLER) + 1) as h:
        bilinen_isi = h.submit(bilinen_kaynaklar)
        sayfalar = list(h.map(al, DILLER))
    bilinen, uyari = bilinen_isi.result()
    uyarilar = [u for _, u in sayfalar if u] + ([uyari] if uyari else [])
    depolar = {d["depo"]: d for liste, _ in sayfalar for d in liste}
    if not depolar:
        raise o.Hata("GitHub trend sayfaları okunamadı: " + "; ".join(uyarilar[:2]))
    eksik = sum(d["donem_yildizi"] is None for d in depolar.values())
    if eksik == len(depolar):
        raise o.Hata("GitHub trend sayfasının yapısı değişmiş: hiçbir depoda dönem yıldızı okunamadı, sıralama yapılamaz")
    if eksik:
        uyarilar.append(f"{eksik} depoda dönem yıldızı okunamadı; bunlar listenin sonunda")
    sirali = sorted(depolar.values(), key=lambda d: -(d["donem_yildizi"] or 0))
    sirali = [d for d in sirali if eslesir(kelime, f"{d['depo']} {d['aciklama']}")]
    skill = [d for d in sirali if d["depo"].casefold() in bilinen or SKILL_IZI.search(f"{d['depo']} {d['aciklama']}")]
    diger = [d for d in sirali if d not in skill]
    return {"liste": "yildiz", "donem": donem, "taranan_depo": len(depolar), "eslesen": len(skill),
            "skill_depolari": skill[:adet], "diger_depolar": diger[:adet],
            "kapsam": "Yalnızca GitHub'ın trend sayfalarına girmiş depolar (genel liste ve 5 dil). skill_depolari, adında ya da "
                      "açıklamasında 'skill' geçen veya skills.sh listesinde olanlardır; içinde SKILL.md olduğu getir.py --liste ile doğrulanır.",
            "uyarilar": uyarilar}


def kurulum(sirala: str, resmi: bool, kelime: str | None, adet: int) -> dict:
    hepsi = kurulum_coz(sayfa(SKILLS_SH))
    uyarilar = []
    if sirala != "toplam":
        eksik = sum(s["hafta_sayisi"] != HAFTA if sirala == "yeni" else s["son_hafta"] is None for s in hepsi)
        if eksik == len(hepsi):
            raise o.Hata("skills.sh sayfasının yapısı değişmiş: haftalık kurulumlar okunamadı. --sirala toplam çalışabilir")
        if eksik:
            uyarilar.append(f"{eksik} skill'in haftalık kurulumu eksik; " + ("yeni olup olmadıkları bilinmiyor" if sirala == "yeni"
                                                                             else "bunlar listenin sonunda"))
    secilen = [s for s in hepsi if (not resmi or s["resmi"]) and (sirala != "yeni" or s["yeni"])
               and eslesir(kelime, f"{s['kaynak']} {s['skill']}")]
    alan = "toplam" if sirala == "toplam" else "son_hafta"
    secilen.sort(key=lambda s: -(s[alan] or 0))
    return {"liste": "kurulum", "sirala": sirala, "taranan_skill": len(hepsi), "eslesen": len(secilen), "sonuclar": secilen[:adet],
            "kapsam": f"skills.sh ana sayfasındaki {len(hepsi)} skill (toplam kurulumu en yüksek olanlar); daha az kurulanlar burada "
                      "görünmez. son_hafta tamamlanmış son haftadır. yeni: listeye son 8 haftada girenler.",
            "uyarilar": uyarilar}


def main() -> int:
    ortak_ap = argparse.ArgumentParser(add_help=False)
    ortak_ap.add_argument("--kelime", help="Depo ve skill adında (yildiz: açıklamada da) süzer; dışarıya gönderilmez")
    ortak_ap.add_argument("--adet", type=int, default=20)
    ap = argparse.ArgumentParser(description="Popüler skill listeleri. Hiçbir şey kurmaz.")
    alt = ap.add_subparsers(dest="liste", required=True)
    p = alt.add_parser("yildiz", parents=[ortak_ap])
    p.add_argument("--donem", choices=tuple(DONEMLER), default="hafta")
    p = alt.add_parser("kurulum", parents=[ortak_ap])
    p.add_argument("--sirala", choices=("hafta", "toplam", "yeni"), default="hafta")
    p.add_argument("--resmi", action="store_true")
    a = ap.parse_args()
    adet = max(1, min(a.adet, 100))
    o.cikti(yildiz(a.donem, a.kelime, adet) if a.liste == "yildiz" else kurulum(a.sirala, a.resmi, a.kelime, adet))
    return 0


if __name__ == "__main__":
    sys.exit(o.json_ana(main))
