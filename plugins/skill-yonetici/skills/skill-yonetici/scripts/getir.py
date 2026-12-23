#!/usr/bin/env python3
"""skill-yonetici: bir kaynağı geçici klasöre indirir ve incelemeye hazırlar.

Hiçbir şey kurmaz, indirdiği hiçbir dosyayı çalıştırmaz. İndirilenler
$TMPDIR/skill-yonetici-<uid>/<damga>-xxxx/skills/<ad>/ altına konur; kurulum (islem.py kur)
yalnızca buradan ve buradaki manifest.json'daki parmak iziyle eşleşirse yapılır.

Kullanım:
  getir.py KAYNAK --bilgi                 GitHub deposu bilgisi (yıldız, son push, lisans); indirme yok
  getir.py KAYNAK --liste                 kaynaktaki skill'leri listeler (yalnızca SKILL.md'ler okunur)
  getir.py KAYNAK [--skill AD]... [--yol ALT/YOL]... [--ref REF] [--hepsi]
                  [--onceki-commit SHA] [--karsilastir KURULU_KLASOR]

KAYNAK: GitHub/GitLab adresi (depo, /tree/, /blob/, raw), sahip/depo[@skill], skills.sh sayfası,
zip/tar adresi, SKILL.md adresi, yerel klasör, yerel zip/tar ya da yerel SKILL.md.
"""
from __future__ import annotations

import argparse
import difflib
import gzip
import os
import re
import shutil
import sys
import tarfile
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True  # skill klasörüne __pycache__ yazılmasın
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ortak as o  # noqa: E402

LIMIT_ARSIV_ACILMIS = 60 * 1024 * 1024
LIMIT_ARSIV_DOSYA = 5000
LIMIT_GIT = 300 * 1024 * 1024  # geçici git deposunun diskte kaplayabileceği yer
LIMIT_FARK_DOSYA = 20_000  # bir dosyanın gösterilen farkı (karakter)
LIMIT_FARK_TOPLAM = 80_000
LIMIT_FARK_GIRDI = 512 * 1024  # bundan büyük dosyada fark hesaplanmaz
LIMIT_TEK_DOSYA = 1024 * 1024
LIMIT_SECIM = 20
ARSIV_UZANTILARI = (".zip", ".tar.gz", ".tgz", ".tar")
HEX = re.compile(r"^[0-9a-fA-F]{7,40}$")
SURUM = re.compile(r"^v?\d+(\.\d+){0,3}([-+][0-9A-Za-z.-]+)?$")
KISA = re.compile(r"^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)(?:@(.+))?$")
ATLA = {"node_modules", ".git"}
# ortak.git'in güvenli ayarlarına ek olarak, indirilen depo için
GUVENLI_C = [
    "-c", "core.symlinks=false", "-c", "advice.detachedHead=false",
    "-c", "submodule.recurse=false", "-c", "gc.auto=0", "-c", "maintenance.auto=false",
]


def g(args: list[str], cwd: Path, timeout: int = 120, girdi: str | None = None):
    return o.git(GUVENLI_C + args, cwd, timeout=timeout, girdi=girdi, disk_siniri=LIMIT_GIT, ag=True)


# ---------------------------------------------------------------- kaynağı çözme

def arsiv_uzantisi(url: str) -> str | None:
    yol = urllib.parse.urlsplit(url).path.lower()
    return next((u for u in ARSIV_UZANTILARI if yol.endswith(u)), None)


def coz(girdi: str) -> dict:
    k = _coz(girdi)
    if k["tur"] == "git":
        o.depo_dogrula(k["depo"])
        o.ref_dogrula(k["ref"])
    return k


def _coz(girdi: str) -> dict:
    s = girdi.strip()
    k = {"girdi": s, "tur": None, "depo": None, "sahip_depo": None, "ref": None, "ref_yol": None,
         "skill": None, "url": None, "yol": None}
    sema = re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", s)
    yerel_gibi = s.startswith(("/", "~", "./", "../")) or (not sema and not s.startswith("git@") and not KISA.match(s))
    if yerel_gibi:
        p = Path(s).expanduser()
        if not p.exists():
            raise o.Hata(f"Yerel yol bulunamadı: {s}")
        p = p.resolve()
        if p.is_dir():
            k.update(tur="yerel-klasor", yol=str(p))
        elif p.name.lower().endswith(ARSIV_UZANTILARI):
            k.update(tur="yerel-arsiv", yol=str(p))
        elif p.name == "SKILL.md":
            k.update(tur="yerel-klasor", yol=str(p.parent))
        else:
            raise o.Hata("Yerel kaynak bir klasör, SKILL.md ya da zip/tar arşivi olmalı")
        return k

    if s.startswith("git@") or s.startswith("ssh://"):
        raise o.Hata("SSH adresleri kabul edilmez; aynı deponun https:// adresini ver")

    if not sema:
        m = KISA.match(s)
        sahip, depo, ek = m.groups()
        depo = re.sub(r"\.git$", "", depo)
        k.update(tur="git", depo=f"https://github.com/{sahip}/{depo}.git", sahip_depo=f"{sahip}/{depo}")
        if ek:
            if HEX.match(ek) or SURUM.match(ek):
                k["ref"] = ek
            else:
                k["skill"] = ek
        return k

    u = urllib.parse.urlsplit(s)
    if u.scheme != "https":
        raise o.Hata("Yalnızca https adresleri kabul edilir (http güvensizdir)")
    host = (u.hostname or "").lower()
    parca = [urllib.parse.unquote(x) for x in u.path.split("/") if x]

    if host in ("skills.sh", "www.skills.sh"):
        if len(parca) < 2:
            raise o.Hata("skills.sh adresinde sahip/depo bulunamadı")
        k.update(tur="git", depo=f"https://github.com/{parca[0]}/{parca[1]}.git", sahip_depo=f"{parca[0]}/{parca[1]}")
        if len(parca) >= 3:
            k["skill"] = parca[2]
        return k

    if host in ("github.com", "www.github.com"):
        if len(parca) < 2:
            raise o.Hata("GitHub adresinde sahip/depo bulunamadı")
        sahip, depo = parca[0], re.sub(r"\.git$", "", parca[1])
        k.update(depo=f"https://github.com/{sahip}/{depo}.git", sahip_depo=f"{sahip}/{depo}")
        if len(parca) >= 3 and parca[2] == "archive":
            if not arsiv_uzantisi(s):
                raise o.Hata("GitHub arşiv adresi .zip ya da .tar.gz ile bitmeli")
            k.update(tur="arsiv-url", url=s)
        elif len(parca) >= 4 and parca[2] in ("tree", "blob"):
            k.update(tur="git", ref_yol="/".join(parca[3:]))
        elif len(parca) == 2:
            k["tur"] = "git"
        else:
            raise o.Hata(f"Bu GitHub adresi biçimi desteklenmiyor (/{parca[2]}/…). Depo, /tree/ ya da /blob/ adresi ver.")
        return k

    if host == "raw.githubusercontent.com":
        if len(parca) < 4:
            raise o.Hata("raw.githubusercontent.com adresi eksik")
        k.update(tur="git", depo=f"https://github.com/{parca[0]}/{parca[1]}.git",
                 sahip_depo=f"{parca[0]}/{parca[1]}", ref_yol="/".join(parca[2:]))
        return k

    yol_kucuk = u.path.lower()
    if yol_kucuk.endswith(ARSIV_UZANTILARI):
        k.update(tur="arsiv-url", url=s)
        return k
    if "/-/" in u.path:  # GitLab ve benzerleri: <proje>/-/tree/<ref>/<yol>
        proje_yolu, _, kalan = u.path.partition("/-/")
        kp = [urllib.parse.unquote(x) for x in kalan.split("/") if x]
        k.update(tur="git", depo=f"https://{u.netloc}{proje_yolu.rstrip('/')}.git")
        if len(kp) >= 2 and kp[0] in ("tree", "blob", "raw"):
            k["ref_yol"] = "/".join(kp[1:])
        return k
    if yol_kucuk.endswith(".md"):
        k.update(tur="dosya-url", url=s)
        return k
    if len(parca) >= 2:
        k.update(tur="git", depo=s if s.endswith(".git") else s.rstrip("/"))
        return k
    raise o.Hata(f"Kaynak anlaşılamadı: {s}")


# ---------------------------------------------------------------- yardımcılar

class _YalnizcaHttps(urllib.request.HTTPRedirectHandler):
    """Zincirdeki her yönlendirmeyi denetler; aradaki http adımı da reddedilir."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.lower().startswith("https://"):
            raise o.Hata("Adres https dışı bir yere yönlendirdi, indirme durduruldu")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def desen(yol: str) -> str:
    """sparse-checkout (gitignore biçimi) için kökten bağlı, kaçışlı desen."""
    return "/" + re.sub(r"([\\*?\[\]!# ])", r"\\\1", yol)


def guvenli_yol(ad: str) -> Path:
    ad = ad.replace("\\", "/")
    if ad.startswith("/") or re.match(r"^[A-Za-z]:", ad):
        raise o.Hata(f"Arşivde mutlak yol var, reddedildi: {ad[:120]}")
    parcalar = [p for p in ad.split("/") if p not in ("", ".")]
    if ".." in parcalar:
        raise o.Hata(f"Arşivde klasör dışına çıkan yol var, reddedildi: {ad[:120]}")
    return Path(*parcalar) if parcalar else Path(".")


def url_indir(url: str, hedef: Path, limit: int) -> int:
    istek = urllib.request.Request(url, headers={"User-Agent": "skill-yonetici"})
    try:
        with urllib.request.build_opener(_YalnizcaHttps).open(istek, timeout=60) as r:
            son = r.geturl() or url
            if not son.startswith("https://"):
                raise o.Hata("Adres https dışı bir yere yönlendirdi, indirme durduruldu")
            uzunluk = r.headers.get("Content-Length")
            if uzunluk and uzunluk.isdigit() and int(uzunluk) > limit:
                raise o.Hata(f"Dosya çok büyük ({o.boyut_metni(int(uzunluk))}); sınır {o.boyut_metni(limit)}")
            toplam = 0
            with open(hedef, "wb") as f:
                while True:
                    parca = r.read(65536)
                    if not parca:
                        break
                    toplam += len(parca)
                    if toplam > limit:
                        raise o.Hata(f"İndirme {o.boyut_metni(limit)} sınırını aştı, durduruldu")
                    f.write(parca)
            return toplam
    except o.Hata:
        raise
    except Exception as e:  # urllib, ssl, zaman aşımı
        raise o.Hata(f"İndirilemedi: {e}") from None


def _tar_hazirla(arsiv: Path, hedef: Path) -> None:
    """gzip'i sınırlı biçimde açar: tarfile, başlıktaki dev bir adı denetimden önce belleğe alabilir."""
    sinir = LIMIT_ARSIV_ACILMIS + LIMIT_ARSIV_DOSYA * 2048  # içerik + tar başlıkları
    with open(arsiv, "rb") as f:
        sikistirilmis = f.read(2) == b"\x1f\x8b"
    toplam = 0
    with (gzip.open(arsiv, "rb") if sikistirilmis else open(arsiv, "rb")) as kaynak, open(hedef, "wb") as cikis:
        while parca := kaynak.read(1024 * 1024):
            toplam += len(parca)
            if toplam > sinir:
                raise o.Hata(f"Arşivin açılmış boyutu {o.boyut_metni(LIMIT_ARSIV_ACILMIS)} sınırını aşıyor")
            cikis.write(parca)


def arsiv_ac(arsiv: Path, hedef: Path) -> None:
    try:
        _arsiv_ac(arsiv, hedef)
    except o.Hata:
        raise
    except Exception as e:  # bozuk, yarım, şifreli ya da aynı adı iki kez içeren arşiv
        raise o.Hata(f"Arşiv açılamadı ({type(e).__name__}): {e}") from None


def _arsiv_ac(arsiv: Path, hedef: Path) -> None:
    hedef.mkdir(parents=True)
    if arsiv.name.lower().endswith(".zip"):
        z = zipfile.ZipFile(arsiv)
        with z:
            bilgiler = z.infolist()
            if len(bilgiler) > LIMIT_ARSIV_DOSYA:
                raise o.Hata(f"Arşivde çok fazla dosya var ({len(bilgiler)})")
            if sum(i.file_size for i in bilgiler) > LIMIT_ARSIV_ACILMIS:
                raise o.Hata(f"Arşivin açılmış boyutu {o.boyut_metni(LIMIT_ARSIV_ACILMIS)} sınırını aşıyor")
            for i in bilgiler:
                yol = guvenli_yol(i.filename)
                if ((i.external_attr >> 16) & 0o170000) == 0o120000:
                    raise o.Hata(f"Arşivde symlink var, reddedildi: {i.filename[:120]}")
                if i.is_dir():
                    (hedef / yol).mkdir(parents=True, exist_ok=True)
                    continue
                (hedef / yol).parent.mkdir(parents=True, exist_ok=True)
                with z.open(i) as kaynak, open(hedef / yol, "xb") as f:
                    shutil.copyfileobj(kaynak, f)
        return
    acilan = hedef.with_name(hedef.name + ".tar")
    _tar_hazirla(arsiv, acilan)
    t = tarfile.open(acilan, "r:")
    with t:
        uyeler, toplam = [], 0
        for m in t:
            if len(uyeler) >= LIMIT_ARSIV_DOSYA:
                raise o.Hata("Arşivde çok fazla dosya var")
            if m.issym() or m.islnk():
                raise o.Hata(f"Arşivde symlink/hardlink var, reddedildi: {m.name[:120]}")
            guvenli_yol(m.name)
            if m.isfile():
                toplam += m.size
                if toplam > LIMIT_ARSIV_ACILMIS:
                    raise o.Hata(f"Arşivin açılmış boyutu {o.boyut_metni(LIMIT_ARSIV_ACILMIS)} sınırını aşıyor")
                uyeler.append(m)
            elif m.isdir():
                uyeler.append(m)
        t.extractall(hedef, members=uyeler, filter="data")
    acilan.unlink()


def kopyala(kaynak: Path, hedef: Path) -> None:
    shutil.copytree(kaynak, hedef, symlinks=True, ignore=shutil.ignore_patterns(".git"))


def ad_belirle(fm: dict, dizin_adi: str) -> str:
    ad = fm.get("name")
    return ad.strip() if isinstance(ad, str) and ad.strip() else dizin_adi


def aciklama(fm: dict) -> str:
    a = o.metin_degeri(fm.get("description"))
    if fm.get("when_to_use"):
        a += " " + o.metin_degeri(fm.get("when_to_use"))
    return a


# ---------------------------------------------------------------- git kaynakları

def ref_yol_coz(depo: str, ref_yol: str, cwd: Path):
    parcalar = ref_yol.split("/")
    if parcalar[:2] == ["refs", "heads"] and len(parcalar) > 2:
        parcalar = parcalar[2:]
    if re.fullmatch(r"[0-9a-fA-F]{40}", parcalar[0]):
        return parcalar[0], "/".join(parcalar[1:])
    kod, out, _ = g(["ls-remote", "--heads", "--tags", "--", depo], cwd, timeout=60)
    refler = set()
    for satir in out.splitlines():
        ad = satir.split("\t")[-1]
        for on in ("refs/heads/", "refs/tags/"):
            if ad.startswith(on):
                refler.add(ad[len(on):].removesuffix("^{}"))
    for i in range(len(parcalar), 0, -1):
        aday = "/".join(parcalar[:i])
        if aday in refler:
            return aday, "/".join(parcalar[i:])
    return parcalar[0], "/".join(parcalar[1:])


def _utf8_mi(yol: str) -> bool:
    try:
        yol.encode("utf-8")
        return True
    except UnicodeEncodeError:
        return False


def git_listele(k: dict, gecici: Path, derinlik: int):
    repo = gecici / "depo"
    repo.mkdir()
    for args in (["init", "-q", "--template=", "."], ["remote", "add", "origin", k["depo"]],
                 ["config", "core.sparseCheckout", "true"], ["config", "core.sparseCheckoutCone", "false"]):
        kod, _, err = g(args, repo)
        if kod != 0:
            raise o.Hata(f"Geçici depo hazırlanamadı: {err.strip()[-200:]}")
    alt = None
    if k["ref_yol"]:
        ref, alt = ref_yol_coz(k["depo"], k["ref_yol"], repo)
        k["ref"] = k["ref"] or ref
    o.ref_dogrula(k["ref"])
    kod, _, err = g(["fetch", "-q", f"--depth={derinlik}", "--filter=blob:none", "--no-tags",
                     "--no-recurse-submodules", "origin", k["ref"] or "HEAD"], repo, timeout=180)
    if kod != 0:
        raise o.Hata(f"Depo indirilemedi ({k['depo']} @ {k['ref'] or 'varsayılan dal'}): {err.strip()[-300:]}")
    _, out, _ = g(["rev-parse", "FETCH_HEAD^{commit}"], repo)
    sha = out.strip()
    _, tarih, _ = g(["log", "-1", "--format=%cI", sha], repo)
    varsayilan = None
    if not k["ref"]:
        _, out, _ = g(["ls-remote", "--symref", "origin", "HEAD"], repo, timeout=60)
        m = re.search(r"^ref: refs/heads/(\S+)\s+HEAD", out, re.M)
        varsayilan = m.group(1) if m else None
    kod, out, err = g(["ls-tree", "-r", "-z", "--full-tree", sha], repo, timeout=60)
    if kod != 0:
        raise o.Hata(f"Depo içeriği listelenemedi: {err.strip()[-200:]}")
    girdiler = []
    for kayit in out.split("\0"):
        if kayit:
            meta, _, yol = kayit.partition("\t")
            mod, tur, _oid = meta.split()
            girdiler.append((mod, tur, yol))
    dizinler = sorted({"/".join(y.split("/")[:-1]) for m, t, y in girdiler
                       if t == "blob" and y.split("/")[-1] == "SKILL.md" and not set(y.split("/")[:-1]) & ATLA
                       and _utf8_mi(y)})
    okunamayan = sum(1 for m, t, y in girdiler if t == "blob" and y.split("/")[-1] == "SKILL.md" and not _utf8_mi(y))
    # 1. aşama: yalnızca SKILL.md dosyaları
    sc = repo / ".git" / "info" / "sparse-checkout"
    sc.parent.mkdir(parents=True, exist_ok=True)
    sc.write_text("\n".join(desen(f"{d}/SKILL.md" if d else "SKILL.md") for d in dizinler) + "\n" if dizinler else "/.skill-yonetici-bos\n",
                  encoding="utf-8")
    kod, _, err = g(["checkout", "-q", "--force", "--detach", sha], repo, timeout=180)
    if kod != 0:
        raise o.Hata(f"SKILL.md dosyaları alınamadı: {err.strip()[-300:]}")
    depo_adi = (k["sahip_depo"] or k["depo"]).rstrip("/").split("/")[-1].removesuffix(".git")
    liste = []
    for d in dizinler:
        fm = o.on_bilgi_oku(repo / d / "SKILL.md")
        alti = [(m, t, y) for m, t, y in girdiler if d == "" or y.startswith(d + "/")]
        dizin_adi = d.split("/")[-1] if d else depo_adi
        acik = aciklama(fm)
        liste.append({
            "ad": ad_belirle(fm, dizin_adi), "dizin_adi": dizin_adi, "alt_yol": d,
            "aciklama": acik[:300], "aciklama_uzunlugu": len(acik),
            "dosya_sayisi": sum(1 for m, t, y in alti if t == "blob"),
            "symlink": [y for m, t, y in alti if m == "120000"][:5],
            "alt_modul": [y for m, t, y in alti if m == "160000"][:5],
            "bozuk_ad": sum(1 for m, t, y in alti if not _utf8_mi(y)),
            "ic_ice": [b for b in dizinler if b != d and (d == "" or b.startswith(d + "/"))][:5],
            "gizli_klasorde": any(p.startswith(".") for p in d.split("/") if p),
        })
    bilgi = {"commit": sha, "commit_tarihi": tarih.strip() or None, "varsayilan_dal": varsayilan, "okunamayan_klasor": okunamayan}
    return bilgi, liste, {"repo": repo, "sha": sha, "alt": alt}


def git_secilenleri_al(ctx: dict, secilen: list[dict]) -> Path:
    repo = ctx["repo"]
    if any(s["alt_yol"] == "" for s in secilen):
        desenler = ["/*"]
    else:
        desenler = [desen(s["alt_yol"] + "/") for s in secilen]
    (repo / ".git" / "info" / "sparse-checkout").write_text("\n".join(desenler) + "\n", encoding="utf-8")
    kod, _, err = g(["sparse-checkout", "reapply"], repo, timeout=300)
    if kod != 0:
        kod, _, err = g(["read-tree", "-mu", "HEAD"], repo, timeout=300)
    if kod != 0:
        raise o.Hata(f"Skill dosyaları alınamadı: {err.strip()[-300:]}")
    return repo


def agac_oid(ctx: dict, alt_yol: str) -> str | None:
    hedef = f"{ctx['sha']}:{alt_yol}" if alt_yol else f"{ctx['sha']}^{{tree}}"
    kod, out, _ = g(["rev-parse", hedef], ctx["repo"])
    return out.strip() if kod == 0 else None


def degisiklik_gecmisi(ctx: dict, onceki: str, alt_yol: str) -> dict:
    repo, sha = ctx["repo"], ctx["sha"]
    bicim = "--format=%H%x1f%cI%x1f%s"
    yol = ["--", alt_yol] if alt_yol else []
    kod, _, _ = g(["cat-file", "-e", f"{onceki}^{{commit}}"], repo)
    if kod == 0:
        kod, out, _ = g(["log", "-n", "30", bicim, f"{onceki}..{sha}", *yol], repo, timeout=60)
        kapsam = "onceki-commit'ten-beri"
    else:
        kod, out, _ = g(["log", "-n", "20", bicim, sha, *yol], repo, timeout=60)
        kapsam = "son-degisiklikler (önceki commit indirilen geçmişte bulunamadı)"
    commitler = []
    for satir in out.splitlines():
        p = satir.split("\x1f")
        if len(p) == 3:
            commitler.append({"commit": p[0][:12], "tarih": p[1], "konu": p[2][:200]})
    return {"kapsam": kapsam, "onceki_commit": onceki, "commitler": commitler}


# ---------------------------------------------------------------- klasör kaynakları

def klasor_listele(kok: Path, kok_adi: str) -> list[dict]:
    dizinler = []
    for yer, alt_dizinler, adlar in os.walk(kok, followlinks=False):
        alt_dizinler[:] = sorted(d for d in alt_dizinler if d not in ATLA and not (Path(yer) / d).is_symlink())
        if "SKILL.md" in adlar and not (Path(yer) / "SKILL.md").is_symlink():
            rel = Path(yer).relative_to(kok).as_posix()
            dizinler.append("" if rel == "." else rel)
    liste = []
    for d in sorted(dizinler):
        sd = kok / d if d else kok
        fm = o.on_bilgi_oku(sd / "SKILL.md")
        bilgi = o.klasor_bilgisi(sd, en_cok=0)
        dizin_adi = d.split("/")[-1] if d else kok_adi
        acik = aciklama(fm)
        liste.append({
            "ad": ad_belirle(fm, dizin_adi), "dizin_adi": dizin_adi, "alt_yol": d,
            "aciklama": acik[:300], "aciklama_uzunlugu": len(acik), "dosya_sayisi": bilgi["dosya_sayisi"],
            "symlink": bilgi["symlinkler"][:5], "alt_modul": [],
            "ic_ice": [b for b in dizinler if b != d and (d == "" or b.startswith(d + "/"))][:5],
            "gizli_klasorde": any(p.startswith(".") for p in d.split("/") if p),
        })
    return liste


# ---------------------------------------------------------------- seçim, inceleme

def sec(liste: list[dict], skill_f: list[str], yol_f: list[str]) -> tuple[list[dict], list[str]]:
    secilen, bulunamayan = [], []
    for f in yol_f:
        f = f.strip("/")
        if f == "SKILL.md":  # skill deponun kökünde
            f = ""
        eslesen = [s for s in liste if s["alt_yol"] == f]
        if not eslesen and f.endswith("/SKILL.md"):
            eslesen = [s for s in liste if s["alt_yol"] == f[: -len("/SKILL.md")]]
        if not eslesen:  # bir üst klasör verildiyse altındaki tek skill
            alti = [s for s in liste if f and s["alt_yol"].startswith(f + "/")]
            eslesen = alti if len(alti) == 1 else []
        if eslesen:
            secilen += [s for s in eslesen if s not in secilen]
        else:
            bulunamayan.append(f or "SKILL.md")
    for f in skill_f:
        eslesen = [s for s in liste if f in (s["ad"], s["dizin_adi"]) or o.slug(f) in (o.slug(s["ad"]), o.slug(s["dizin_adi"]))]
        if eslesen:
            secilen += [s for s in eslesen if s not in secilen]
        else:
            bulunamayan.append(f)
    return secilen, bulunamayan


def incele(klasor: Path, s: dict) -> dict:
    fm = o.on_bilgi_oku(klasor / "SKILL.md")
    bilgi = o.klasor_bilgisi(klasor, en_cok=200)
    risk = o.risk_tara(klasor)
    acik = aciklama(fm)
    return {
        "ad": s["ad"], "alt_yol": s["alt_yol"], "durum": "indirildi", "klasor": str(klasor),
        "aciklama": acik, "aciklama_uzunlugu": len(acik), "govde_satir": fm.get("_govde_satir"),
        "on_bilgi": risk["on_bilgi"], "dosya_sayisi": bilgi["dosya_sayisi"], "boyut": bilgi["boyut"],
        "boyut_metni": o.boyut_metni(bilgi["boyut"]), "dosyalar": bilgi["dosyalar"], "kesildi": bilgi["kesildi"],
        "calistirilabilir": bilgi["calistirilabilir"], "ikili": bilgi["ikili"],
        "parmak_izi": o.parmak_izi(klasor), "risk": risk,
        "ic_ice": s.get("ic_ice", []), "alt_modul": s.get("alt_modul", []),
    }


def karsilastir(eski: Path, yeni: Path, yeni_risk: dict) -> dict:
    """Farkı gösterir. Eksik gösterilen her dosya adıyla döner: kesilen (farkın başı var), gosterilmeyen (hiç yok)."""
    f = o.fark(eski, yeni)
    diffler, toplam, kesilen, gosterilmeyen = {}, 0, [], []
    for rel in sorted(f["degisen"] + f["eklenen"], key=lambda r: (r != "SKILL.md", r)):
        a, b = eski / rel, yeni / rel
        if (a.exists() and o.ikili_mi(a)) or (b.exists() and o.ikili_mi(b)):
            diffler[rel] = "(ikili dosya, fark gösterilemiyor)"
            continue
        if toplam >= LIMIT_FARK_TOPLAM or any(p.exists() and p.stat().st_size > LIMIT_FARK_GIRDI for p in (a, b)):
            gosterilmeyen.append(rel)
            continue
        a_s = a.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True) if a.exists() else []
        b_s = b.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
        d = "".join(difflib.unified_diff(a_s, b_s, f"kurulu/{rel}", f"yeni/{rel}", n=2))
        sinir = min(LIMIT_FARK_DOSYA, LIMIT_FARK_TOPLAM - toplam)
        if len(d) > sinir:
            kesilen.append(rel)
        diffler[rel] = d[:sinir]
        toplam += len(diffler[rel])
    eski_risk = o.risk_tara(eski)
    return {
        "ayni": not any(f.values()), **f, "diffler": diffler, "kesildi": bool(kesilen or gosterilmeyen),
        "kesilen_dosyalar": kesilen, "gosterilmeyen_dosyalar": gosterilmeyen,
        "yeni_klasor": str(yeni),
        "risk_kurulu": eski_risk["on_degerlendirme"], "risk_yeni": yeni_risk["on_degerlendirme"],
        "yeni_risk_kategorileri": sorted(set(yeni_risk["ozet"]) - set(eski_risk["ozet"])),
    }


# ---------------------------------------------------------------- akışlar

def bilgi(k: dict) -> dict:
    gh = o.github_ayir(k["depo"]) if k["depo"] else None
    if not gh:
        return {"kaynak": k, "destek": False, "neden": "Depo bilgisi yalnızca GitHub kaynakları için alınabiliyor"}
    v, hata = o.github_api(f"/repos/{gh[0]}/{gh[1]}")
    if hata:
        return {"kaynak": k, "destek": True, "hata": hata}
    return {
        "kaynak": k, "destek": True, "sahip_depo": v.get("full_name"), "aciklama": (v.get("description") or "")[:300],
        "yildiz": v.get("stargazers_count"), "fork": v.get("forks_count"), "acik_konu": v.get("open_issues_count"),
        "lisans": (v.get("license") or {}).get("spdx_id"), "olusturma": v.get("created_at"),
        "son_push": v.get("pushed_at"), "arsivlenmis": v.get("archived"), "boyut_kb": v.get("size"),
        "varsayilan_dal": v.get("default_branch"), "sahip_turu": (v.get("owner") or {}).get("type"),
        "fork_mu": v.get("fork"),
    }


def isle(k: dict, gecici: Path, a) -> dict:
    uyarilar: list[str] = []
    kaynak = {key: k[key] for key in ("tur", "girdi", "depo", "sahip_depo", "ref", "url")}
    ctx = None
    if k["tur"] == "git":
        gb, liste, ctx = git_listele(k, gecici, 100 if a.onceki_commit else 1)
        if gb.pop("okunamayan_klasor"):
            uyarilar.append("Klasör adı UTF-8 olmayan skill'ler listelenmedi")
        kaynak.update(gb, ref=k["ref"])
        if ctx["alt"]:
            a.yol.append(ctx["alt"])
        kok = None
    elif k["tur"] in ("arsiv-url", "yerel-arsiv"):
        if k["tur"] == "arsiv-url":
            arsiv = gecici / ("indirilen" + arsiv_uzantisi(k["url"]))
            url_indir(k["url"], arsiv, o.LIMIT_INDIRME)
        else:
            arsiv = Path(k["yol"])
            if arsiv.stat().st_size > o.LIMIT_INDIRME:
                raise o.Hata(f"Arşiv {o.boyut_metni(o.LIMIT_INDIRME)} sınırından büyük")
        kok = gecici / "acilmis"
        arsiv_ac(arsiv, kok)
        liste = klasor_listele(kok, re.sub(r"(\.tar\.gz|\.tgz|\.tar|\.zip)$", "", Path(urllib.parse.urlsplit(k["url"]).path if k["url"] else k["yol"]).name.lower()))
    elif k["tur"] == "dosya-url":
        kok = gecici / "acilmis"
        kok.mkdir()
        url_indir(k["url"], kok / "SKILL.md", LIMIT_TEK_DOSYA)
        if o.ikili_mi(kok / "SKILL.md"):
            raise o.Hata("İndirilen dosya metin değil")
        parcalar = [x for x in urllib.parse.urlsplit(k["url"]).path.split("/") if x]
        liste = klasor_listele(kok, o.slug(parcalar[-2]) if len(parcalar) >= 2 else "skill")
    else:  # yerel-klasor
        kok = Path(k["yol"])
        liste = klasor_listele(kok, kok.name)

    temel = {"kaynak": kaynak, "depodaki_skill_sayisi": len(liste), "uyarilar": uyarilar}
    if not liste:
        return {**temel, "gecici_klasor": None, "skills": [], "liste": [],
                "uyarilar": uyarilar + ["Bu kaynakta SKILL.md içeren bir klasör bulunamadı"]}
    secilen, bulunamayan = sec(liste, a.skill, a.yol)
    if bulunamayan:
        uyarilar.append("Eşleşmeyen seçim: " + ", ".join(bulunamayan))
    if a.liste:
        return {**temel, "liste": liste, "gecici_klasor": None}
    if not secilen:
        if bulunamayan:
            return {**temel, "liste": liste, "secim_gerekli": True, "gecici_klasor": None}
        if len(liste) == 1:
            secilen = liste
        elif a.hepsi:
            secilen = liste[:LIMIT_SECIM]
            if len(liste) > LIMIT_SECIM:
                uyarilar.append(f"Yalnızca ilk {LIMIT_SECIM} skill indirildi")
        else:
            return {**temel, "liste": liste, "secim_gerekli": True, "gecici_klasor": None}

    sonuc_skills, uygun = [], []
    adlar = set()
    for s in secilen:
        neden = None
        if s["symlink"]:
            neden = "symlink içeriyor (" + ", ".join(s["symlink"][:3]) + ")"
        elif s.get("bozuk_ad"):
            neden = f"adı UTF-8 olmayan {s['bozuk_ad']} dosya içeriyor"
        elif s["dosya_sayisi"] > o.LIMIT_DOSYA:
            neden = f"{s['dosya_sayisi']} dosya içeriyor; sınır {o.LIMIT_DOSYA}"
        elif not o.ad_uygun(s["ad"]):
            neden = f"adı klasör adı olarak kullanılamaz: {s['ad'][:80]!r}"
        elif s["ad"] in adlar:
            neden = "aynı adla başka bir skill de seçildi"
        if neden:
            sonuc_skills.append({"ad": s["ad"], "alt_yol": s["alt_yol"], "durum": "reddedildi", "neden": neden})
        else:
            adlar.add(s["ad"])
            uygun.append(s)
    if uygun and ctx:
        kok = git_secilenleri_al(ctx, uygun)
    hedef_kok = gecici / "skills"
    hedef_kok.mkdir(exist_ok=True)
    manifest = {"surum": 1, "zaman": o.simdi(), "kaynak": kaynak, "skills": {}}
    for s in uygun:
        kaynak_klasor = kok / s["alt_yol"] if s["alt_yol"] else kok
        hedef = hedef_kok / s["ad"]
        bilgi_ = o.klasor_bilgisi(kaynak_klasor, en_cok=0)  # sınırlar kopyalamadan önce
        neden = None
        if bilgi_["symlinkler"]:
            neden = "symlink içeriyor"
        elif bilgi_["boyut"] > o.LIMIT_ACILMIS:
            neden = f"boyutu {o.boyut_metni(bilgi_['boyut'])}; sınır {o.boyut_metni(o.LIMIT_ACILMIS)}"
        elif bilgi_["dosya_sayisi"] > o.LIMIT_DOSYA:
            neden = f"{bilgi_['dosya_sayisi']} dosya; sınır {o.LIMIT_DOSYA}"
        elif not (kaynak_klasor / "SKILL.md").is_file():
            neden = "SKILL.md yok"
        if neden:
            sonuc_skills.append({"ad": s["ad"], "alt_yol": s["alt_yol"], "durum": "reddedildi", "neden": neden})
            continue
        kopyala(kaynak_klasor, hedef)
        r = incele(hedef, s)
        r["agac"] = agac_oid(ctx, s["alt_yol"]) if ctx else None
        if s["alt_modul"]:
            uyarilar.append(f"{s['ad']}: alt modül (submodule) içeriği indirilmedi: {', '.join(s['alt_modul'])}")
        if s["ic_ice"]:
            uyarilar.append(f"{s['ad']}: içinde başka skill klasörleri de var: {', '.join(s['ic_ice'])}")
        sonuc_skills.append(r)
        manifest["skills"][s["ad"]] = {"alt_yol": s["alt_yol"], "agac": r["agac"], "parmak_izi": r["parmak_izi"],
                                       "risk_duzeyi": r["risk"]["on_degerlendirme"], "dosya_sayisi": r["dosya_sayisi"],
                                       "boyut": r["boyut"]}
    sonuc = {**temel, "gecici_klasor": str(gecici) if manifest["skills"] else None, "skills": sonuc_skills}
    indirilen = [r for r in sonuc_skills if r["durum"] == "indirildi"]
    if a.onceki_commit and ctx and indirilen:
        sonuc["degisiklikler"] = {r["ad"]: degisiklik_gecmisi(ctx, a.onceki_commit, r["alt_yol"]) for r in indirilen}
    if a.karsilastir:
        if len(indirilen) != 1:
            uyarilar.append("--karsilastir yalnızca tek skill indirildiğinde çalışır")
        else:
            sonuc["karsilastirma"] = karsilastir(Path(a.karsilastir).expanduser(), Path(indirilen[0]["klasor"]),
                                                 indirilen[0]["risk"])
    if manifest["skills"]:
        o.json_yaz(gecici / "manifest.json", manifest)
    for ara in ("depo", "acilmis"):
        shutil.rmtree(gecici / ara, ignore_errors=True)
    for f in gecici.glob("indirilen.*"):
        f.unlink(missing_ok=True)
    return sonuc


def main() -> int:
    ap = argparse.ArgumentParser(description="Bir skill kaynağını geçici klasöre indirir; hiçbir şey kurmaz, çalıştırmaz.")
    ap.add_argument("kaynak")
    ap.add_argument("--bilgi", action="store_true", help="Yalnızca GitHub depo bilgisi")
    ap.add_argument("--liste", action="store_true", help="Yalnızca skill listesi (SKILL.md'ler okunur)")
    ap.add_argument("--skill", action="append", default=[], help="Ada göre seç (birden çok verilebilir)")
    ap.add_argument("--yol", action="append", default=[], help="Kaynaktaki klasör yoluna göre seç")
    ap.add_argument("--ref", help="Dal, etiket ya da commit")
    ap.add_argument("--hepsi", action="store_true", help=f"Seçim yoksa hepsini indir (en çok {LIMIT_SECIM})")
    ap.add_argument("--onceki-commit", help="Bu commit'ten bu yana skill klasöründeki commit'leri listele")
    ap.add_argument("--karsilastir", help="İndirileni bu kurulu klasörle karşılaştır")
    a = ap.parse_args()
    try:
        k = coz(a.kaynak)
        if a.ref:
            k["ref"] = o.ref_dogrula(a.ref)
        if a.onceki_commit and not HEX.match(a.onceki_commit):
            raise o.Hata("--onceki-commit bir commit numarası olmalı")
        if k["skill"]:
            a.skill.append(k["skill"])
        if a.bilgi:
            o.cikti(bilgi(k))
            return 0
        gecici = o.gecici_klasor_olustur()
        try:
            sonuc = isle(k, gecici, a)
        except BaseException:
            shutil.rmtree(gecici, ignore_errors=True)
            raise
        if not sonuc.get("gecici_klasor"):
            shutil.rmtree(gecici, ignore_errors=True)
        o.cikti(sonuc)
        return 0
    except o.Hata as e:
        o.cikti({"hata": str(e)})
        return 1


if __name__ == "__main__":
    sys.exit(o.json_ana(main))
