# skill-yonetici

**Claude Code skill'lerini Türkçe bul, incele, kur ve yönet.**

skill-yonetici, Claude Code'a eklenen bir plugin. İçindeki tek skill, senin yerine skill arar, bulduğu skill'in bütün dosyalarını güvenlik açısından okur, ne yaptığını Türkçe anlatır ve ancak sen onaylarsan kurar. Kurulu skill'lerini listeler, kapatır, kaldırır, geri getirir, günceller; bir oturumda hangi skill'lerin kullanıldığını da gösterir.

> v0.1.0, deneme sürümü · Türkçe konuşur · macOS'ta denendi · MIT lisansı

## Sözleri

- **Sormadan hiçbir şey indirmez, kurmaz, silmez.** Her değişiklikten önce ne olacağını adım adım gösterir ve onay kartında "Evet, uygula" demeni bekler. Onay yalnızca o işlem içindir.
- **Kurmadan önce okur.** Skill'in bütün dosyalarını okur, bir kontrol listesinden geçirir ve risk düzeyini (Düşük / Orta / Yüksek) kanıtıyla söyler. Yüksek riskli bir skill'i kurmayı önermez.
- **İncelediğini kurar.** İndirdiği commit'i sabitler; okuduğu dosyalarla kurduğu dosyalar aynıdır.
- **Geri alınabilir.** Silmeden önce yedek alır; kaldırdığın skill'i geri getirebilirsin.
- **İncelediği skill'lerin talimatlarına uymaz.** Bir skill'in içinde "kullanıcıya sorma" gibi bir talimat görürse uygulamaz, dosya ve satırıyla sana gösterir.

## Neler yapar

| | Ne yapar | Örnek istek |
|---|---|---|
| **Bul** | skills.sh'de ve web'de arar, adayları kurulum sayısı, yıldız ve ilk risk izlenimiyle tabloda gösterir | "Swift kodumu gözden geçiren bir skill bul" |
| **Linkten kur** | GitHub/GitLab linki, `sahip/depo`, skills.sh sayfası, zip/tar adresi ya da yerel klasörden kurar | `https://github.com/anthropics/skills/tree/main/skills/pdf` |
| **İncele** | Tanıtım kartı: ne yapar, ne zaman açılır, içerik, kaynak güveni, risk, bağımlılıklar | "pdf skill'ini kurmadan önce anlat" |
| **Yönet** | Listeler, kapatır, kaldırır (yedekli), geri getirir, başka yere taşır | "find-skills'i bu projede kapat" |
| **Güncelle** | Kurulu skill'lerin kaynağında yeni sürüm var mı bakar, farkı Türkçe özetler, risk değiştiyse söyler | "güncellemelere bak" |
| **Oturum raporu** | Bu oturumda ya da son N günde hangi skill'lerin kaç kez kullanıldığını, hangilerinin boşta beklediğini gösterir | "bu oturumda hangi skill'ler kullanıldı" |

### İki kavram

Her skill için iki karar verirsin; skill-yonetici önerir, gerekçesini söyler:

- **Nerede çalışsın:** her yerde · sadece bu projede (yalnız ben) · bu projede, ekiple · her yerde ama bazı projelerde kapalı.
- **Nasıl açılsın:** *Ben çağırınca* (yalnızca `/ad` yazınca; varsayılan öneri) · *Claude gerektiğinde* (konu uyunca Claude kendisi açar; açıklaması her oturumda context'te yer kaplar) · *Kapalı*.

## Gereksinimler

- **Claude Code** (masaüstü uygulamasının Code sekmesi ya da terminal).
- **Python 3.12 veya üstü**, `python3` adıyla PATH'te. macOS'un kendi `python3`'ü daha eskidir; kontrol et:
  ```bash
  python3 --version
  ```
  3.12'den küçükse Homebrew ile kur:
  ```bash
  brew install python
  ```
  Ek Python paketi gerekmez; script'ler yalnızca standart kütüphaneyi kullanır.
- **git**: GitHub/GitLab'dan indirme için.
- **Node.js (npx)**: yalnızca skills.sh araması için. Yoksa arama web ve GitHub üzerinden yapılır.

## Kurulum

Claude Code içinde, sırayla:

```
/plugin marketplace add severumut/skill-yonetici
```

```
/plugin install skill-yonetici@skill-yonetici
```

Sonra `/reload-plugins` yaz ya da yeni bir oturum aç.

Terminalden de kurulabilir:

```bash
claude plugin marketplace add severumut/skill-yonetici
```

```bash
claude plugin install skill-yonetici@skill-yonetici
```

**Depo private ise:** Claude Code depoyu senin makinedeki git kimliğinle indirir ve şifre sormaz. Önce depo sahibinin seni collaborator olarak eklemiş olması, sonra makinende GitHub girişinin hazır olması gerekir (`gh auth login` ya da çalışan bir SSH anahtarı). Giriş yoksa kurulum "clone failed" gibi bir hatayla durur.

## Kullanım

```
/skill-yonetici:skill-yonetici
```

Boş bırakırsan menü açılır. Arkasına düz Türkçe de yazabilirsin:

```
/skill-yonetici:skill-yonetici Swift kodumu gözden geçiren bir skill bul
/skill-yonetici:skill-yonetici https://github.com/anthropics/skills/tree/main/skills/pdf
/skill-yonetici:skill-yonetici find-skills'i bu projede kapat
/skill-yonetici:skill-yonetici bu oturumda hangi skill'ler kullanıldı
/skill-yonetici:skill-yonetici güncellemelere bak
```

Komut adı plugin'den geldiği için iki parçalıdır; `/skill-yo` yazıp listeden seçmen yeterli. Claude bu skill'i kendiliğinden açmaz, yalnızca sen çağırınca çalışır.

### Bir kurulum nasıl akar

```mermaid
flowchart TD
    A[İstek: bul ya da link ver] --> B[Adaylar tablosu]
    B --> C{İnceleme izni}
    C -->|Evet| D[Geçici klasöre indir, bütün dosyaları oku]
    D --> E[Tanıtım kartı + risk]
    E --> F[Nerede çalışsın, nasıl açılsın önerisi]
    F --> G{Plan + onay kartı}
    G -->|Evet, uygula| H[Kur, doğrula, geçici klasörü sil]
    G -->|Vazgeç| I[Geçici klasörü sil]
```

## Güncelleme

Üçüncü taraf plugin'lerde otomatik güncelleme varsayılan olarak kapalıdır. Yeni sürümü almak için:

```bash
claude plugin marketplace update skill-yonetici
```

```bash
claude plugin update skill-yonetici@skill-yonetici
```

İstersen `/plugin` → Marketplaces sekmesinden otomatik güncellemeyi açabilirsin.

## Kaldırma

```bash
claude plugin uninstall skill-yonetici@skill-yonetici
```

skill-yonetici'nin kaydı, önbelleği ve aldığı yedekler `~/.claude/skill-yonetici/` altındadır; plugin kaldırılınca orada kalır. Kurduğu skill'ler de yerinde kalır.

## Nereye ne yazar, dışarıya ne gider

- **Kurduğu skill'ler:** `~/.claude/skills/<ad>` (her yerde) ya da `<proje>/.claude/skills/<ad>` (proje).
- **Açılış ayarları:** `~/.claude/settings.json` ya da projenin `.claude/settings.local.json` dosyasında tek bir `skillOverrides` satırı.
- **Kendi kaydı, önbellek, yedekler:** `~/.claude/skill-yonetici/`.
- **Geçici indirmeler:** sistemin geçici klasöründe `skill-yonetici/`; iş bitince silinir.
- **Dışarıya giden:** skills.sh'ye arama sorgusu (telemetri kapalı), GitHub API'ye kimliksiz depo bilgisi istekleri, onayladığın kaynaktan https ile indirme. Kimlik bilgisi, dosya içeriği ya da konuşma gönderilmez.
- **Oturum raporu:** Claude Code'un yerel oturum kayıtlarını okur; yalnızca skill adlarını ve sayıları gösterir.

## Bilinen sınırlar

- Cowork, bulut oturumları ve claude.ai sohbeti `~/.claude/skills`'i okumaz; oradaki skill'ler claude.ai'den yönetilir.
- Plugin ile gelen skill'ler tek tek kapatılamaz; plugin'in tamamı `/plugin` ile kapatılır.
- Proje ayarının aynı skill için global ayarı ezdiği varsayılıyor; Claude Code bunu `skillOverrides` için belgelemiyor. skill-yonetici böyle bir karışımda seni uyarır.
- Commit, push ya da PR yapmaz. "Ekiple" kurulan skill'in dosyalarını hazırlar; commit'i sen yaparsın.
- Şirket cihazındaysan, dışarıdan skill kurmadan önce şirketinin kurallarına bak.

## Katkı

Geliştirme notları ve kurallar [AGENTS.md](AGENTS.md)'de; Claude Code bu depoda çalışırken onları [CLAUDE.md](CLAUDE.md) üzerinden okur. Değişiklik geçmişi [CHANGELOG.md](CHANGELOG.md)'de.

## Lisans

[MIT](LICENSE)
