#!/usr/bin/env python3
"""skill-yonetici: kurma, kaldırma, ayar, taşıma, güncelleme, geri getirme.

Her değiştiren komut önce bir adım listesi (plan) üretir. --kuru verilirse yalnızca planı yazar,
hiçbir şeye dokunmaz. Verilmezse aynı planı sırayla uygular ve her adımı doğrular.

Komutlar:
  kur          --kaynak-klasor DIR --kapsam global|proje-kisisel|proje-ekip --acilis A [--kapali-proje P]... [--neden N]
  kaldir       --ad AD --yer global|proje [--neden N]
  ayar         --ad AD --acilis A --hedef global|proje [--zorla]
  tasi         --ad AD --nereden global|proje --nereye global|proje-kisisel|proje-ekip
  guncelle     --ad AD --yer global|proje --kaynak-klasor DIR
  geri-getir   --yedek ARSIV | --ad AD [--yer Y]
  takip        --ad AD --yer Y --kaynak KAYNAK [--alt-yol P] [--ref R]
  onayla       --ad AD        talimatı uygulanan skill'in (find-skills) onaylı parmak izini ve kopyasını saklar
  onay-kontrol --ad AD        salt okunur: dosya onaylanan sürümle aynı mı, değilse fark
  ilk-kullanim-tamam
  temizle      --klasor DIR | --hepsi    getir.py'nin geçici klasörlerini siler
Ortak: --proje DIR (varsayılan çalışma klasörü), --claude-dir DIR (test), --kuru
A (açılış): ben-cagirinca | claude-gerektiginde | kapali
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

sys.dont_write_bytecode = True  # skill klasörüne __pycache__ yazılmasın
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ortak as o  # noqa: E402

ACILISLAR = ("ben-cagirinca", "claude-gerektiginde", "kapali")


class Baglam:
    def __init__(self, a):
        self.claude = o.claude_dizini(a.claude_dir)
        self.ev = o.ev_dizini(self.claude)
        self.proje = o.proje_dizini(a.proje)
        self.git_kok = o.git_koku(self.proje)
        self.veri = o.veri_dizini(self.claude)
        self.kuru = a.kuru
        self.damga = o.damga()
        self.zaman = o.simdi()
        self.adimlar: list[dict] = []
        self.uyarilar: list[str] = []
        self.hatirlatma: list[str] = []

    def ekle(self, tur: str, aciklama: str, **veri) -> None:
        self.adimlar.append({"tur": tur, "aciklama": aciklama, **veri})


# ---------------------------------------------------------------- yardımcılar

def skills_dizini(b: Baglam, yer: str, proje: Path | None = None) -> Path:
    return b.claude / "skills" if yer == "global" else (proje or b.proje) / ".claude" / "skills"


def ayar_dosyasi(b: Baglam, yer: str, proje: Path | None = None) -> Path:
    return b.claude / "settings.json" if yer == "global" else (proje or b.proje) / ".claude" / "settings.local.json"


def proje_dogrula(b: Baglam, p: Path, ekip: bool = False) -> None:
    if p in (b.ev, b.claude, b.ev.parent, Path("/")):
        raise o.Hata("Çalışma klasörü bir proje değil (ev klasörü). Projeyi açıp skill'i orada çağır ya da 'Her yerde' seç.")
    if o.gecici_oturum_mu(p):
        raise o.Hata("Bu oturum klasörsüz (geçici); oturum silinince klasörü de silinir. "
                     "'Her yerde' kur ya da projeyi açıp skill'i orada çağır.")
    if ekip and not o.git_koku(p):
        raise o.Hata("Bu klasör bir git deposu değil; 'Bu projede, ekiple' seçeneği git gerektirir.")


def goreli_satir(kok: Path, yol: Path) -> str:
    return "/" + Path(yol).relative_to(kok).as_posix()


def yok_sayiliyor_mu(kok: Path, yol: Path) -> bool:
    kod, _, _ = o.git(["check-ignore", "-q", "--", Path(yol).relative_to(kok).as_posix()], kok)
    return kod == 0


def izleniyor_mu(kok: Path, yol: Path) -> bool:
    kod, out, _ = o.git(["ls-files", "--", Path(yol).relative_to(kok).as_posix()], kok)
    return kod == 0 and bool(out.strip())


def fm_adi(klasor: Path) -> str:
    fm = o.on_bilgi_oku(klasor / "SKILL.md") if (klasor / "SKILL.md").is_file() else {}
    ad = fm.get("name")
    return ad.strip() if isinstance(ad, str) and ad.strip() else klasor.name


def skill_bul(b: Baglam, yer: str, ad: str, proje: Path | None = None):
    """(klasör, skill adı) ya da None. Klasör adına, bulunamazsa SKILL.md'deki ada göre arar."""
    d = skills_dizini(b, yer, proje)
    aday = d / ad
    if aday.exists() or aday.is_symlink():
        return aday, fm_adi(aday)
    if d.is_dir():
        for k in sorted(d.iterdir()):
            if not k.name.startswith(".") and k.name != "synced" and k.is_dir() and fm_adi(k) == ad:
                return k, ad
    return None


def kaynak_dogrula(yol: str):
    kaynak = Path(yol).expanduser().resolve()
    if not kaynak.is_dir() or not o.gecici_icinde_mi(kaynak):
        raise o.Hata("Kurulum yalnızca getir.py'nin indirdiği geçici klasörden yapılır")
    manifest, _ = o.json_oku(kaynak.parent.parent / "manifest.json")
    if not isinstance(manifest, dict):
        raise o.Hata("İndirme kaydı (manifest.json) bulunamadı; kaynağı yeniden indir")
    m = (manifest.get("skills") or {}).get(kaynak.name)
    if not m:
        raise o.Hata(f"'{kaynak.name}' indirme kaydında yok; kaynağı yeniden indir")
    if o.parmak_izi(kaynak) != m["parmak_izi"]:
        raise o.Hata("İncelenen dosyalar indirildikten sonra değişmiş; işlem durduruldu. Kaynağı yeniden indir.")
    bilgi = o.klasor_bilgisi(kaynak, en_cok=0)
    if bilgi["symlinkler"]:
        raise o.Hata("Skill symlink içeriyor; kurulmaz")
    if bilgi["boyut"] > o.LIMIT_ACILMIS or bilgi["dosya_sayisi"] > o.LIMIT_DOSYA:
        raise o.Hata("Skill boyut ya da dosya sayısı sınırını aşıyor")
    if not (kaynak / "SKILL.md").is_file() or not o.AD_DESENI.match(kaynak.name):
        raise o.Hata("Skill klasörü geçersiz (SKILL.md yok ya da ad uygun değil)")
    return kaynak, manifest, m, bilgi


def ayni_ad_uyarilari(b: Baglam, ad: str, yer: str, haric: Path | None = None) -> None:
    import envanter
    for s in envanter.tara(b.claude, b.proje)["skills"]:
        if s["ad"] != ad or s["yer"] == "plugin" or (haric and Path(s["yol"]) == haric):
            continue
        if yer == "proje" and s["yer"] == "global":
            b.uyarilar.append(f"Aynı adla her yerde çalışan bir skill var ({o.kisa_yol(s['yol'])}). "
                              "Kişisel skill proje skill'inin önüne geçer; bu kurulum bu projede görünmez.")
        elif yer == "global" and s["yer"] in ("proje", "proje-ust"):
            b.uyarilar.append(f"Bu projede aynı adla bir proje skill'i var ({o.kisa_yol(s['yol'])}); "
                              "yeni kişisel skill onun önüne geçer.")
        elif s["yer"] == "claude.ai":
            b.uyarilar.append("claude.ai'den eşitlenen aynı adlı bir skill var; hangisinin öne geçtiği belgelenmemiş.")


def yerel_ayar_git_disi(b: Baglam, proje: Path) -> None:
    kok = o.git_koku(proje)
    if not kok:
        return
    dosya = proje / ".claude" / "settings.local.json"
    if izleniyor_mu(kok, dosya):
        b.uyarilar.append(f"{o.kisa_yol(dosya)} git'te izleniyor; buraya yazılan ayar commit'e girebilir.")
        return
    if yok_sayiliyor_mu(kok, dosya):
        return
    satir = goreli_satir(kok, dosya)
    if any(x["tur"] == "exclude-ekle" and x["satir"] == satir and x["kok"] == str(kok) for x in b.adimlar):
        return
    b.ekle("exclude-ekle", f"{o.kisa_yol(o.exclude_yolu(kok))}: '{satir}' satırı eklenir (ayar dosyası git'e girmesin)",
           kok=str(kok), satir=satir)


def acilis_adimlari(b: Baglam, ad: str, hedef: str, proje: Path | None, acilis: str) -> None:
    """hedef: global | proje. Ayar dosyasına yazılacak skillOverrides değerini planlar."""
    dosya = ayar_dosyasi(b, hedef, proje)
    if hedef == "global":
        yeni = None if acilis == "claude-gerektiginde" else o.ACILIS_DEGERI[acilis]
    elif acilis == "claude-gerektiginde":
        alt = o.override_oku(b.claude / "settings.json", ad) or o.override_oku(proje / ".claude" / "settings.json", ad)
        yeni = "on" if alt not in (None, "on") else None  # daha genel bir kapatma varsa projede açıkça aç
    else:
        yeni = o.ACILIS_DEGERI[acilis]
    _, hata = o.json_oku(dosya)
    if hata:
        raise o.Hata(f"Ayar dosyası okunamadı, dokunulmadı: {hata}")
    eski = o.override_oku(dosya, ad)
    if eski == yeni:
        return
    b.ekle("ayar", f"{o.kisa_yol(dosya)}: skillOverrides[\"{ad}\"] {eski or '(yok)'} → {yeni or '(kaldırılır)'}",
           dosya=str(dosya), ad=ad, eski=eski, yeni=yeni)
    if hedef == "proje" and yeni is not None:
        yerel_ayar_git_disi(b, proje)


def kayit_girdisi(b: Baglam, anahtar: str):
    return o.kayit_oku(b.claude)["skills"].get(anahtar)


# ---------------------------------------------------------------- planlar

def plan_kur(b: Baglam, a) -> None:
    kaynak, manifest, m, bilgi = kaynak_dogrula(a.kaynak_klasor)
    ad = kaynak.name
    if a.kapsam == "global":
        yer, proje = "global", None
        if a.kapali_proje:
            for p in a.kapali_proje:
                proje_dogrula(b, Path(p).expanduser().resolve())
    else:
        proje_dogrula(b, b.proje, ekip=a.kapsam == "proje-ekip")
        yer, proje = "proje", b.proje
        if a.kapali_proje:
            raise o.Hata("--kapali-proje yalnızca 'Her yerde' kapsamında kullanılır")
    hedef = skills_dizini(b, yer, proje) / ad
    if hedef.exists() or hedef.is_symlink():
        raise o.Hata(f"'{ad}' bu yerde zaten kurulu ({o.kisa_yol(hedef)}). Yeni sürüm için güncelleme akışını kullan.")
    ayni_ad_uyarilari(b, ad, yer)
    # Önce ayar: skill hiçbir an istenmeyen açılış şekliyle görünmesin.
    acilis_adimlari(b, ad, yer, proje, a.acilis)
    proje_ayarlari = {}
    for p in a.kapali_proje or []:
        pp = Path(p).expanduser().resolve()
        acilis_adimlari(b, ad, "proje", pp, "kapali")
        proje_ayarlari[str(pp)] = "kapali"
    b.ekle("kopyala", f"{bilgi['dosya_sayisi']} dosya ({o.boyut_metni(bilgi['boyut'])}) kopyalanır → {o.kisa_yol(hedef)}",
           kaynak=str(kaynak), hedef=str(hedef), beklenen_parmak_izi=m["parmak_izi"])
    if a.kapsam == "proje-kisisel" and b.git_kok and not yok_sayiliyor_mu(b.git_kok, hedef / "SKILL.md"):
        satir = goreli_satir(b.git_kok, hedef) + "/"
        b.ekle("exclude-ekle", f"{o.kisa_yol(o.exclude_yolu(b.git_kok))}: '{satir}' satırı eklenir (git status'ta görünmesin)",
               kok=str(b.git_kok), satir=satir)
    if a.kapsam == "proje-ekip":
        b.uyarilar.append("Dosyalar projeye kopyalanır ama git'e eklenmez; commit/PR ayrı bir adımdır.")
        if yok_sayiliyor_mu(b.git_kok, hedef / "SKILL.md"):
            b.uyarilar.append("Bu yol git'te yok sayılıyor (.gitignore); ekip arkadaşların göremez.")
        if any((d / "skills-lock.json").exists() for d in {b.proje, o.git_koku(b.proje)} if d):
            b.uyarilar.append("Projede skills-lock.json var; ekip skill'leri npx skills ile yönetiyor olabilir.")
    k = manifest.get("kaynak") or {}
    anahtar = o.kayit_anahtari(yer, str(proje) if proje else None, ad)
    veri = {
        "ad": ad, "yer": yer, "kapsam": a.kapsam, "proje": str(proje) if proje else None, "yol": str(hedef),
        "kaynak_turu": k.get("tur"), "kaynak_girdi": k.get("girdi"), "depo": k.get("depo"), "sahip_depo": k.get("sahip_depo"),
        "ref": k.get("ref"), "varsayilan_dal": k.get("varsayilan_dal"), "alt_yol": m.get("alt_yol"),
        "commit": k.get("commit"), "commit_tarihi": k.get("commit_tarihi"), "agac": m.get("agac"),
        "parmak_izi": m["parmak_izi"], "risk_duzeyi": m.get("risk_duzeyi"), "acilis": a.acilis,
        "proje_ayarlari": proje_ayarlari, "neden": a.neden, "kuran": "skill-yonetici", "kurulma": b.zaman,
        "guncelleme": None, "durum": "kurulu",
    }
    b.ekle("kayit", f"kayit.json: '{ad}' kaydı eklenir (kaynak, commit, parmak izi)", islem="ekle", anahtar=anahtar, veri=veri)
    if a.acilis == "kapali":
        b.hatirlatma.append(f"Kapalı kuruldu: /{ad} çalışmaz, Claude kendiliğinden açmaz. Açmak için: /skill-yonetici:skill-yonetici")
    else:
        b.hatirlatma += [f"Kullanım: /{ad}", "Skill listede görünmüyorsa: /reload-skills"]


def plan_kaldir(b: Baglam, a) -> None:
    yer = a.yer
    proje = b.proje if yer == "proje" else None
    bulunan = skill_bul(b, yer, a.ad, proje)
    if not bulunan:
        nerede = "her yerde (kişisel skill'ler)" if yer == "global" else "bu projede"
        raise o.Hata(f"'{a.ad}' {nerede} kurulu görünmüyor. claude.ai ya da plugin skill'iyse buradan kaldırılamaz.")
    yol, ad = bulunan
    gercek = yol.resolve()
    npx = yol.is_symlink() and "/.agents/skills/" in str(gercek) + "/"
    anahtar = o.kayit_anahtari(yer, str(proje) if proje else None, ad)
    girdi = kayit_girdisi(b, anahtar)
    ayarlar = {}
    dosyalar = [ayar_dosyasi(b, yer, proje)] + [Path(p) / ".claude" / "settings.local.json"
                                                for p in ((girdi or {}).get("proje_ayarlari") or {})]
    for d in dosyalar:
        v = o.override_oku(d, ad)
        if v is not None:
            ayarlar[str(d)] = v
    exclude = None
    if yer == "proje" and b.git_kok:
        satir = goreli_satir(b.git_kok, yol) + "/"
        if o.exclude_var_mi(b.git_kok, satir):
            exclude = {"kok": str(b.git_kok), "satir": satir}
    kaynak_turu = "npx-skills" if npx else (girdi or {}).get("kuran") or "elle"
    bilgi = o.klasor_bilgisi(gercek, en_cok=0)
    taban = f"{yol.name}__{yer}__{b.damga}"
    arsiv = b.veri / "yedekler" / f"{taban}.tar.gz"
    meta = {"ad": ad, "kok_ad": yol.name, "yer": yer, "yol": str(yol), "proje": str(proje) if proje else None,
            "zaman": b.zaman, "neden": a.neden or "kaldirma", "kaynak": kaynak_turu,
            "symlink_hedefi": str(gercek) if yol.is_symlink() else None, "ayarlar": ayarlar, "exclude": exclude,
            "kayit": girdi, "anahtar": anahtar, "dosya_sayisi": bilgi["dosya_sayisi"], "boyut": bilgi["boyut"]}
    ek = ", .git dahil" if (gercek / ".git").exists() else ""
    b.ekle("yedekle", f"Yedek alınır: {bilgi['dosya_sayisi']} dosya ({o.boyut_metni(bilgi['boyut'])}{ek}) → {o.kisa_yol(arsiv)}",
           kaynak=str(gercek), kok_ad=yol.name, arsiv=str(arsiv), meta_yolu=str(b.veri / "yedekler" / f"{taban}.json"), meta=meta)
    if npx:
        komut = ["npx", "--yes", o.NPX_SKILLS, "remove", yol.name, "-a", "claude-code", "-y"] + (["-g"] if yer == "global" else [])
        b.ekle("npx-kaldir", f"npx skills ile kaldırılır (aracın kilit dosyası tutarlı kalsın diye): {' '.join(komut)}",
               komut=komut, cwd=str(proje or b.ev), yol=str(yol))
    else:
        b.ekle("sil", f"Silinir: {o.kisa_yol(yol)}" + (" (yalnızca symlink; hedefi yerinde kalır)" if yol.is_symlink() else ""),
               yol=str(yol))
    for d, v in ayarlar.items():
        b.ekle("ayar", f"{o.kisa_yol(d)}: skillOverrides[\"{ad}\"] {v} → (kaldırılır)", dosya=d, ad=ad, eski=v, yeni=None)
    if exclude:
        b.ekle("exclude-cikar", f"{o.kisa_yol(o.exclude_yolu(Path(exclude['kok'])))}: '{exclude['satir']}' satırı çıkarılır", **exclude)
    if girdi:
        b.ekle("kayit", f"kayit.json: '{ad}' kaldırıldı olarak işaretlenir", islem="guncelle", anahtar=anahtar,
               veri={"durum": "kaldirildi", "kaldirilma": b.zaman, "yedek": str(arsiv)})
    b.hatirlatma.append(f"Geri getirmek için: /skill-yonetici:skill-yonetici {ad}'i geri getir")


def plan_ayar(b: Baglam, a) -> None:
    import envanter
    ad = a.ad
    if ":" in ad:
        raise o.Hata("Plugin skill'leri bu ayarla yönetilmez; plugin'in tamamı /plugin ile kapatılabilir.")
    bulunan = [s for s in envanter.tara(b.claude, b.proje)["skills"] if s["ad"] == ad]
    if not bulunan and not a.zorla:
        raise o.Hata(f"'{ad}' adında kurulu bir skill bulunamadı (yazım?). Yine de yazmak için --zorla.")
    if any(s["yer"] == "claude.ai" for s in bulunan):
        b.uyarilar.append("claude.ai'den eşitlenen skill'lerde bu ayarın etkisi henüz doğrulanmadı.")
    if a.acilis == "claude-gerektiginde" and any(s["disable_model_invocation"] for s in bulunan):
        b.uyarilar.append("Skill'in kendi dosyasında disable-model-invocation: true var; Claude yine de kendiliğinden açmayabilir.")
    proje = None
    if a.hedef == "proje":
        proje_dogrula(b, b.proje)
        proje = b.proje
    acilis_adimlari(b, ad, a.hedef, proje, a.acilis)
    if not b.adimlar:
        b.uyarilar.append("Zaten istenen durumda; değişiklik gerekmiyor.")
        return
    for anahtar, g in o.kayit_oku(b.claude)["skills"].items():
        if g.get("ad") != ad or g.get("durum") != "kurulu":
            continue
        yeni = {}
        if a.hedef == "global" and g.get("yer") == "global":
            yeni["acilis"] = a.acilis
        elif a.hedef == "proje" and g.get("yer") == "proje" and g.get("proje") == str(b.proje):
            yeni["acilis"] = a.acilis
        elif a.hedef == "proje" and g.get("yer") == "global":
            pa = dict(g.get("proje_ayarlari") or {})
            if any(x["tur"] == "ayar" and x["yeni"] is None for x in b.adimlar):
                pa.pop(str(b.proje), None)
            else:
                pa[str(b.proje)] = a.acilis
            yeni["proje_ayarlari"] = pa
        if yeni:
            b.ekle("kayit", f"kayit.json: '{ad}' kaydı güncellenir", islem="guncelle", anahtar=anahtar, veri=yeni)
    b.hatirlatma.append("Değişiklik bu oturumda görünmüyorsa: /reload-skills")


def plan_tasi(b: Baglam, a) -> None:
    kaynak_proje = b.proje if a.nereden == "proje" else None
    bulunan = skill_bul(b, a.nereden, a.ad, kaynak_proje)
    if not bulunan:
        raise o.Hata(f"'{a.ad}' {'her yerde' if a.nereden == 'global' else 'bu projede'} kurulu görünmüyor")
    yol, ad = bulunan
    if yol.is_symlink():
        raise o.Hata("Bu skill bir symlink (ör. npx skills ile kurulmuş); taşımak için kaldırıp yeniden kur.")
    hedef_yer = "global" if a.nereye == "global" else "proje"
    if hedef_yer == "global" and a.nereden == "global":
        raise o.Hata("Skill zaten her yerde çalışıyor")
    if hedef_yer == "proje":
        proje_dogrula(b, b.proje, ekip=a.nereye == "proje-ekip")
    eski_anahtar = o.kayit_anahtari(a.nereden, str(kaynak_proje) if kaynak_proje else None, ad)
    girdi = kayit_girdisi(b, eski_anahtar)

    if a.nereden == "proje" and hedef_yer == "proje":  # yalnızca git görünürlüğü değişir
        if not b.git_kok:
            raise o.Hata("Proje git deposu değil; 'yalnız ben' ile 'ekiple' arasında fark yok")
        satir = goreli_satir(b.git_kok, yol) + "/"
        if a.nereye == "proje-kisisel":
            if izleniyor_mu(b.git_kok, yol / "SKILL.md"):
                b.uyarilar.append("Skill dosyaları zaten git'e eklenmiş (commit'li). Exclude satırı onları gizlemez; "
                                  "git'ten çıkarmak ayrı bir adımdır ve ekibi etkiler.")
            if not yok_sayiliyor_mu(b.git_kok, yol / "SKILL.md"):
                b.ekle("exclude-ekle", f"'{satir}' satırı eklenir (git status'ta görünmesin)", kok=str(b.git_kok), satir=satir)
        else:
            if o.exclude_var_mi(b.git_kok, satir):
                b.ekle("exclude-cikar", f"'{satir}' satırı çıkarılır (git'e eklenebilir hale gelir)", kok=str(b.git_kok), satir=satir)
            if not b.adimlar and yok_sayiliyor_mu(b.git_kok, yol / "SKILL.md"):
                b.uyarilar.append("Skill yolu .gitignore ile yok sayılıyor; ekiple paylaşmak için .gitignore'un değişmesi gerekir.")
            b.uyarilar.append("Dosyalar git'e eklenmez; commit/PR ayrı bir adımdır.")
        if girdi and b.adimlar:
            b.ekle("kayit", f"kayit.json: '{ad}' kapsamı güncellenir", islem="guncelle", anahtar=eski_anahtar,
                   veri={"kapsam": a.nereye})
        return

    hedef_proje = b.proje if hedef_yer == "proje" else None
    hedef = skills_dizini(b, hedef_yer, hedef_proje) / yol.name
    if hedef.exists() or hedef.is_symlink():
        raise o.Hata(f"Hedefte aynı adla bir skill var: {o.kisa_yol(hedef)}")
    ayni_ad_uyarilari(b, ad, hedef_yer, haric=yol)
    eski_dosya = ayar_dosyasi(b, a.nereden, kaynak_proje)
    eski_deger = o.override_oku(eski_dosya, ad)
    acilis = o.DEGERDEN_ACILIS.get(eski_deger, "claude-gerektiginde") if eski_deger and eski_deger != "on" else "claude-gerektiginde"
    acilis_adimlari(b, ad, hedef_yer, hedef_proje, acilis)
    bilgi = o.klasor_bilgisi(yol, en_cok=0)
    taban = f"{yol.name}__{a.nereden}__{b.damga}"
    arsiv = b.veri / "yedekler" / f"{taban}.tar.gz"
    meta = {"ad": ad, "kok_ad": yol.name, "yer": a.nereden, "yol": str(yol), "proje": str(kaynak_proje) if kaynak_proje else None,
            "zaman": b.zaman, "neden": "tasima", "kaynak": (girdi or {}).get("kuran") or "elle", "symlink_hedefi": None,
            "ayarlar": {str(eski_dosya): eski_deger} if eski_deger is not None else {}, "exclude": None,
            "kayit": girdi, "anahtar": eski_anahtar, "dosya_sayisi": bilgi["dosya_sayisi"], "boyut": bilgi["boyut"]}
    eski_exclude = None
    if a.nereden == "proje" and b.git_kok:
        satir = goreli_satir(b.git_kok, yol) + "/"
        if o.exclude_var_mi(b.git_kok, satir):
            eski_exclude = {"kok": str(b.git_kok), "satir": satir}
            meta["exclude"] = eski_exclude
    b.ekle("yedekle", f"Yedek alınır → {o.kisa_yol(arsiv)}", kaynak=str(yol), kok_ad=yol.name, arsiv=str(arsiv),
           meta_yolu=str(b.veri / "yedekler" / f"{taban}.json"), meta=meta)
    b.ekle("kopyala", f"{bilgi['dosya_sayisi']} dosya kopyalanır → {o.kisa_yol(hedef)}", kaynak=str(yol), hedef=str(hedef),
           beklenen_parmak_izi=o.parmak_izi(yol))
    if hedef_yer == "proje" and a.nereye == "proje-kisisel" and b.git_kok and not yok_sayiliyor_mu(b.git_kok, hedef / "SKILL.md"):
        satir = goreli_satir(b.git_kok, hedef) + "/"
        b.ekle("exclude-ekle", f"'{satir}' satırı eklenir (git status'ta görünmesin)", kok=str(b.git_kok), satir=satir)
    b.ekle("sil", f"Eski yer silinir: {o.kisa_yol(yol)}", yol=str(yol))
    if eski_deger is not None:
        b.ekle("ayar", f"{o.kisa_yol(eski_dosya)}: skillOverrides[\"{ad}\"] {eski_deger} → (kaldırılır)",
               dosya=str(eski_dosya), ad=ad, eski=eski_deger, yeni=None)
    if eski_exclude:
        b.ekle("exclude-cikar", f"'{eski_exclude['satir']}' satırı çıkarılır", **eski_exclude)
    yeni_anahtar = o.kayit_anahtari(hedef_yer, str(hedef_proje) if hedef_proje else None, ad)
    yeni_veri = {**(girdi or {"ad": ad, "kuran": "elle", "durum": "kurulu", "parmak_izi": o.parmak_izi(yol)}),
                 "yer": hedef_yer, "kapsam": a.nereye, "proje": str(hedef_proje) if hedef_proje else None,
                 "yol": str(hedef), "acilis": acilis, "tasinma": b.zaman}
    if girdi:
        b.ekle("kayit", "kayit.json: eski kayıt silinir", islem="sil", anahtar=eski_anahtar, veri=None)
    b.ekle("kayit", f"kayit.json: '{ad}' yeni yeriyle kaydedilir", islem="ekle", anahtar=yeni_anahtar, veri=yeni_veri)
    if girdi and girdi.get("proje_ayarlari"):
        b.uyarilar.append("Bu skill için bazı projelerde ayrı açılış ayarı vardı; o ayarlar yerinde kalır.")
    b.hatirlatma.append("Değişiklik bu oturumda görünmüyorsa: /reload-skills")


def plan_guncelle(b: Baglam, a) -> None:
    proje = b.proje if a.yer == "proje" else None
    bulunan = skill_bul(b, a.yer, a.ad, proje)
    if not bulunan:
        raise o.Hata(f"'{a.ad}' kurulu görünmüyor")
    yol, ad = bulunan
    if yol.is_symlink():
        raise o.Hata("Bu skill bir symlink (ör. npx skills ile kurulmuş); yerinde güncellenemez. Kaldırıp yeniden kurmak mümkün.")
    kaynak, manifest, m, bilgi = kaynak_dogrula(a.kaynak_klasor)
    if kaynak.name not in (yol.name, ad):
        raise o.Hata(f"İndirilen skill ({kaynak.name}) kurulu olanla ({ad}) aynı değil")
    eski_pi = o.parmak_izi(yol)
    if eski_pi == m["parmak_izi"]:
        b.uyarilar.append("İndirilen sürüm kurulu olanla aynı; güncelleme gerekmiyor.")
        return
    bilgi_eski = o.klasor_bilgisi(yol, en_cok=0)
    taban = f"{yol.name}__{a.yer}__{b.damga}"
    arsiv = b.veri / "yedekler" / f"{taban}.tar.gz"
    anahtar = o.kayit_anahtari(a.yer, str(proje) if proje else None, ad)
    girdi = kayit_girdisi(b, anahtar)
    meta = {"ad": ad, "kok_ad": yol.name, "yer": a.yer, "yol": str(yol), "proje": str(proje) if proje else None,
            "zaman": b.zaman, "neden": "guncelleme-oncesi", "kaynak": (girdi or {}).get("kuran") or "elle",
            "symlink_hedefi": None, "ayarlar": {}, "exclude": None, "kayit": girdi, "anahtar": anahtar,
            "dosya_sayisi": bilgi_eski["dosya_sayisi"], "boyut": bilgi_eski["boyut"]}
    b.ekle("yedekle", f"Eski sürümün yedeği → {o.kisa_yol(arsiv)}", kaynak=str(yol), kok_ad=yol.name, arsiv=str(arsiv),
           meta_yolu=str(b.veri / "yedekler" / f"{taban}.json"), meta=meta)
    b.ekle("degistir", f"Dosyalar yeni sürümle değiştirilir ({bilgi['dosya_sayisi']} dosya, {o.boyut_metni(bilgi['boyut'])}) → {o.kisa_yol(yol)}",
           kaynak=str(kaynak), hedef=str(yol), beklenen_parmak_izi=m["parmak_izi"])
    k = manifest.get("kaynak") or {}
    yeni = {"depo": k.get("depo"), "sahip_depo": k.get("sahip_depo"), "ref": k.get("ref"), "alt_yol": m.get("alt_yol"),
            "commit": k.get("commit"), "commit_tarihi": k.get("commit_tarihi"), "agac": m.get("agac"),
            "parmak_izi": m["parmak_izi"], "onceki_parmak_izi": eski_pi, "risk_duzeyi": m.get("risk_duzeyi"),
            "guncelleme": b.zaman}
    if girdi:
        b.ekle("kayit", f"kayit.json: '{ad}' yeni commit ve parmak iziyle güncellenir", islem="guncelle", anahtar=anahtar, veri=yeni)
    else:
        b.ekle("kayit", f"kayit.json: '{ad}' kaydı oluşturulur", islem="ekle", anahtar=anahtar,
               veri={"ad": ad, "yer": a.yer, "proje": str(proje) if proje else None, "yol": str(yol), "kuran": "elle",
                     "durum": "kurulu", **yeni})
    if ad in o.kayit_oku(b.claude).get("onaylar", {}):
        b.uyarilar.append("Bu skill'in talimatlarını skill-yonetici uyguluyor; yeni sürüm kullanılmadan önce ayrıca onay istenecek.")
    b.hatirlatma.append("Açılış ayarı ve çalıştığı yer değişmez. Değişiklik görünmüyorsa: /reload-skills")


def plan_geri_getir(b: Baglam, a) -> None:
    yedekler = b.veri / "yedekler"
    if a.yedek:
        arsiv = Path(a.yedek).expanduser().resolve()
        try:
            arsiv.relative_to(yedekler.resolve())
        except ValueError:
            raise o.Hata("Yalnızca skill-yonetici'nin kendi yedekleri geri getirilebilir") from None
        meta_yolu = arsiv.parent / (arsiv.name.removesuffix(".tar.gz") + ".json")
    else:
        if not a.ad:
            raise o.Hata("--yedek ya da --ad gerekli")
        adaylar = sorted(yedekler.glob(f"{a.ad}__*.json"), reverse=True)
        if a.yer:
            adaylar = [p for p in adaylar if f"__{a.yer}__" in p.name]
        if not adaylar:
            raise o.Hata(f"'{a.ad}' için yedek bulunamadı")
        meta_yolu = adaylar[0]
        arsiv = meta_yolu.parent / (meta_yolu.name.removesuffix(".json") + ".tar.gz")
    meta, hata = o.json_oku(meta_yolu)
    if not isinstance(meta, dict) or not arsiv.is_file():
        raise o.Hata(f"Yedek okunamadı: {hata or o.kisa_yol(arsiv)}")
    hedef = Path(meta["yol"])
    if hedef.exists() or hedef.is_symlink():
        raise o.Hata(f"Hedefte aynı adla bir skill var ({o.kisa_yol(hedef)}); önce onu kaldır ya da taşı.")
    if meta.get("proje") and not Path(meta["proje"]).is_dir():
        raise o.Hata("Yedeğin ait olduğu proje klasörü artık yok")
    ad = meta["ad"]
    for dosya, deger in (meta.get("ayarlar") or {}).items():
        mevcut = o.override_oku(Path(dosya), ad)
        if mevcut != deger:
            b.ekle("ayar", f"{o.kisa_yol(dosya)}: skillOverrides[\"{ad}\"] {mevcut or '(yok)'} → {deger}",
                   dosya=dosya, ad=ad, eski=mevcut, yeni=deger)
    b.ekle("ac", f"{o.kisa_yol(arsiv)} açılır → {o.kisa_yol(hedef)} ({meta.get('dosya_sayisi')} dosya)",
           arsiv=str(arsiv), hedef=str(hedef), kok_ad=meta["kok_ad"])
    ex = meta.get("exclude")
    if ex and not o.exclude_var_mi(Path(ex["kok"]), ex["satir"]):
        b.ekle("exclude-ekle", f"'{ex['satir']}' satırı geri eklenir", kok=ex["kok"], satir=ex["satir"])
    if meta.get("kayit"):
        b.ekle("kayit", f"kayit.json: '{ad}' yeniden kurulu olarak işaretlenir", islem="ekle", anahtar=meta["anahtar"],
               veri={**meta["kayit"], "durum": "kurulu", "geri_getirilme": b.zaman})
    if meta.get("kaynak") == "npx-skills":
        b.uyarilar.append("Skill npx skills ile kurulmuştu; düz klasör olarak geri konur, npx kilit dosyasına eklenmez.")
    if meta.get("symlink_hedefi"):
        b.uyarilar.append("Kaldırılan bir symlink'ti; geri getirme symlink yerine dosyaların kopyasını koyar.")
    b.hatirlatma.append("Skill listede görünmüyorsa: /reload-skills")


def plan_takip(b: Baglam, a) -> None:
    import getir
    proje = b.proje if a.yer == "proje" else None
    bulunan = skill_bul(b, a.yer, a.ad, proje)
    if not bulunan:
        raise o.Hata(f"'{a.ad}' kurulu görünmüyor")
    yol, ad = bulunan
    k = getir.coz(a.kaynak)
    if k["tur"] != "git":
        raise o.Hata("Takip yalnızca git kaynakları için yapılır (GitHub/GitLab adresi ya da sahip/depo)")
    ref, alt_yol = a.ref or k["ref"], a.alt_yol
    if k["ref_yol"] and not alt_yol:
        parca = k["ref_yol"].split("/")
        ref = ref or parca[0]
        alt_yol = "/".join(parca[1:]) or None
        if alt_yol and alt_yol.endswith("/SKILL.md"):
            alt_yol = alt_yol[: -len("/SKILL.md")]
    anahtar = o.kayit_anahtari(a.yer, str(proje) if proje else None, ad)
    girdi = kayit_girdisi(b, anahtar)
    veri = {"depo": k["depo"], "sahip_depo": k["sahip_depo"], "ref": ref, "alt_yol": alt_yol,
            "takip_skill": k["skill"] or ad, "takip_baslangic": b.zaman}
    if girdi:
        b.ekle("kayit", f"kayit.json: '{ad}' için kaynak eklenir: {k['sahip_depo'] or k['depo']}", islem="guncelle",
               anahtar=anahtar, veri=veri)
    else:
        b.ekle("kayit", f"kayit.json: '{ad}' takibe alınır: {k['sahip_depo'] or k['depo']}", islem="ekle", anahtar=anahtar,
               veri={"ad": ad, "yer": a.yer, "proje": str(proje) if proje else None, "yol": str(yol), "kuran": "elle",
                     "durum": "kurulu", "parmak_izi": o.parmak_izi(yol), "commit": None, "agac": None, **veri})
    b.hatirlatma.append("İlk güncelleme kontrolünde kurulu dosyalar kaynaktakiyle içerik olarak karşılaştırılır.")


def plan_onayla(b: Baglam, a) -> None:
    yol = b.claude / "skills" / a.ad
    if not (yol / "SKILL.md").is_file():
        raise o.Hata(f"'{a.ad}' her yerde kurulu görünmüyor")
    pi = o.parmak_izi(yol)
    kopya = b.veri / "onayli" / a.ad
    b.ekle("onayli-kopya", f"Onaylanan sürümün kopyası saklanır → {o.kisa_yol(kopya)}", kaynak=str(yol.resolve()), hedef=str(kopya))
    b.ekle("kayit", f"kayit.json: '{a.ad}' için onaylı parmak izi {pi[:19]}…", islem="onay", anahtar=a.ad,
           veri={"parmak_izi": pi, "zaman": b.zaman, "kopya": str(kopya), "yol": str(yol)})


def plan_ilk_kullanim(b: Baglam, a) -> None:
    if o.kayit_oku(b.claude).get("ilk_kullanim") is None:
        b.ekle("kayit", "kayit.json: ilk kullanım tamamlandı", islem="ilk-kullanim", anahtar="", veri=b.zaman)


def plan_temizle(b: Baglam, a) -> None:
    kok = o.gecici_kok()
    if a.klasor:
        hedefler = [Path(a.klasor).expanduser().resolve()]
    elif a.hepsi:
        hedefler = sorted(p for p in kok.iterdir() if p.is_dir()) if kok.is_dir() else []
    else:
        raise o.Hata("--klasor ya da --hepsi gerekli")
    for h in hedefler:
        if h == kok or not o.gecici_icinde_mi(h):
            raise o.Hata(f"Yalnızca skill-yonetici'nin geçici klasörleri silinir: {h}")
        if h.exists():
            b.ekle("sil", f"Geçici klasör silinir: {h.name}", yol=str(h))


def onay_kontrol(b: Baglam, a) -> dict:
    import getir
    yol = b.claude / "skills" / a.ad
    onay = o.kayit_oku(b.claude).get("onaylar", {}).get(a.ad)
    if not (yol / "SKILL.md").is_file():
        return {"durum": "kurulu-degil", "ad": a.ad}
    pi = o.parmak_izi(yol)
    if not onay:
        return {"durum": "onay-yok", "ad": a.ad, "parmak_izi": pi}
    if pi == onay.get("parmak_izi"):
        return {"durum": "onayli", "ad": a.ad, "parmak_izi": pi, "onay_zamani": onay.get("zaman")}
    kopya = Path(onay.get("kopya") or "")
    fark = getir.karsilastir(kopya, yol, o.risk_tara(yol)) if kopya.is_dir() else None
    return {"durum": "degismis", "ad": a.ad, "parmak_izi": pi, "onayli_parmak_izi": onay.get("parmak_izi"),
            "onay_zamani": onay.get("zaman"), "fark": fark}


# ---------------------------------------------------------------- uygulayıcılar

def _hazirlik(hedef: Path) -> Path:
    h = hedef.parent.parent / f".sy-hazirlik-{os.getpid()}"
    h.mkdir(parents=True, exist_ok=True)
    return h


def u_kopyala(x: dict, b: Baglam) -> None:
    hedef, kaynak = Path(x["hedef"]), Path(x["kaynak"])
    if hedef.exists() or hedef.is_symlink():
        raise o.Hata(f"Hedef zaten var: {o.kisa_yol(hedef)}")
    hazirlik = _hazirlik(hedef)
    try:
        ara = hazirlik / hedef.name
        yoksay = shutil.ignore_patterns(".git") if o.gecici_icinde_mi(kaynak) else None
        shutil.copytree(kaynak, ara, symlinks=True, ignore=yoksay)
        hedef.parent.mkdir(parents=True, exist_ok=True)
        os.rename(ara, hedef)
    finally:
        shutil.rmtree(hazirlik, ignore_errors=True)


def u_degistir(x: dict, b: Baglam) -> None:
    hedef = Path(x["hedef"])
    if hedef.is_symlink() or not hedef.is_dir():
        raise o.Hata(f"Güncellenecek klasör bulunamadı: {o.kisa_yol(hedef)}")
    hazirlik = _hazirlik(hedef)
    try:
        yeni, eski = hazirlik / "yeni", hazirlik / "eski"
        shutil.copytree(x["kaynak"], yeni, symlinks=True, ignore=shutil.ignore_patterns(".git"))
        os.rename(hedef, eski)
        try:
            os.rename(yeni, hedef)
        except BaseException:
            os.rename(eski, hedef)
            raise
    finally:
        shutil.rmtree(hazirlik, ignore_errors=True)


def u_ac(x: dict, b: Baglam) -> None:
    hedef = Path(x["hedef"])
    if hedef.exists() or hedef.is_symlink():
        raise o.Hata(f"Hedef zaten var: {o.kisa_yol(hedef)}")
    hazirlik = _hazirlik(hedef)
    try:
        with tarfile.open(x["arsiv"]) as t:
            t.extractall(hazirlik, filter="data")
        kok = hazirlik / x["kok_ad"]
        if not kok.is_dir():
            raise o.Hata("Yedek arşivi beklenen biçimde değil")
        hedef.parent.mkdir(parents=True, exist_ok=True)
        os.rename(kok, hedef)
    finally:
        shutil.rmtree(hazirlik, ignore_errors=True)


def u_yedekle(x: dict, b: Baglam) -> None:
    arsiv = Path(x["arsiv"])
    arsiv.parent.mkdir(parents=True, exist_ok=True)
    yaziliyor = arsiv.with_name("." + arsiv.name + ".yaziliyor")
    with tarfile.open(yaziliyor, "w:gz") as t:
        t.add(x["kaynak"], arcname=x["kok_ad"])
    with tarfile.open(yaziliyor) as t:
        if not any(True for _ in t):
            raise o.Hata("Yedek arşivi boş çıktı")
    os.replace(yaziliyor, arsiv)
    o.json_yaz(Path(x["meta_yolu"]), x["meta"])


def u_sil(x: dict, b: Baglam) -> None:
    p = Path(x["yol"])
    if p.is_symlink():
        p.unlink()
    elif p.is_dir():
        shutil.rmtree(p)


def u_npx_kaldir(x: dict, b: Baglam) -> None:
    try:
        r = subprocess.run(x["komut"], cwd=x["cwd"], env=o.npx_ortami(), stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=240)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise o.Hata(f"npx skills remove çalıştırılamadı: {e}") from None
    if r.returncode != 0:
        raise o.Hata(f"npx skills remove başarısız: {(r.stderr or r.stdout).strip()[-300:]}")


def u_ayar(x: dict, b: Baglam) -> None:
    o.override_yaz(Path(x["dosya"]), x["ad"], x["yeni"])


def u_exclude_ekle(x: dict, b: Baglam) -> None:
    o.exclude_ekle(Path(x["kok"]), x["satir"])


def u_exclude_cikar(x: dict, b: Baglam) -> None:
    o.exclude_cikar(Path(x["kok"]), x["satir"])


def u_kayit(x: dict, b: Baglam) -> None:
    k = o.kayit_oku(b.claude)
    islem = x["islem"]
    if islem == "ekle":
        k["skills"][x["anahtar"]] = x["veri"]
    elif islem == "guncelle":
        k["skills"].setdefault(x["anahtar"], {}).update(x["veri"])
    elif islem == "sil":
        k["skills"].pop(x["anahtar"], None)
    elif islem == "onay":
        k["onaylar"][x["anahtar"]] = x["veri"]
    elif islem == "ilk-kullanim":
        k["ilk_kullanim"] = x["veri"]
    o.kayit_yaz(b.claude, k)


def u_onayli_kopya(x: dict, b: Baglam) -> None:
    hedef = Path(x["hedef"])
    if hedef.exists():
        shutil.rmtree(hedef)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(x["kaynak"], hedef, symlinks=True, ignore=shutil.ignore_patterns(".git"))


UYGULA = {"kopyala": u_kopyala, "degistir": u_degistir, "ac": u_ac, "yedekle": u_yedekle, "sil": u_sil,
          "npx-kaldir": u_npx_kaldir, "ayar": u_ayar, "exclude-ekle": u_exclude_ekle,
          "exclude-cikar": u_exclude_cikar, "kayit": u_kayit, "onayli-kopya": u_onayli_kopya}


def dogrula(x: dict, b: Baglam) -> bool:
    t = x["tur"]
    if t in ("kopyala", "degistir", "ac"):
        h = Path(x["hedef"])
        if not (h / "SKILL.md").is_file():
            return False
        return not x.get("beklenen_parmak_izi") or o.parmak_izi(h) == x["beklenen_parmak_izi"]
    if t == "ayar":
        return o.override_oku(Path(x["dosya"]), x["ad"]) == x["yeni"]
    if t == "exclude-ekle":
        return o.exclude_var_mi(Path(x["kok"]), x["satir"])
    if t == "exclude-cikar":
        return not o.exclude_var_mi(Path(x["kok"]), x["satir"])
    if t == "yedekle":
        try:
            with tarfile.open(x["arsiv"]) as tf:
                return any(True for _ in tf) and Path(x["meta_yolu"]).is_file()
        except (OSError, tarfile.TarError):
            return False
    if t in ("sil", "npx-kaldir"):
        p = Path(x["yol"])
        return not (p.exists() or p.is_symlink())
    if t == "kayit":
        k = o.kayit_oku(b.claude)
        if x["islem"] == "sil":
            return x["anahtar"] not in k["skills"]
        if x["islem"] == "onay":
            return k["onaylar"].get(x["anahtar"]) == x["veri"]
        if x["islem"] == "ilk-kullanim":
            return k.get("ilk_kullanim") is not None
        g = k["skills"].get(x["anahtar"]) or {}
        return all(g.get(kk) == vv for kk, vv in x["veri"].items())
    if t == "onayli-kopya":
        return Path(x["hedef"]).is_dir() and o.parmak_izi(Path(x["hedef"])) == o.parmak_izi(Path(x["kaynak"]))
    return True


def calistir(b: Baglam) -> dict:
    tamamlanan = []
    for i, x in enumerate(b.adimlar, 1):
        try:
            UYGULA[x["tur"]](x, b)
        except Exception as e:  # kısmi durumu raporla; önceki adımlar (yedek dahil) yerinde kalır
            return {"hata": f"{i}. adımda hata ({x['tur']}): {e}", "tamamlanan_adimlar": tamamlanan,
                    "kalan_adimlar": [y["aciklama"] for y in b.adimlar[i - 1:]]}
        tamamlanan.append(i)
    kontrol = []
    for i, x in enumerate(b.adimlar, 1):
        # Sonraki bir adımın bilerek değiştirdiği yolu (ör. taşımada silinen eski yer) yeniden denetleme.
        kontrol.append({"adim": i, "tur": x["tur"], "tamam": bool(dogrula(x, b))})
    return {"tamamlanan_adimlar": tamamlanan, "dogrulama": kontrol, "dogrulama_tamam": all(k["tamam"] for k in kontrol)}


PLANLAR = {"kur": plan_kur, "kaldir": plan_kaldir, "ayar": plan_ayar, "tasi": plan_tasi, "guncelle": plan_guncelle,
           "geri-getir": plan_geri_getir, "takip": plan_takip, "onayla": plan_onayla,
           "ilk-kullanim-tamam": plan_ilk_kullanim, "temizle": plan_temizle}


def main() -> int:
    ortak_ap = argparse.ArgumentParser(add_help=False)
    ortak_ap.add_argument("--proje", help="Proje klasörü (varsayılan: çalışma klasörü)")
    ortak_ap.add_argument("--claude-dir", help="Test için ~/.claude yerine kullanılacak klasör")
    ortak_ap.add_argument("--kuru", action="store_true", help="Yalnızca planı yaz, hiçbir şeye dokunma")
    ap = argparse.ArgumentParser(description="skill-yonetici işlemleri")
    alt = ap.add_subparsers(dest="komut", required=True)

    p = alt.add_parser("kur", parents=[ortak_ap])
    p.add_argument("--kaynak-klasor", required=True)
    p.add_argument("--kapsam", required=True, choices=list(o.KAPSAM_ETIKETI))
    p.add_argument("--acilis", required=True, choices=ACILISLAR)
    p.add_argument("--kapali-proje", action="append", default=[])
    p.add_argument("--neden")
    p = alt.add_parser("kaldir", parents=[ortak_ap])
    p.add_argument("--ad", required=True)
    p.add_argument("--yer", required=True, choices=("global", "proje"))
    p.add_argument("--neden")
    p = alt.add_parser("ayar", parents=[ortak_ap])
    p.add_argument("--ad", required=True)
    p.add_argument("--acilis", required=True, choices=ACILISLAR)
    p.add_argument("--hedef", required=True, choices=("global", "proje"))
    p.add_argument("--zorla", action="store_true")
    p = alt.add_parser("tasi", parents=[ortak_ap])
    p.add_argument("--ad", required=True)
    p.add_argument("--nereden", required=True, choices=("global", "proje"))
    p.add_argument("--nereye", required=True, choices=list(o.KAPSAM_ETIKETI))
    p = alt.add_parser("guncelle", parents=[ortak_ap])
    p.add_argument("--ad", required=True)
    p.add_argument("--yer", required=True, choices=("global", "proje"))
    p.add_argument("--kaynak-klasor", required=True)
    p = alt.add_parser("geri-getir", parents=[ortak_ap])
    p.add_argument("--yedek")
    p.add_argument("--ad")
    p.add_argument("--yer", choices=("global", "proje"))
    p = alt.add_parser("takip", parents=[ortak_ap])
    p.add_argument("--ad", required=True)
    p.add_argument("--yer", required=True, choices=("global", "proje"))
    p.add_argument("--kaynak", required=True)
    p.add_argument("--alt-yol")
    p.add_argument("--ref")
    p = alt.add_parser("onayla", parents=[ortak_ap])
    p.add_argument("--ad", required=True)
    p = alt.add_parser("onay-kontrol", parents=[ortak_ap])
    p.add_argument("--ad", required=True)
    alt.add_parser("ilk-kullanim-tamam", parents=[ortak_ap])
    p = alt.add_parser("temizle", parents=[ortak_ap])
    p.add_argument("--klasor")
    p.add_argument("--hepsi", action="store_true")
    a = ap.parse_args()

    try:
        b = Baglam(a)
        if a.komut == "onay-kontrol":
            o.cikti(onay_kontrol(b, a))
            return 0
        PLANLAR[a.komut](b, a)
    except o.Hata as e:
        o.cikti({"komut": a.komut, "hata": str(e)})
        return 1
    cikti = {"komut": a.komut, "kuru": b.kuru, "proje": str(b.proje), "adimlar": b.adimlar,
             "uyarilar": b.uyarilar, "hatirlatma": b.hatirlatma}
    kod = 0
    if not b.kuru and b.adimlar:
        cikti["sonuc"] = calistir(b)
        kod = 0 if cikti["sonuc"].get("dogrulama_tamam") else 1
    o.cikti(cikti)
    return kod


if __name__ == "__main__":
    sys.exit(main())
