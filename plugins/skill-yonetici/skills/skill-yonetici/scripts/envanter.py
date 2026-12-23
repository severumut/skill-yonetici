#!/usr/bin/env python3
"""skill-yonetici: kurulu skill'lerin envanteri.

Salt okunurdur. Yalnızca --guncelleme verilirse ağa çıkar (git ls-remote; yalnızca son
commit numarasını sorar, dosya indirmez) ve sonucu kendi önbelleğine yazar
(~/.claude/skill-yonetici/onbellek.json). Her skill'in kaynağına 24 saatte bir bakar; yeni kurulan ya da
güncellenen skill'e hemen bakar. İzin sormadan çalıştığı için başka bir klasörü Claude klasörü yerine
koyan parametresi yoktur (test için CLAUDE_CONFIG_DIR).

Kullanım:
  envanter.py [--proje YOL] [--tablo] [--guncelleme [--zorla]]
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.dont_write_bytecode = True  # skill klasörüne __pycache__ yazılmasın
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ortak as o  # noqa: E402


def _acilis(fm: dict, override, yer: str) -> str:
    if yer == "plugin":
        override = None  # plugin skill'leri skillOverrides'tan etkilenmez
    if override == "off":
        return "kapali"
    if override == "user-invocable-only" or fm.get("disable-model-invocation") is True:
        return "ben-cagirinca"
    if override == "name-only":
        return "sadece-ad"
    if fm.get("user-invocable") is False:
        return "yalniz-claude"
    return "claude-gerektiginde"


def _skill(dizin: Path, yer: str, kaynak: str, ctx: dict, on_ek: str = "") -> dict:
    md = dizin / "SKILL.md"
    fm = o.on_bilgi_oku(md) if md.exists() else {"_skill_md_yok": True}
    ad = fm.get("name") if isinstance(fm.get("name"), str) and fm.get("name").strip() else dizin.name
    ad = on_ek + ad
    aciklama = o.metin_degeri(fm.get("description")) + (" " + o.metin_degeri(fm.get("when_to_use")) if fm.get("when_to_use") else "")
    override, override_kaynagi = o.gecerli_override(ad, ctx["ayarlar"])
    if yer == "plugin":
        override, override_kaynagi = None, None
    gercek = dizin.resolve()
    kayit = None
    for anahtar, k in ctx["kayit"].get("skills", {}).items():
        if k.get("durum") == "kurulu" and k.get("ad") == ad and Path(k.get("yol", "")).expanduser() == dizin:
            kayit = {"anahtar": anahtar, **k}
            break
    if kayit and kaynak == "elle":
        kaynak = kayit.get("kuran") or "skill-yonetici"
    riskli = [a for a in ("allowed-tools", "hooks", "context", "agent") if fm.get(a)]
    return {
        "ad": ad,
        "cagri_adi": f"anthropic-skills:{ad}" if yer == "claude.ai" else ad,
        "dizin_adi": dizin.name,
        "yer": yer,
        "yol": str(dizin),
        "gercek_yol": str(gercek) if gercek != dizin else None,
        "kaynak": kaynak,
        "aciklama": aciklama[:300],
        "aciklama_uzunlugu": len(aciklama),
        "disable_model_invocation": fm.get("disable-model-invocation") is True,
        "override": {"deger": override, "kaynak": override_kaynagi} if override is not None else None,
        "acilis": _acilis(fm, override, yer),
        "on_bilgi_alanlari": riskli,
        "skill_md_var": md.exists(),
        "git": o.git_durumu(ctx["git_kok"], dizin) if yer in ("proje", "proje-ust") else None,
        "kayit": kayit,
    }


KOVA_DESENI = re.compile(r"[0-9a-f-]{36}_[0-9a-f-]{36}")


def _kova(claude: Path) -> tuple[str | None, int]:
    """(masaüstü uygulamasının eşitlediği '<hesap>_<kuruluş>' klasörünün adı, böyle kaç klasör var).

    Birden çok hesap kullanılmışsa hangisinin açık olduğu bilinmiyor; en son değişen klasör seçilir."""
    klasorler: dict[str, float] = {}
    for d in (claude / "skills" / "synced", claude / "plugins" / "synced"):
        for k in d.iterdir() if d.is_dir() else []:
            if k.is_dir() and KOVA_DESENI.fullmatch(k.name):
                klasorler[k.name] = max(klasorler.get(k.name, 0), k.stat().st_mtime)
    if not klasorler:
        return None, 0
    return max(sorted(klasorler), key=klasorler.get), len(klasorler)


def _npx_kilitleri(ev: Path, proje: Path | None) -> dict:
    sonuc = {"global": [], "proje": []}
    xdg = os.environ.get("XDG_STATE_HOME")
    yollar = {"global": (Path(xdg) / "skills" / ".skill-lock.json") if xdg else ev / ".agents" / ".skill-lock.json"}
    if proje:
        yollar["proje"] = proje / "skills-lock.json"
    for k, p in yollar.items():
        v, _ = o.json_oku(p)
        skills = v.get("skills") if isinstance(v, dict) else None
        if isinstance(skills, dict):
            sonuc[k] = sorted(skills)
        elif isinstance(skills, list):
            sonuc[k] = sorted(str(s.get("name", s)) if isinstance(s, dict) else str(s) for s in skills)
    return sonuc


def _yedekler(claude: Path) -> list[dict]:
    return [{"ad": m.get("ad"), "yer": m.get("yer"), "yol": m.get("yol"), "proje": m.get("proje"),
             "tarih": m.get("zaman"), "neden": m.get("neden"), "arsiv": str(arsiv)}
            for m, arsiv in o.yedekleri_listele(claude)]


def tara(claude: Path, proje: Path | None) -> dict:
    ev = o.ev_dizini()
    if proje and o.ev_ya_da_claude_mi(proje, claude):
        proje = None
    git_kok = o.git_koku(proje) if proje else None
    ayarlar, ayar_hatalari = o.ayarlari_oku(claude, proje)
    try:
        kayit = o.kayit_oku(claude)
    except o.Hata as e:
        kayit, ayar_hatalari = {"skills": {}, "onaylar": {}}, ayar_hatalari + [str(e)]
    kilitler = _npx_kilitleri(ev, proje)
    ctx = {"ayarlar": ayarlar, "kayit": kayit, "git_kok": git_kok}
    skills: list[dict] = []
    kova, kova_sayisi = _kova(claude)

    # Kişisel (global) skill'ler
    kisisel = claude / "skills"
    if kisisel.is_dir():
        for d in sorted(kisisel.iterdir()):
            if d.name == "synced" or d.name.startswith(".") or not d.is_dir():
                continue
            kaynak = "elle"
            if d.is_symlink() and "/.agents/skills/" in str(d.resolve()) + "/":
                kaynak = "npx-skills"
            elif d.name in kilitler["global"]:
                kaynak = "npx-skills"
            skills.append(_skill(d, "global", kaynak, ctx))
        # claude.ai'den eşitlenenler
        for esitlenen in sorted((kisisel / "synced").glob("*")):
            if esitlenen.is_dir() and kova in (None, esitlenen.name):
                for d in sorted(esitlenen.iterdir()):
                    if d.is_dir() and (d / "SKILL.md").exists():
                        skills.append(_skill(d, "claude.ai", "claude.ai", ctx))

    # Proje skill'leri: başlangıç klasöründen git köküne kadar
    if proje:
        dizinler = [proje]
        if git_kok and git_kok != proje:
            p = proje
            while p != git_kok and p != p.parent:
                p = p.parent
                dizinler.append(p)
        for i, kok in enumerate(dizinler):
            sd = kok / ".claude" / "skills"
            if sd.resolve() == kisisel.resolve() or not sd.is_dir():
                continue
            for d in sorted(sd.iterdir()):
                if d.is_dir() and not d.name.startswith("."):
                    kaynak = "npx-skills" if (d.is_symlink() and "/.agents/skills/" in str(d.resolve()) + "/") \
                        or d.name in kilitler["proje"] else "elle"
                    skills.append(_skill(d, "proje" if i == 0 else "proje-ust", kaynak, ctx))

    # Plugin skill'leri (yalnızca açık olan plugin'ler)
    kurulu, _ = o.json_oku(claude / "plugins" / "installed_plugins.json")
    acik = {}
    for kaynak_ayar in ("kullanici", "proje_paylasilan", "proje_yerel"):
        ep = (ayarlar.get(kaynak_ayar) or {}).get("enabledPlugins")
        if isinstance(ep, dict):
            acik.update(ep)
    eklentiler = (kurulu or {}).get("plugins", kurulu) if isinstance(kurulu, dict) else {}
    gorulen_eklentiler = set()

    def eklenti_skilleri(kok: Path, eklenti_adi: str, tur: str) -> None:
        if eklenti_adi in gorulen_eklentiler:
            return
        gorulen_eklentiler.add(eklenti_adi)
        for d in sorted((kok / "skills").glob("*")):
            if d.is_dir() and (d / "SKILL.md").exists():
                s = _skill(d, "plugin", f"plugin:{eklenti_adi}", ctx, on_ek=f"{eklenti_adi}:")
                s["plugin_turu"] = tur
                skills.append(s)

    if isinstance(eklentiler, dict):
        for anahtar, kurulumlar in sorted(eklentiler.items()):
            if not acik.get(anahtar) or not isinstance(kurulumlar, list) or not kurulumlar:
                continue
            yol = kurulumlar[-1].get("installPath") if isinstance(kurulumlar[-1], dict) else None
            if yol:
                eklenti_skilleri(Path(yol), anahtar.split("@")[0], "kullanici")
    # claude.ai'den eşitlenen ve kuruluşun masaüstü uygulamasına verdiği plugin'ler (skill'lerle aynı hesap klasörü)
    if kova:
        hesap, kurulus = kova.split("_", 1)
        for tur, ust in (("kurulus", ev / "Library" / "Application Support" / "Claude" / "local-agent-mode-sessions"
                          / kurulus / hesap / "rpm"), ("claude.ai", claude / "plugins" / "synced" / kova)):
            for kok in sorted(ust.glob("*")) if ust.is_dir() else []:
                pj, _ = o.json_oku(kok / ".claude-plugin" / "plugin.json")
                if isinstance(pj, dict) and isinstance(pj.get("name"), str):
                    eklenti_skilleri(kok, pj["name"], tur)

    # Uyarılar
    uyarilar = list(ayar_hatalari)
    if kova_sayisi > 1:
        uyarilar.append(f"claude.ai'den eşitlenen {kova_sayisi} hesap klasörü var; yalnızca en son değişeni sayıldı")
    adlar: dict[str, list] = {}
    for s in skills:
        if s["yer"] != "plugin":
            adlar.setdefault(s["ad"], []).append(s)
    for ad, liste in adlar.items():
        if len(liste) > 1:
            uyarilar.append(f"Aynı ad birden çok yerde: {ad} ({', '.join(o.YER_ETIKETI[s['yer']] for s in liste)})")
    for s in skills:
        if not s["skill_md_var"]:
            uyarilar.append(f"SKILL.md eksik: {o.kisa_yol(s['yol'])}")

    # find-skills onay durumu
    fs = claude / "skills" / "find-skills"
    onay = kayit.get("onaylar", {}).get("find-skills")
    find_skills = {"kurulu": (fs / "SKILL.md").exists(), "onayli": bool(onay), "parmak_izi_eslesiyor": None}
    if find_skills["kurulu"] and onay:
        find_skills["parmak_izi_eslesiyor"] = o.parmak_izi(fs) == onay.get("parmak_izi")
        if not find_skills["parmak_izi_eslesiyor"]:
            uyarilar.append("find-skills dosyası onaylanan sürümden farklı; yeni talimatlar uygulanmadan önce sorulmalı.")
    if find_skills["kurulu"]:
        find_skills["parmak_izi"] = o.parmak_izi(fs)

    ozet = {
        "global": sum(1 for s in skills if s["yer"] == "global"),
        "proje": sum(1 for s in skills if s["yer"] in ("proje", "proje-ust")),
        "claude_ai": sum(1 for s in skills if s["yer"] == "claude.ai"),
        "plugin": sum(1 for s in skills if s["yer"] == "plugin"),
    }
    return {
        "zaman": o.simdi(),
        "claude_dizini": str(claude),
        "proje": {"yol": str(proje) if proje else None, "git_kok": str(git_kok) if git_kok else None,
                  "gecici_oturum": o.gecici_oturum_mu(proje)},
        "ilk_kullanim": kayit.get("ilk_kullanim"),
        "ozet": ozet,
        "skills": skills,
        "uyarilar": uyarilar,
        "npx_kilitleri": kilitler,
        "find_skills": find_skills,
        "yedekler": _yedekler(claude),
    }


def _uzak_agac(s: dict):
    """GitHub kaynaklarında skill klasörünün uzak ağaç kimliği (tree sha). (sha, hata)"""
    from urllib.parse import quote
    gh = o.github_ayir(s.get("depo"))
    if not gh:
        return None, "github-degil"
    ref = s.get("ref")
    alt = (s.get("alt_yol") or "").strip("/")
    if not alt:
        v, hata = o.github_api(f"/repos/{gh[0]}/{gh[1]}/commits/{quote(ref or 'HEAD', safe='')}")
        return ((v or {}).get("commit") or {}).get("tree", {}).get("sha"), hata
    ust, _, adi = alt.rpartition("/")
    yol = f"/repos/{gh[0]}/{gh[1]}/contents/{quote(ust)}" + (f"?ref={quote(ref, safe='')}" if ref else "")
    v, hata = o.github_api(yol)
    if hata:
        return None, hata
    for g in v if isinstance(v, list) else []:
        if g.get("name") == adi and g.get("type") == "dir":
            return g.get("sha"), None
    return None, "skill klasörü depoda bulunamadı (taşınmış ya da silinmiş olabilir)"


def _kontrol_et(s: dict, cwd: Path) -> dict:
    temel = {"ad": s.get("ad"), "yer": s.get("yer"), "proje": s.get("proje"), "depo": s.get("depo"),
             "sahip_depo": s.get("sahip_depo"), "alt_yol": s.get("alt_yol"), "ref": s.get("ref"),
             "yerel_commit": s.get("commit"), "yerel_agac": s.get("agac"), "zaman": o.simdi()}
    if not s.get("depo"):
        return {**temel, "durum": "kaynak-bilinmiyor"}
    try:
        depo, ref = o.depo_dogrula(s["depo"]), o.ref_dogrula(s.get("ref")) or "HEAD"
    except o.Hata as e:
        return {**temel, "durum": "kontrol-edilemedi", "hata": str(e)}
    if s.get("agac"):
        uzak, hata = _uzak_agac(s)
        if uzak:
            return {**temel, "durum": "guncel" if uzak == s["agac"] else "skill-degisti", "yontem": "github-agac"}
        if hata and hata != "github-degil" and "bulunamadı" in hata:
            return {**temel, "durum": "kontrol-edilemedi", "hata": hata}
    kod, out, err = o.git(["ls-remote", "--", depo, ref], cwd, timeout=20, ag=True)
    satir = next((x for x in out.splitlines() if x.strip()), "")
    if kod != 0 or not satir:
        return {**temel, "durum": "kontrol-edilemedi", "hata": (err.strip() or "ref bulunamadı")[-200:]}
    uzak = satir.split()[0]
    if not s.get("commit"):
        durum = "icerik-karsilastirmasi-gerekli"  # elle kurulup takibe alınanlar: indirip içerikle karşılaştırılır
    else:
        durum = "guncel" if uzak == s["commit"] else "depoda-yeni-commit"  # skill'in kendisi değişmemiş olabilir
    return {**temel, "durum": durum, "uzak_commit": uzak, "yontem": "ls-remote"}


def _onbellek_gecerli(e, s: dict, varsayilan_zaman) -> bool:
    """Önbellekteki sonuç 24 saatten taze ve skill o zamandan beri değişmemiş (kaynak, commit) mi."""
    if not isinstance(e, dict):
        return False
    zaman = o.zaman_coz(e.get("zaman") or varsayilan_zaman)
    ayni = all(e.get(a) == s.get(b) for a, b in (("depo", "depo"), ("ref", "ref"), ("alt_yol", "alt_yol"),
                                                 ("yerel_commit", "commit"), ("yerel_agac", "agac")))
    return ayni and zaman is not None and datetime.now().astimezone() - zaman < timedelta(hours=24)


def guncelleme_kontrol(claude: Path, zorla: bool) -> dict:
    from concurrent.futures import ThreadPoolExecutor
    veri = o.veri_dizini(claude)
    ob_yolu = veri / "onbellek.json"
    ob, _ = o.json_oku(ob_yolu)
    ob = ob if isinstance(ob, dict) else {}
    gk = ob.get("guncelleme") or {}
    kayit = o.kayit_oku(claude)
    kurulu = {k: s for k, s in kayit.get("skills", {}).items() if s.get("durum") == "kurulu"}
    eski = gk.get("sonuclar") if isinstance(gk.get("sonuclar"), dict) else {}
    gecerli = {} if zorla else {k: eski[k] for k, s in kurulu.items() if _onbellek_gecerli(eski.get(k), s, gk.get("zaman"))}
    sorulacak = {k: s for k, s in kurulu.items() if k not in gecerli}
    if not sorulacak and gk:
        return {**gk, "sonuclar": gecerli, "onbellekten": True}
    cwd = veri if veri.is_dir() else Path.home()
    with ThreadPoolExecutor(max_workers=6) as havuz:
        isler = {k: havuz.submit(_kontrol_et, s, cwd) for k, s in sorulacak.items()}
        yeni = {k: f.result() for k, f in isler.items()}
    gk = {"zaman": o.simdi(), "sonuclar": {k: yeni.get(k) or gecerli[k] for k in kurulu}}
    if veri.is_dir():
        o.json_yaz(ob_yolu, {**ob, "guncelleme": gk})
    return {**gk, "onbellekten": False}


def ozet(t: dict) -> dict:
    """Açılış için kısa durum (context'te az yer kaplasın)."""
    g = (t.get("guncelleme") or {}).get("sonuclar") or {}
    return {
        "ilk_kullanim": t["ilk_kullanim"], "proje": t["proje"], "ozet": t["ozet"], "uyarilar": t["uyarilar"],
        "find_skills": t["find_skills"],
        "guncelleme": {
            "kesin": [v["ad"] for v in g.values() if v["durum"] == "skill-degisti"],
            "olasi": [v["ad"] for v in g.values() if v["durum"] in ("depoda-yeni-commit", "icerik-karsilastirmasi-gerekli")],
            "kontrol_edilemedi": [v["ad"] for v in g.values() if v["durum"] == "kontrol-edilemedi"],
            "takipte": len(g), "zaman": (t.get("guncelleme") or {}).get("zaman"),
        } if t.get("guncelleme") else None,
        "yedek_sayisi": len(t["yedekler"]),
        "claude_kendiliginden_acabilir": sum(1 for s in t["skills"] if s["acilis"] == "claude-gerektiginde"),
    }


PLUGIN_TURU_ETIKETI = {"kurulus": "kuruluş", "claude.ai": "claude.ai"}


def tablo(t: dict) -> str:
    satirlar = []
    p = t["proje"]
    oz = t["ozet"]
    durum = f"Her yerde {oz['global']} · bu projede {oz['proje']} · claude.ai {oz['claude_ai']} · plugin {oz['plugin']}"
    if p["gecici_oturum"]:
        durum += " · klasörsüz (geçici) oturum"
    satirlar.append(durum)
    basliklar = ["Ad", "Yer", "Nereden", "Nasıl açılıyor", "Açıklama", "Git"]
    veri = []
    for s in t["skills"]:
        acilis = o.ACILIS_ETIKETI.get(s["acilis"], s["acilis"])
        if s["override"]:
            acilis += " *"
        kaynak = s["kaynak"] + (f" ({PLUGIN_TURU_ETIKETI.get(s['plugin_turu'], s['plugin_turu'])})" if s.get("plugin_turu") not in (None, "kullanici") else "")
        veri.append([s["ad"], o.YER_ETIKETI.get(s["yer"], s["yer"]), kaynak, acilis,
                     f"{s['aciklama_uzunlugu']} kr.", s["git"] or "-"])
    genislik = [max(len(str(r[i])) for r in [basliklar] + veri) for i in range(len(basliklar))]
    satirlar.append("  ".join(b.ljust(genislik[i]) for i, b in enumerate(basliklar)))
    satirlar.append("  ".join("-" * g for g in genislik))
    for r in veri:
        satirlar.append("  ".join(str(c).ljust(genislik[i]) for i, c in enumerate(r)))
    if any(s["override"] for s in t["skills"]):
        satirlar.append("* skillOverrides ayarıyla belirlenmiş")
    if t.get("guncelleme"):
        g = t["guncelleme"]["sonuclar"]
        kesin = [v["ad"] for v in g.values() if v["durum"] == "skill-degisti"]
        olasi = [v["ad"] for v in g.values() if v["durum"] in ("depoda-yeni-commit", "icerik-karsilastirmasi-gerekli")]
        if kesin:
            satirlar.append(f"Güncelleme: {len(kesin)} skill kaynağında değişmiş ({', '.join(kesin)})")
        if olasi:
            satirlar.append(f"Bakılması gereken: {', '.join(olasi)} (depoda yeni commit var; skill'in kendisi değişmemiş olabilir)")
        if not kesin and not olasi:
            satirlar.append("Güncelleme: kaynağı bilinen skill'lerin hepsi güncel")
    for u in t["uyarilar"]:
        satirlar.append(f"Uyarı: {u}")
    return "\n".join(satirlar)


def main() -> int:
    ap = argparse.ArgumentParser(description="Kurulu skill'lerin envanteri (salt okunur).")
    ap.add_argument("--proje", help="Proje klasörü (varsayılan: çalışma klasörü)")
    ap.add_argument("--tablo", action="store_true", help="İnsan okuyacağı tablo")
    ap.add_argument("--ozet", action="store_true", help="Açılış için kısa durum")
    ap.add_argument("--guncelleme", action="store_true", help="Kaynağı bilinen skill'lerin deposunda yeni commit var mı bak (her skill için günde bir)")
    ap.add_argument("--zorla", action="store_true", help="--guncelleme önbelleğini yok say")
    a = ap.parse_args()
    claude = o.claude_dizini()
    t = tara(claude, o.proje_dizini(a.proje))
    if a.guncelleme:
        try:
            t["guncelleme"] = guncelleme_kontrol(claude, a.zorla)
        except o.Hata as e:
            t["uyarilar"].append(f"Güncelleme kontrolü yapılamadı: {e}")
    if a.tablo:
        print(tablo(t))
    elif a.ozet:
        o.cikti(ozet(t))
    else:
        o.cikti(t)
    return 0


if __name__ == "__main__":
    sys.exit(o.json_ana(main))
