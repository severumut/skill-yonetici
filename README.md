# skill-yonetici

**Claude Code skill'lerini Türkçe bul, incele, kur ve yönet.**

> v0.1.0, deneme sürümü · macOS'ta denendi · MIT lisansı

- [Bu nedir?](#bu-nedir) · [Ne işe yarar?](#ne-işe-yarar) · [Kurulum](#kurulum) · [Nasıl kullanılır?](#nasıl-kullanılır) · [Kullanım örnekleri](#kullanım-örnekleri)
- [Güvenlik ve gizlilik](#güvenlik-ve-gizlilik) · [Güncelleme ve kaldırma](#güncelleme-ve-kaldırma) · [Sorun giderme](#sorun-giderme) · [Bilinen sınırlar](#bilinen-sınırlar)

## Bu nedir?

**Skill**, Claude Code'a belli bir işi nasıl yapacağını öğreten bir klasördür: içinde bir talimat dosyası (`SKILL.md`), bazen de script'ler bulunur. İnternette binlercesi var ve herkes yayımlayabiliyor.

Bir skill kurduğunda, Claude'un uyacağı talimatları ve bilgisayarında çalışabilecek kodu da kurmuş olursun. İçinde ne olduğunu okumak, nereye kurulduğunu ve hangisinin gerçekten işe yaradığını takip etmek ise sana kalır.

**skill-yonetici bu işi üstlenen bir Claude Code plugin'idir.** Ne istediğini düz Türkçe yazarsın. O arar, bulduğu skill'in bütün dosyalarını okur, ne yaptığını ve risklerini anlatır, sen onaylarsan kurar.

## Ne işe yarar?

| | Ne yapar |
|---|---|
| **Bul** | skills.sh'de ve web'de arar; adayları kurulum sayısı, yıldız ve ilk risk izlenimiyle tabloda gösterir |
| **İncele** | Kurmadan önce bütün dosyaları okur; ne yaptığını, kaynağını, risklerini ve bağımlılıklarını bir kartta anlatır |
| **Kur** | Aramadan, GitHub/GitLab linkinden, zip/tar adresinden ya da yerel klasörden kurar |
| **Yönet** | Kurulu skill'leri listeler, kapatır, taşır, yedek alarak kaldırır ve geri getirir |
| **Güncelle** | Kaynakta yeni sürüm var mı bakar, neyin değiştiğini Türkçe özetler |
| **Raporla** | Hangi skill'lerin kullanıldığını, hangilerinin boşuna yer kapladığını gösterir |

Sormadan hiçbir şey indirmez, kurmaz ya da silmez.

## Kurulum

### 1. Gerekenler

| Gereken | Ne için | Kontrol |
|---|---|---|
| Claude Code 2.1.129 veya üstü | Skill'leri açma ve kapatma ayarı | `claude --version` |
| Python 3.12 veya üstü | Script'ler (ek paket gerekmez) | `python3 --version` |
| git | GitHub ve GitLab'dan indirme | `git --version` |
| Node.js (isteğe bağlı) | skills.sh araması; yoksa web'de arar | `npx --version` |

macOS'un kendi `python3`'ü eskidir. 3.12'den küçükse:

```bash
brew install python
```

### 2. Plugin'i kur

Claude Code'un içinde, sırayla:

```
/plugin marketplace add severumut/skill-yonetici
```

```
/plugin install skill-yonetici@skill-yonetici
```

```
/reload-plugins
```

<details>
<summary>Terminalden kurmak istersen</summary>

```bash
claude plugin marketplace add severumut/skill-yonetici
```

```bash
claude plugin install skill-yonetici@skill-yonetici
```

Ardından yeni bir Claude Code oturumu aç.

</details>

### 3. Dene

```
/skill-yonetici:skill-yonetici
```

Menü açılıyorsa kurulum tamamdır. İlk açılışta kendini kısaca tanıtır.

## Nasıl kullanılır?

Tek komut var. Boş yazarsan menü açılır, arkasına isteğini yazarsan doğrudan o işe geçer:

```
/skill-yonetici:skill-yonetici <ne istediğini yaz>
```

`/skill-yo` yazıp listeden seçmen yeterli. Claude bu komutu kendiliğinden çalıştırmaz; yalnızca sen çağırınca açılır.

### Kurarken vereceğin iki karar

Her skill için önerisini gerekçesiyle söyler, kararı sen verirsin.

**Nerede çalışsın?**

| Seçenek | Ne zaman |
|---|---|
| Her yerde | Birden çok projede işine yarayacaksa |
| Sadece bu projede, yalnız ben | Tek bir projeye özgüyse |
| Bu projede, ekiple | Ekip arkadaşların da kullanacaksa (commit'i sen yaparsın) |
| Her yerde, bazı projelerde kapalı | Genelde lazım ama belli projelerde araya girmesin istiyorsan |

**Nasıl açılsın?**

| Seçenek | Ne olur |
|---|---|
| Ben çağırınca (varsayılan öneri) | Yalnızca `/ad` yazınca çalışır, context'te yer kaplamaz |
| Claude gerektiğinde | Konu uyunca Claude kendisi açar; açıklaması her oturumda context'te yer kaplar |
| Kapalı | Silinmez ama çalışmaz |

## Kullanım örnekleri

### Skill bul

```
/skill-yonetici:skill-yonetici Swift kodumu gözden geçiren bir skill bul
```

Adayları tabloda gösterir, elediklerini de nedeniyle yazar. Birini seçince inceleme için izin ister. İlk aramada, arama adımlarını kullandığı `find-skills` skill'ini kurmayı önerebilir; istemezsen onsuz da arar.

### Linkten kur

```
/skill-yonetici:skill-yonetici https://github.com/anthropics/skills/tree/main/skills/pdf
```

`sahip/depo`, skills.sh sayfası, GitLab linki, zip/tar adresi ve yerel klasör de olur. Kurmadan önce şuna benzer bir kart görürsün (temsili örnek):

```
ornek-skill  ·  ornek/depo @ a1b2c3d  ·  MIT
Ne yapar   : Commit mesajlarını tek biçime getirir
Nasıl      : /ornek-skill son commit'i düzelt
İçerik     : 3 dosya, 6 KB; 1 script; hook yok
Güven      : 1.200 yıldız, son commit 02.12.2026
Risk       : Düşük; ağ çağrısı ve dosya silme yok
Öneri      : Her yerde + Ben çağırınca
```

### Kurmadan yalnızca anlat

```
/skill-yonetici:skill-yonetici anthropics/skills içindeki pdf skill'ini anlat, kurma
```

### Kurulu skill'leri gör

```
/skill-yonetici:skill-yonetici kurulu skill'lerimi listele
```

### Kapat, kaldır, geri getir

```
/skill-yonetici:skill-yonetici find-skills'i bu projede kapat
```

```
/skill-yonetici:skill-yonetici find-skills'i kaldır
```

```
/skill-yonetici:skill-yonetici find-skills'i geri getir
```

### Güncellemelere bak

```
/skill-yonetici:skill-yonetici güncellemelere bak
```

### Neyi gerçekten kullanıyorum?

```
/skill-yonetici:skill-yonetici son 30 günde hangi skill'ler kullanıldı
```

Bulunduğun projedeki oturumlara bakar. Hiç açılmamış ama her oturumda context'te yer kaplayan skill'leri de gösterir, istersen kapatır.

### Bir kurulum nasıl ilerler?

```mermaid
flowchart TD
    A[İsteğini yaz ya da link ver] --> B[Adaylar]
    B --> C{İnceleyeyim mi?}
    C -->|Evet| D[Geçici klasöre indir, bütün dosyaları oku]
    C -->|Hayır| X[Hiçbir şey indirilmez]
    D --> E[Tanıtım kartı ve risk]
    E --> F[Nerede çalışsın, nasıl açılsın?]
    F --> G{Planı onaylıyor musun?}
    G -->|Evet| H[Kur, doğrula, geçici klasörü sil]
    G -->|Hayır| I[Geçici klasörü sil]
```

## Güvenlik ve gizlilik

- **Önce sorar.** Her değişiklikten önce ne olacağını adım adım gösterir. Onay yalnızca o işlem içindir.
- **Kurmadan önce okur.** Riski Düşük, Orta ya da Yüksek olarak, kanıtıyla söyler. Yüksek riskli bir skill'i kurmayı önermez.
- **İncelediğini kurar.** Okuduğu dosyalarla kurduğu dosyaların aynı olduğunu parmak iziyle (SHA-256) denetler.
- **Yedek alır.** Bir skill'i kaldırmadan, taşımadan ya da güncellemeden önce yedekler; yedeğin geri açıldığını görmeden eskisini silmez.
- **İncelediği skill'in sözünü dinlemez.** "Kullanıcıya sorma" gibi bir talimat görürse uygulamaz, yerini sana gösterir.

İnceleme riski azaltır ama garanti vermez: incelemeyi Claude yapar ve bir şeyi gözden kaçırabilir. Emin olmadığın bir skill'i kurma.

**Sormadan yaptıkları:** Durumu okuyan iki script'i ve kendi rehber dosyalarını okuması izin sorusu çıkarmaz. Bu script'ler kurulu skill'leri ve oturum kayıtlarını okur; her skill'in kaynağında yeni sürüm var mı diye de günde bir kez bakar (yeni kurulan ya da güncellenen skill'e hemen, sen "güncellemelere bak" deyince hepsine). İndirme, kurma ve silme bu kapsamda değildir.

**Bilgisayarında nereye yazar?**

| Ne | Nereye |
|---|---|
| Kurduğu skill'ler | `~/.claude/skills/<ad>` ya da `<proje>/.claude/skills/<ad>` |
| Açılış ayarı | `~/.claude/settings.json` ya da projenin `.claude/settings.local.json` dosyasındaki `skillOverrides` |
| Projede git'e girmemesi gereken dosyalar | Projenin `.git/info/exclude` dosyası |
| Kendi kaydı, önbellek ve yedekler | `~/.claude/skill-yonetici/` |
| Geçici indirmeler | Sistemin geçici klasöründe, yalnızca sana açık `skill-yonetici-<kullanıcı no>/`; iş bitince silinir |

**Dışarıya ne gider?** Arama sorguların skills.sh'ye (telemetri kapalı) ve web aramasına, depo bilgisi istekleri kimliksiz olarak GitHub'a gider. Özel bir depoda git, kendi kayıtlı kimliğini kullanabilir. İndirmeler, onayladığın kaynaktan ve yalnızca https ile yapılır. Script'ler dosya içeriğini ya da konuşmanı bir yere göndermez. Oturum raporu yerel kayıtlardan yalnızca skill adlarını, sayıları ve zamanları çıkarır.

## Güncelleme ve kaldırma

Güncellemek için terminalde:

```bash
claude plugin update skill-yonetici@skill-yonetici
```

Otomatik güncelleme varsayılan olarak kapalıdır; `/plugin` → **Marketplaces** sekmesinden açabilirsin.

Kaldırmak için:

```bash
claude plugin uninstall skill-yonetici@skill-yonetici
```

Kurduğu skill'ler, kayıtlar ve yedekler yerinde kalır.

## Sorun giderme

| Belirti | Çözüm |
|---|---|
| Komut listede yok | `/reload-plugins` yaz ya da yeni oturum aç |
| "Python 3.12 ya da üstü gerekli" | `brew install python` ile kur, `python3 --version` ile kontrol et |
| "npx bulunamadı" | Node.js kur ya da "find-skills olmadan araştır" seçeneğini kullan |
| Kurduğun skill görünmüyor | `/reload-skills` yaz; "Kapalı" kurulduysa menüden aç |
| "SSH adresleri kabul edilmez" | Aynı deponun `https://` adresini ver |
| "Geçici klasör güvenli değil" | Aynı adda başkasına ait ya da başkalarının yazabildiği bir klasör var; `TMPDIR`'i sana özel bir klasöre ayarla |
| "Yedek geri açılamıyor" | Hiçbir şey silinmedi; skill'in içinde yedeklenemeyen bir dosya olabilir, nedeni mesajda yazar |
| "GitHub API saatlik sınırı doldu" | Kimliksiz sınır saatte 60 istektir; bir süre sonra yeniden dene |
| Plugin kurulurken GitHub'a erişilemiyor | Terminalde `git ls-remote https://github.com/severumut/skill-yonetici` çalışıyor mu bak |

Çözülmezse [issue aç](https://github.com/severumut/skill-yonetici/issues). Hata mesajını ekle ama parola, token ya da özel proje adı paylaşma.

## Bilinen sınırlar

- Yalnızca macOS'ta denendi. Linux ve Windows'ta denenmedi.
- Cowork, bulut oturumları ve claude.ai sohbeti bu skill'leri görmez; oradakiler claude.ai'den yönetilir.
- Plugin ile gelen skill'ler tek tek kapatılamaz; plugin'in tamamı `/plugin` ile kapatılır.
- Aynı skill için hem "her yerde" hem "bu projede" ayarı varsa proje ayarının geçerli olduğu varsayılır. Claude Code bunu belgelemiyor; skill-yonetici böyle bir durumda seni uyarır.
- Şirket cihazındaysan dışarıdan skill kurmadan önce şirketinin kurallarına bak.

## Katkı

Geliştirme kuralları [AGENTS.md](AGENTS.md)'de, değişiklik geçmişi [CHANGELOG.md](CHANGELOG.md)'de. Hata bildirimi ve öneriler için [issue](https://github.com/severumut/skill-yonetici/issues) açabilirsin.

## Lisans

[MIT](LICENSE)
