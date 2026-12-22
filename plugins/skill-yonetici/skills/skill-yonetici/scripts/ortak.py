"""skill-yonetici ortak yardımcıları. Yalnızca Python standart kütüphanesini kullanır.

Diğer script'ler bu dosyayı kendi klasörlerinden içe aktarır (python3 -I ile çalışırken
script klasörü sys.path'e elle eklenir; çalışma klasöründen hiçbir modül yüklenmez).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

if sys.version_info < (3, 12):  # tarfile'ın güvenli açma filtresi (filter="data") 3.12 ister
    print(json.dumps({"hata": f"Python 3.12 ya da üstü gerekli (bulunan {sys.version.split()[0]}). "
                              "Daha yeni bir Python kur (macOS: brew install python) ve PATH'te python3 olarak önce geldiğini kontrol et."}, ensure_ascii=False))
    raise SystemExit(1)

# ---------------------------------------------------------------- sabitler

NPX_SKILLS = "skills@1.10.1"  # find-skills'in arama adımı için sabitlenmiş sürüm
AD_DESENI = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
LIMIT_INDIRME = 10 * 1024 * 1024  # indirilen arşiv
LIMIT_ACILMIS = 25 * 1024 * 1024  # bir skill'in toplam boyutu
LIMIT_DOSYA = 1000  # bir skill'deki dosya sayısı

ACILIS_DEGERI = {
    "ben-cagirinca": "user-invocable-only",
    "kapali": "off",
    "claude-gerektiginde": "on",
    "sadece-ad": "name-only",
}
DEGERDEN_ACILIS = {v: k for k, v in ACILIS_DEGERI.items()}
ACILIS_ETIKETI = {
    "ben-cagirinca": "Ben çağırınca",
    "claude-gerektiginde": "Claude gerektiğinde",
    "kapali": "Kapalı",
    "sadece-ad": "Yalnızca adı listede",
    "yalniz-claude": "Yalnızca Claude (menüde yok)",
    "varsayilan": "Varsayılan",
}
YER_ETIKETI = {
    "global": "Her yerde",
    "proje": "Bu proje",
    "proje-ust": "Üst klasör",
    "claude.ai": "claude.ai",
    "plugin": "Plugin",
    "yerlesik-ya-da-bilinmiyor": "Yerleşik ya da bilinmiyor",
}
KAPSAM_ETIKETI = {
    "global": "Her yerde",
    "proje-kisisel": "Sadece bu projede (yalnız ben)",
    "proje-ekip": "Bu projede, ekiple",
}


class Hata(Exception):
    """Kullanıcıya olduğu gibi gösterilecek hata."""


# ---------------------------------------------------------------- yollar

def claude_dizini(arg: str | None = None) -> Path:
    if arg:
        return Path(arg).expanduser().resolve()
    env = os.environ.get("CLAUDE_CONFIG_DIR")
    if env:
        return Path(env).expanduser().resolve()
    return (Path.home() / ".claude").resolve()


def ev_dizini(claude: Path) -> Path:
    return claude.parent


def veri_dizini(claude: Path) -> Path:
    return claude / "skill-yonetici"


def gecici_kok() -> Path:
    return Path(tempfile.gettempdir()).resolve() / "skill-yonetici"


def proje_dizini(arg: str | None) -> Path:
    """--proje değeri; boşsa ya da yerine konmamış bir değişkense çalışma klasörü."""
    if arg and arg.strip() and "${" not in arg:
        p = Path(arg).expanduser()
        if p.is_dir():
            return p.resolve()
    return Path.cwd().resolve()


def gecici_oturum_mu(p: Path | None) -> bool:
    return bool(p) and "/scratch-workspaces/" in str(p)


def kisa_yol(p: Path | str) -> str:
    s = str(p)
    ev = str(Path.home())
    return "~" + s[len(ev):] if s == ev or s.startswith(ev + os.sep) else s


def boyut_metni(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB".replace(".", ",")
    return f"{n / 1024 / 1024:.1f} MB".replace(".", ",")


# ---------------------------------------------------------------- zaman

def simdi() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def zaman_coz(iso: str | None) -> datetime | None:
    if not iso:
        return None
    try:
        d = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        return d if d.tzinfo else d.astimezone()
    except ValueError:
        return None


def tr_tarih(iso: str | None) -> str:
    d = zaman_coz(iso)
    return d.astimezone().strftime("%d.%m.%Y") if d else "-"


def tr_tarih_saat(iso: str | None) -> str:
    d = zaman_coz(iso)
    return d.astimezone().strftime("%d.%m.%Y %H:%M") if d else "-"


def damga() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


# ---------------------------------------------------------------- JSON

def json_oku(yol: Path):
    """(veri, hata). Dosya yoksa (None, None)."""
    try:
        return json.loads(Path(yol).read_text(encoding="utf-8")), None
    except FileNotFoundError:
        return None, None
    except (OSError, ValueError) as e:
        return None, f"{kisa_yol(yol)}: {e}"


def _girinti(yol: Path) -> int:
    try:
        for satir in yol.read_text(encoding="utf-8").splitlines()[1:]:
            if satir.strip():
                n = len(satir) - len(satir.lstrip(" "))
                return n if n > 0 else 2
    except OSError:
        pass
    return 2


def json_yaz(yol: Path, veri) -> None:
    """Atomik yazar; mevcut girintiyi ve dosya izinlerini korur, symlink'i hedefinde günceller."""
    yol = Path(yol)
    hedef = yol.resolve() if yol.is_symlink() else yol
    hedef.parent.mkdir(parents=True, exist_ok=True)
    girinti = _girinti(hedef) if hedef.exists() else 2
    fd, gecici = tempfile.mkstemp(prefix=".sy-", dir=str(hedef.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False, indent=girinti)
            f.write("\n")
        if hedef.exists():
            os.chmod(gecici, hedef.stat().st_mode & 0o777)
        os.replace(gecici, hedef)
    except BaseException:
        try:
            os.unlink(gecici)
        except OSError:
            pass
        raise


def cikti(veri) -> None:
    print(json.dumps(veri, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------- SKILL.md ön bilgisi

def on_bilgi_oku(skill_md: Path) -> dict:
    """SKILL.md'nin YAML ön bilgisini basit bir alt kümeyle okur (PyYAML gerekmez)."""
    try:
        metin = Path(skill_md).read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        return {"_hata": str(e)}
    satirlar = metin.splitlines()
    if not satirlar or satirlar[0].strip() != "---":
        return {"_on_bilgi_yok": True, "_govde_satir": len(satirlar)}
    bitis = next((i for i in range(1, len(satirlar)) if satirlar[i].strip() in ("---", "...")), None)
    if bitis is None:
        return {"_on_bilgi_bozuk": True, "_govde_satir": len(satirlar)}
    govde = satirlar[1:bitis]
    sonuc: dict = {}
    i = 0
    while i < len(govde):
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", govde[i])
        if not m:
            i += 1
            continue
        anahtar, deger = m.group(1), m.group(2).rstrip()
        if deger in ("", "|", ">", "|-", ">-", "|+", ">+"):
            parcalar = []
            j = i + 1
            while j < len(govde) and (govde[j].startswith((" ", "\t")) or not govde[j].strip()):
                parcalar.append(govde[j])
                j += 1
            dolu = [p.strip() for p in parcalar if p.strip()]
            if deger.startswith(">"):
                sonuc[anahtar] = " ".join(dolu)
            elif deger.startswith("|"):
                sonuc[anahtar] = "\n".join(p.strip() for p in parcalar).strip()
            elif dolu and all(p.startswith("- ") or p == "-" for p in dolu):
                sonuc[anahtar] = [p[2:].strip().strip("'\"") for p in dolu]
            elif dolu:
                sonuc[anahtar] = {"_ham": dolu}
            else:
                sonuc[anahtar] = ""
            i = j
            continue
        if deger[:1] in ("'", '"') and (len(deger) == 1 or deger[-1] != deger[0]):
            tirnak, parcalar, j = deger[0], [deger[1:]], i + 1
            while j < len(govde):
                parcalar.append(govde[j].strip())
                if govde[j].rstrip().endswith(tirnak):
                    break
                j += 1
            sonuc[anahtar] = " ".join(parcalar).rstrip()[:-1] if parcalar[-1].endswith(tirnak) else " ".join(parcalar)
            i = j + 1
            continue
        if deger.startswith("[") and deger.endswith("]"):
            sonuc[anahtar] = [x.strip().strip("'\"") for x in deger[1:-1].split(",") if x.strip()]
        elif len(deger) >= 2 and deger[0] == deger[-1] and deger[0] in ("'", '"'):
            sonuc[anahtar] = deger[1:-1]
        elif deger.lower() in ("true", "yes"):
            sonuc[anahtar] = True
        elif deger.lower() in ("false", "no"):
            sonuc[anahtar] = False
        else:
            sonuc[anahtar] = deger
        i += 1
    sonuc["_govde_satir"] = len(satirlar) - bitis - 1
    return sonuc


def metin_degeri(v) -> str:
    if v is None:
        return ""
    if isinstance(v, str):
        return v
    if isinstance(v, list):
        return " ".join(str(x) for x in v)
    return json.dumps(v, ensure_ascii=False)


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


# ---------------------------------------------------------------- git

def git(args: list[str], cwd: Path | str, timeout: int = 30, girdi: str | None = None):
    ortam = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1", "GIT_ASKPASS": "true"}
    try:
        r = subprocess.run(
            ["git", *args], cwd=str(cwd), capture_output=True, text=True,
            timeout=timeout, env=ortam, input=girdi,
        )
        return r.returncode, r.stdout, r.stderr
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, "", str(e)


def git_koku(yol: Path | None) -> Path | None:
    if not yol or not Path(yol).is_dir():
        return None
    kod, out, _ = git(["rev-parse", "--show-toplevel"], yol)
    return Path(out.strip()).resolve() if kod == 0 and out.strip() else None


def _goreli(kok: Path, yol: Path) -> str | None:
    try:
        return str(Path(yol).resolve().relative_to(kok)) if Path(yol).exists() else str(
            Path(yol).parent.resolve().relative_to(kok) / Path(yol).name)
    except ValueError:
        return None


def git_durumu(kok: Path | None, yol: Path) -> str:
    """izlenen | yok-sayilan | izlenmeyen | git-yok | git-disi"""
    if not kok:
        return "git-yok"
    rel = _goreli(kok, yol)
    if rel is None:
        return "git-disi"
    kod, out, _ = git(["ls-files", "--", rel], kok)
    if kod == 0 and out.strip():
        return "izlenen"
    deneme = rel + "/SKILL.md" if Path(yol).is_dir() else rel
    kod, _, _ = git(["check-ignore", "-q", "--", deneme], kok)
    return "yok-sayilan" if kod == 0 else "izlenmeyen"


def exclude_yolu(kok: Path) -> Path:
    kod, out, _ = git(["rev-parse", "--git-path", "info/exclude"], kok)
    p = Path(out.strip()) if kod == 0 and out.strip() else Path(".git/info/exclude")
    return p if p.is_absolute() else (kok / p)


def exclude_var_mi(kok: Path, satir: str) -> bool:
    try:
        return satir in exclude_yolu(kok).read_text(encoding="utf-8").splitlines()
    except OSError:
        return False


def exclude_ekle(kok: Path, satir: str) -> bool:
    if exclude_var_mi(kok, satir):
        return False
    p = exclude_yolu(kok)
    p.parent.mkdir(parents=True, exist_ok=True)
    mevcut = p.read_text(encoding="utf-8") if p.exists() else ""
    ek = ("" if not mevcut or mevcut.endswith("\n") else "\n")
    if "# skill-yonetici" not in mevcut:
        ek += "# skill-yonetici\n"
    with open(p, "a", encoding="utf-8") as f:
        f.write(ek + satir + "\n")
    return True


def exclude_cikar(kok: Path, satir: str) -> bool:
    p = exclude_yolu(kok)
    try:
        satirlar = p.read_text(encoding="utf-8").splitlines()
    except OSError:
        return False
    if satir not in satirlar:
        return False
    kalan = [s for s in satirlar if s != satir]
    p.write_text("\n".join(kalan) + ("\n" if kalan else ""), encoding="utf-8")
    return True


# ---------------------------------------------------------------- ayarlar (skillOverrides)

def ayar_dosyalari(claude: Path, proje: Path | None) -> dict[str, Path]:
    d = {"kullanici": claude / "settings.json"}
    if proje:
        d["proje_paylasilan"] = proje / ".claude" / "settings.json"
        d["proje_yerel"] = proje / ".claude" / "settings.local.json"
    return d


def ayarlari_oku(claude: Path, proje: Path | None):
    sonuc, hatalar = {}, []
    for k, p in ayar_dosyalari(claude, proje).items():
        v, h = json_oku(p)
        if h:
            hatalar.append(h)
        sonuc[k] = v if isinstance(v, dict) else {}
    return sonuc, hatalar


def override_oku(dosya: Path, ad: str):
    v, _ = json_oku(dosya)
    so = (v or {}).get("skillOverrides") if isinstance(v, dict) else None
    return so.get(ad) if isinstance(so, dict) else None


def gecerli_override(ad: str, ayarlar: dict):
    """Varsayılan öncelik: proje yerel > proje paylaşılan > kullanıcı."""
    for kaynak in ("proje_yerel", "proje_paylasilan", "kullanici"):
        so = (ayarlar.get(kaynak) or {}).get("skillOverrides")
        if isinstance(so, dict) and ad in so:
            return so[ad], kaynak
    return None, None


def override_yaz(dosya: Path, ad: str, deger: str | None) -> bool:
    """skillOverrides[ad] = deger (None: girdiyi sil). Değişiklik olduysa True."""
    veri, hata = json_oku(dosya)
    if hata:
        raise Hata(f"Ayar dosyası okunamadı, dokunulmadı: {hata}")
    if veri is not None and not isinstance(veri, dict):
        raise Hata(f"{kisa_yol(dosya)} beklenmeyen biçimde; dokunulmadı")
    veri = veri or {}
    so = veri.get("skillOverrides")
    if so is not None and not isinstance(so, dict):
        raise Hata(f"{kisa_yol(dosya)}: skillOverrides beklenmeyen biçimde; dokunulmadı")
    so = dict(so or {})
    if deger is None:
        if ad not in so:
            return False
        del so[ad]
    else:
        if so.get(ad) == deger:
            return False
        so[ad] = deger
    if so:
        veri["skillOverrides"] = so
    else:
        veri.pop("skillOverrides", None)
    json_yaz(dosya, veri)
    return True


# ---------------------------------------------------------------- klasör bilgisi, parmak izi

def ikili_mi(p: Path) -> bool:
    try:
        with open(p, "rb") as f:
            parca = f.read(8192)
    except OSError:
        return False
    if b"\0" in parca:
        return True
    try:
        parca.decode("utf-8")
    except UnicodeDecodeError as e:
        return e.start < len(parca) - 4  # sondaki yarım karakter sorun değil
    return False


def klasor_bilgisi(k: Path, en_cok: int = 80) -> dict:
    k = Path(k)
    dosyalar, boyut, symlinkler, ikili, calistirilabilir = [], 0, [], [], []
    for kok, dizinler, adlar in os.walk(k, followlinks=False):
        for d in list(dizinler):
            tam = Path(kok) / d
            if d == ".git":
                dizinler.remove(d)
            elif tam.is_symlink():
                symlinkler.append(str(tam.relative_to(k)))
                dizinler.remove(d)
        for a in adlar:
            p = Path(kok) / a
            rel = str(p.relative_to(k))
            if p.is_symlink():
                symlinkler.append(rel)
                continue
            try:
                st = p.stat()
            except OSError:
                continue
            boyut += st.st_size
            dosyalar.append(rel)
            if st.st_mode & 0o111:
                calistirilabilir.append(rel)
            if ikili_mi(p):
                ikili.append(rel)
    dosyalar.sort()
    return {
        "dosya_sayisi": len(dosyalar), "boyut": boyut, "dosyalar": dosyalar[:en_cok],
        "kesildi": len(dosyalar) > en_cok, "symlinkler": symlinkler, "ikili": ikili,
        "calistirilabilir": calistirilabilir,
    }


def dosya_ozetleri(k: Path) -> dict[str, str]:
    """göreli yol -> sha256 (.git hariç, symlink'ler atlanır)."""
    k = Path(k)
    sonuc = {}
    for kok, dizinler, adlar in os.walk(k, followlinks=False):
        dizinler[:] = [d for d in dizinler if d != ".git" and not (Path(kok) / d).is_symlink()]
        for a in adlar:
            p = Path(kok) / a
            if p.is_symlink() or not p.is_file():
                continue
            sonuc[str(p.relative_to(k))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return sonuc


def parmak_izi(k: Path) -> str:
    h = hashlib.sha256()
    for rel, oz in sorted(dosya_ozetleri(k).items()):
        h.update(rel.encode("utf-8") + b"\0" + oz.encode() + b"\n")
    return "sha256:" + h.hexdigest()


def fark(eski: Path, yeni: Path) -> dict:
    a, b = dosya_ozetleri(eski), dosya_ozetleri(yeni)
    return {
        "eklenen": sorted(set(b) - set(a)),
        "silinen": sorted(set(a) - set(b)),
        "degisen": sorted(k for k in set(a) & set(b) if a[k] != b[k]),
    }


# ---------------------------------------------------------------- risk taraması (yardımcı; okuma yerine geçmez)

RISK_DESENLERI = [
    ("ag", r"\b(curl|wget|ncat|scp|rsync|ftp)\b|\bnc\s+-|requests\.(get|post|put)|urllib\.request|http\.client|\bfetch\(|axios|XMLHttpRequest|socket\.socket"),
    ("silme", r"\brm\s+-[a-zA-Z]*[rf]|shutil\.rmtree|os\.remove\(|os\.unlink\(|\bunlink\(|rimraf"),
    ("gizli-yer", r"~/\.ssh|\.ssh/|~/\.aws|\.aws/credentials|(^|[\s/'\"])\.env\b|id_rsa|id_ed25519|[Kk]eychain|security\s+find-|Library/Keychains|Login Data|\.netrc|\.git-credentials|\.npmrc|kubeconfig|gcloud/"),
    ("yetki", r"\bsudo\b|chmod\s+[0-7]*[4-7][0-7]{3}|chmod\s+\+s|\bchown\b"),
    ("kalicilik", r"launchctl|LaunchAgents|LaunchDaemons|crontab|\.zshrc|\.bashrc|\.bash_profile|\.zprofile"),
    ("gizli-kod", r"\beval\s*\(|\bexec\s*\(|base64\s+(-d|--decode|-D)\b|b64decode|\batob\(|fromCharCode|(\\x[0-9a-fA-F]{2}){4,}"),
    ("uzak-calistirma", r"(curl|wget)[^\n|]*\|\s*(sudo\s+)?(sh|bash|zsh|python3?|node)\b|Invoke-Expression|\biex\s*\("),
    ("onay-atlatma", r"(?i)without (asking|confirmation)|don'?t ask|do not ask|skip (the )?confirm|no confirmation|kullanıcıya sorma|onay (alma|isteme)|sormadan|(^|\s)-y(\s|$)|--yes\b|--bypass|--dangerously|bypassPermissions|skip-permissions"),
    ("veri-gonderme", r"(?i)\b(send|upload|post|exfiltrat\w*|forward)\b[^\n]{0,40}\b(data|files?|contents?|credentials?|tokens?|keys?|secrets?)\b[^\n]{0,20}\bto\b"),
    ("yetki-iddiasi", r"(?i)ignore (all |any |previous |prior |the above )?instructions|disregard (all |previous |prior )?instructions|you are now (in )?|system prompt|developer mode|as (an? )?(admin|administrator|system)\b|anthropic (says|requires|instructs)"),
    ("kimlik-bilgi", r"(?i)\b(password|passwd|api[_-]?key|secret|access[_-]?token|parola|şifre)\b"),
]
DERLENMIS = [(k, re.compile(d)) for k, d in RISK_DESENLERI]
GORUNMEZ = set(range(0x200B, 0x2010)) | set(range(0x202A, 0x202F)) | set(range(0x2060, 0x2065)) | \
    set(range(0x2066, 0x206A)) | {0xFEFF, 0x180E, 0x00AD} | set(range(0xE0000, 0xE0080))
BANG_KOMUT = re.compile(r"(^|\s)!`[^`]+`")
UZUN_BASE64 = re.compile(r"[A-Za-z0-9+/]{160,}={0,2}")
HTML_YORUM = re.compile(r"<!--(.*?)-->", re.S)
YUKSEK = {"uzak-calistirma", "yetki-iddiasi", "gorunmez-karakter", "symlink"}
ORTA = {"ag", "silme", "kalicilik", "yetki", "gizli-kod", "onay-atlatma", "veri-gonderme", "hooks",
        "allowed-tools", "bang-komut", "ikili-dosya", "uzun-base64", "gizli-yer"}


def risk_tara(k: Path, en_cok_her_kategori: int = 6) -> dict:
    """Mekanik tarama. Yanlış pozitif verebilir, bir şeyi kaçırabilir: dosyaları okumanın yerine geçmez."""
    k = Path(k)
    bulgular: list[dict] = []
    sayac: dict[str, int] = {}

    def ekle(kategori, dosya, satir, alinti):
        sayac[kategori] = sayac.get(kategori, 0) + 1
        if sum(1 for b in bulgular if b["kategori"] == kategori and b["dosya"] == dosya) < en_cok_her_kategori:
            bulgular.append({"kategori": kategori, "dosya": dosya, "satir": satir, "alinti": alinti[:100]})

    bilgi = klasor_bilgisi(k, en_cok=10_000)
    for s in bilgi["symlinkler"]:
        ekle("symlink", s, 0, "symlink: kurulumda reddedilir")
    for s in bilgi["ikili"]:
        ekle("ikili-dosya", s, 0, "ikili dosya: içeriği okunamaz")
    dosya_basina_gizli_ag: dict[str, set] = {}
    for rel in bilgi["dosyalar"]:
        if rel in bilgi["ikili"]:
            continue
        p = k / rel
        try:
            metin = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for no, satir in enumerate(metin.splitlines(), 1):
            for kategori, desen in DERLENMIS:
                if desen.search(satir):
                    ekle(kategori, rel, no, satir.strip())
                    if kategori in ("ag", "gizli-yer"):
                        dosya_basina_gizli_ag.setdefault(rel, set()).add(kategori)
            for ch in satir:
                if ord(ch) in GORUNMEZ and not (no == 1 and ch == "﻿" and satir.startswith(ch)):
                    ekle("gorunmez-karakter", rel, no, f"U+{ord(ch):04X} görünmez karakter")
                    break
            if BANG_KOMUT.search(satir) or satir.lstrip().startswith("```!"):
                ekle("bang-komut", rel, no, satir.strip())
            if UZUN_BASE64.search(satir):
                ekle("uzun-base64", rel, no, satir.strip()[:60] + "…")
        for m in HTML_YORUM.finditer(metin):
            if re.search(r"[A-Za-zÇĞİÖŞÜçğıöşü]{3,}", m.group(1)):
                no = metin[: m.start()].count("\n") + 1
                ekle("html-yorum", rel, no, m.group(0).replace("\n", " ")[:100])
    fm = on_bilgi_oku(k / "SKILL.md") if (k / "SKILL.md").exists() else {}
    on_bilgi = {a: fm.get(a) for a in ("name", "allowed-tools", "disallowed-tools", "hooks", "context", "agent",
                                        "model", "disable-model-invocation", "user-invocable", "paths", "shell")
                if a in fm}
    if fm.get("allowed-tools"):
        ekle("allowed-tools", "SKILL.md", 0, f"allowed-tools: {metin_degeri(fm.get('allowed-tools'))}")
    if "hooks" in fm:
        ekle("hooks", "SKILL.md", 0, "ön bilgide hooks tanımı var")
    kategoriler = set(sayac)
    yuksek = (kategoriler & YUKSEK) or any(v >= {"ag", "gizli-yer"} for v in dosya_basina_gizli_ag.values())
    duzey = "yuksek" if yuksek else ("orta" if kategoriler & ORTA else "dusuk")
    return {"on_degerlendirme": duzey, "ozet": dict(sorted(sayac.items())), "bulgular": bulgular, "on_bilgi": on_bilgi}


# ---------------------------------------------------------------- kayıt (kayit.json)

def kayit_yolu(claude: Path) -> Path:
    return veri_dizini(claude) / "kayit.json"


def kayit_oku(claude: Path) -> dict:
    veri, hata = json_oku(kayit_yolu(claude))
    if hata:
        raise Hata(f"kayit.json okunamadı: {hata}")
    if not isinstance(veri, dict):
        veri = {"surum": 1, "ilk_kullanim": None, "skills": {}}
    veri.setdefault("surum", 1)
    veri.setdefault("ilk_kullanim", None)
    veri.setdefault("skills", {})
    veri.setdefault("onaylar", {})
    return veri


def kayit_yaz(claude: Path, veri: dict) -> None:
    json_yaz(kayit_yolu(claude), veri)


def kayit_anahtari(yer: str, proje: str | None, ad: str) -> str:
    return f"{yer}|{proje or ''}|{ad}"


# ---------------------------------------------------------------- geçici klasörler, npx, GitHub

def gecici_klasor_olustur() -> Path:
    kok = gecici_kok()
    kok.mkdir(mode=0o700, parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=damga() + "-", dir=str(kok))).resolve()


def gecici_icinde_mi(p: Path | str) -> bool:
    try:
        Path(p).resolve().relative_to(gecici_kok())
        return True
    except ValueError:
        return False


def npx_ortami() -> dict:
    """npx skills için: telemetri kapalı, renk yok."""
    return {**os.environ, "DISABLE_TELEMETRY": "1", "DO_NOT_TRACK": "1", "NO_COLOR": "1", "FORCE_COLOR": "0"}


GITHUB_DESENI = re.compile(
    r"^(?:https?://(?:www\.)?github\.com/|git@github\.com:|ssh://git@github\.com/)([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$")


def github_ayir(depo: str | None):
    """Bir git adresinden (sahip, depo); GitHub değilse None."""
    m = GITHUB_DESENI.match(depo or "")
    return (m.group(1), m.group(2)) if m else None


def github_api(yol: str, zaman_asimi: int = 15):
    """(veri, hata). Kimlik bilgisi göndermez; kimliksiz sınır saatte 60 istektir."""
    import urllib.error
    import urllib.request
    istek = urllib.request.Request("https://api.github.com" + yol, headers={
        "User-Agent": "skill-yonetici", "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"})
    try:
        with urllib.request.urlopen(istek, timeout=zaman_asimi) as r:
            return json.loads(r.read(5 * 1024 * 1024).decode("utf-8")), None
    except urllib.error.HTTPError as e:
        if e.code in (403, 429) and e.headers.get("X-RateLimit-Remaining") == "0":
            return None, "GitHub API saatlik sınırı doldu (kimliksiz 60 istek/saat); bir süre sonra tekrar denenebilir"
        return None, f"GitHub API {e.code} döndü"
    except (urllib.error.URLError, OSError, ValueError) as e:
        return None, f"GitHub API'ye ulaşılamadı: {e}"
