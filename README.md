# skill-yonetici

**Claude Code'a skill bulan, kurmadan önce içini okuyup sana anlatan ve kurduklarını yöneten bir plugin.**

Ne istediğini düz Türkçe yazarsın. skill-yonetici uygun skill'leri arar, seçtiğinin bütün dosyalarını okur, ne yaptığını ve risklerini anlatır, onaylarsan kurar. Sonrasında kapatır, taşır, günceller, kaldırır ve geri getirir. Hepsi tek komutla.

> v0.2.0, deneme sürümü · macOS'ta denendi · MIT lisansı

[Ne yapar?](#ne-yapar) · [`npx skills`'ten farkı](#npx-skillsten-farkı-ne) · [Kurulum](#kurulum) · [Kullanım](#kullanım) · [Nasıl çalışır?](#nasıl-çalışır) · [Güvenlik ve gizlilik](#güvenlik-ve-gizlilik) · [Güncelleme ve kaldırma](#güncelleme-ve-kaldırma) · [Sorun giderme](#sorun-giderme) · [Bilinen sınırlar](#bilinen-sınırlar)

## Ne yapar?

| | Sen istersin | O yapar |
|---|---|---|
| **Bul** | "PR'ları gözden geçiren bir skill bul" | skills.sh'de, GitHub'da ve web'de arar, adayları GitHub linkleriyle tabloda karşılaştırır, elediklerini nedeniyle yazar |
| **Keşfet** | "Bu hafta en çok yıldız alan skill'ler hangileri?" | Haftanın öne çıkanlarını, en çok kurulanları ve yeni yükselenleri listeler |
| **İncele** | "Şu linkteki skill'i anlat, kurma" | Bütün dosyalarını okur; ne yaptığını, kaynağını, risklerini ve ihtiyaçlarını bir kartta özetler |
| **Kur** | Bir GitHub/GitLab linki, zip/tar adresi ya da yerel klasör | İnceler, nerede ve nasıl çalışacağını sorar, planı onaylatır, kurar |
| **Yönet** | "find-skills'i bu projede kapat" | Listeler, kapatır, taşır, yedekleyip kaldırır, geri getirir |
| **Güncelle** | "Güncellemelere bak" | Kaynakta yeni sürüm var mı bakar, neyin değiştiğini Türkçe özetler, seçtiklerini günceller |
| **Raporla** | "Son 30 günde hangi skill'ler kullanıldı?" | Kullanılanları ve hiç açılmadığı halde yer kaplayanları gösterir |

Skill kurmadan önce şuna benzer bir kart görürsün (temsili örnek):

```
ornek-skill  ·  ornek/depo @ a1b2c3d  ·  MIT
Ne yapar   : Commit mesajlarını tek biçime getirir
Nasıl      : /ornek-skill son commit'i düzelt
İçerik     : 3 dosya, 6 KB; 1 script; hook yok
Güven      : 1.200 yıldız, son commit 02.12.2026
Risk       : Düşük; ağ çağrısı ve dosya silme yok
Öneri      : Her yerde + Ben çağırınca
```

### Neden gerekli?

**Skill**, Claude Code'a belli bir işi nasıl yapacağını öğreten bir klasördür: içinde bir talimat dosyası (`SKILL.md`), bazen de script'ler bulunur. Herkes skill yayımlayabilir. Bir skill kurduğunda, Claude'un uyacağı talimatları ve bilgisayarında çalışabilecek kodu da kurmuş olursun.

İçinde ne olduğunu okumak, nereye kurulduğunu hatırlamak ve hangisinin işe yaradığını takip etmek normalde sana kalır. skill-yonetici bu işi üstlenir.

### `npx skills`'ten farkı ne?

[vercel-labs/skills](https://github.com/vercel-labs/skills) (`npx skills`), skill'ler için bir paket yöneticisidir: adını bildiğin skill'i hızlıca kurar. skill-yonetici, **hangisini kuracağına karar vermene ve kurduklarını yönetmene** yardım eder. skills.sh aramasında `npx skills`'i kendisi de kullanır.

**skill-yonetici'nin artıları**

| | skill-yonetici | `npx skills` |
|---|---|---|
| 🔍 **Daha geniş arama** | skills.sh, GitHub ve web'de arar; her adayı GitHub linkiyle verir | Yalnızca skills.sh'de arar |
| 🎯 **İsteğe göre eleme** | İsteğini koşullara ayırır, adayları karşılaştırır, elediklerini nedeniyle yazar | Sonuçları listeler, seçim sana kalır |
| 📈 **Haftanın öne çıkanları** | GitHub'da en çok yıldız alanlar, skills.sh'de en çok kurulanlar ve yeni yükselenler | Yok |
| 📖 **Kurmadan önce içini okuma** | Metin dosyalarının hepsini okur; ne yaptığını ve risklerini Türkçe anlatır | skills.sh'deki hazır denetim sonuçlarını gösterir |
| ✅ **Her kurulumda onay** | Planı gösterir, onaylamadan kurmaz | Claude Code içinde kendi sorularını atlar, yalnızca kritik bulguda durur |
| ↩️ **Geri alma** | Kaldırmadan ve güncellemeden önce yedek alır, geri getirir | Yedek almaz |
| ⏸️ **Silmeden kapatma** | Her yerde ya da tek projede | Yok |
| 📊 **Kullanım raporu** | Hangi skill'ler kullanılmış, hangileri boşuna yer kaplıyor | Yok |

**`npx skills` ne zaman daha uygun?**

- Codex ya da Cursor gibi başka araçlar da kullanıyorsan (70'ten fazla aracı destekler)
- Ekipçe aynı sürüme sabitlenmek ya da CI'da kurmak istiyorsan (kilit dosyası var)
- Ne kuracağını biliyor ve yalnızca hız istiyorsan (skill-yonetici dosyaları okuduğu için daha yavaştır ve token harcar)

<sub>Karşılaştırma, `npx skills`'in 23.12.2026 tarihli kaynak koduna ve belgelerine dayanır.</sub>

## Kurulum

### 1. Gerekenler

| Gereken | Ne için | Kontrol |
|---|---|---|
| Claude Code 2.1.129 veya üstü | Skill'leri açma ve kapatma ayarı | `claude --version` |
| Python 3.12 veya üstü | Script'ler (ek paket gerekmez) | `python3 --version` |
| git | GitHub ve GitLab'dan indirme | `git --version` |
| Node.js (isteğe bağlı) | skills.sh araması; yoksa GitHub ve web'de arar | `npx --version` |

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

## Kullanım

Tek komut var. Boş yazarsan menü açılır, arkasına isteğini yazarsan doğrudan o işe geçer:

```
/skill-yonetici:skill-yonetici <ne istediğini yaz>
```

`/skill-yo` yazıp listeden seçmen yeterli. Claude bu komutu kendiliğinden çalıştırmaz; yalnızca sen çağırınca açılır.

### Örnekler

#### Skill bul

Yapılacak işi söylemen yeterli:

```
/skill-yonetici:skill-yonetici PR'ları gözden geçiren bir skill bul
```

Tam olarak ne istediğini biliyorsan ayrıntı ver. İsteğini koşullara ayırır, adayların hangi koşulu karşılayıp hangisini karşılamadığını gösterir:

```
/skill-yonetici:skill-yonetici Next.js projemde Playwright ile uçtan uca test yazan, TypeScript kullanan bir skill bul
```

Yalnızca güvendiğin bir yayıncıda arayabilirsin:

```
/skill-yonetici:skill-yonetici sadece anthropics'in skill'leri içinde sunum hazırlayan var mı
```

#### Popüler olanları keşfet

Ne aradığını bilmiyorsan öne çıkanlara baktır. Bugün, bu hafta ya da bu ay en çok yıldız alanlar:

```
/skill-yonetici:skill-yonetici bu hafta en çok yıldız alan skill'ler hangileri
```

Son hafta en çok kurulanlar ya da yeni çıkıp hızla yükselenler:

```
/skill-yonetici:skill-yonetici geçen hafta en çok kurulan 10 skill'i göster
```

```
/skill-yonetici:skill-yonetici yeni çıkıp hızla yükselen skill'ler neler
```

Popülerliği konuyla birleştirmek:

```
/skill-yonetici:skill-yonetici bu ay öne çıkan tasarım skill'leri
```

#### İncele ve kur

Linkten kurmak (`sahip/depo`, skills.sh sayfası, GitLab linki, zip/tar adresi ve yerel klasör de olur):

```
/skill-yonetici:skill-yonetici https://github.com/anthropics/skills/tree/main/skills/pdf
```

Kurmadan yalnızca anlattırmak:

```
/skill-yonetici:skill-yonetici anthropics/skills içindeki pdf skill'ini anlat, kurma
```

#### Kurulu olanları yönet

Listelemek:

```
/skill-yonetici:skill-yonetici kurulu skill'lerimi listele
```

Kapatmak, kaldırmak, geri getirmek:

```
/skill-yonetici:skill-yonetici find-skills'i bu projede kapat
```

```
/skill-yonetici:skill-yonetici find-skills'i kaldır
```

```
/skill-yonetici:skill-yonetici find-skills'i geri getir
```

Güncellemelere bakmak:

```
/skill-yonetici:skill-yonetici güncellemelere bak
```

Bulunduğun projede neyi gerçekten kullandığını görmek:

```
/skill-yonetici:skill-yonetici son 30 günde hangi skill'ler kullanıldı
```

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

## Nasıl çalışır?

```mermaid
flowchart TD
    A[İsteğini yaz ya da link ver] --> B[Adayları ara, ele, tabloda göster]
    B --> C{İnceleyeyim mi?}
    C -->|Evet| D[Geçici klasöre indir, bütün dosyaları oku]
    C -->|Hayır| X[Hiçbir şey kurulmaz]
    D --> E[Tanıtım kartı ve risk düzeyi]
    E --> F[Nerede çalışsın, nasıl açılsın?]
    F --> G{Planı onaylıyor musun?}
    G -->|Evet| H[Kur, doğrula, geçici klasörü sil]
    G -->|Hayır| I[Geçici klasörü sil]
```

### 1. Arar ve eler

- Ayrıntılı bir istekte önce koşulları çıkarır (iş, teknoloji, kısıt), birkaç farklı sorgu dener ve adayları her koşula göre işaretler.
- İki koldan arar: `find-skills` skill'inin arama adımları (skills.sh) ve kendi web araştırması. `find-skills` kurulu değilse kurmayı önerir; istemezsen aynı aramaları onsuz yapar.
- Üç yere birden bakar: skills.sh, GitHub depoları ve web. Her adayı GitHub linkiyle verir.
- skills.sh sonuçlarında `find-skills`'in eşiklerini uygular. Bugünkü sürümde bunlar en az 1.000 kurulum ve 100 GitHub yıldızı. Arşivlenmiş depoları, kopyaları ve GitHub dışındaki kaynakları da eler.
- Elediklerini nedenine göre gruplayıp gösterir. Yüksek kurulum sayısını tek başına güven işareti saymaz.
- Popüler listelerde yıldızları GitHub'ın trend sayfalarından, kurulumları skills.sh'den alır. Bunlar bütün skill'leri değil, o listelere girenleri gösterir. Yıldız depoya verildiği için içinde gerçekten skill olup olmadığına da bakar.

### 2. İnceler

Seçtiğin skill'i, izninle geçici bir klasöre indirir. Önce bir script bilinen riskli kalıpları tarar, sonra Claude bütün metin dosyalarını okur. İkili dosyalar açılmaz, risk olarak yazılır. Baktıkları:

- **Script'ler:** ağ çağrısı, dosya silme, parola ve anahtar yerlerine erişim, kendini kalıcı yapma, gizlenmiş kod
- **Yetkiler:** izin sormadan araç kullanma (`allowed-tools`), `hooks`, açılışta komut çalıştırma
- **Talimatlar:** "kullanıcıya sorma" gibi onay atlatan ya da veri isteyen ifadeler
- **Gizli içerik:** görünmez karakterler, HTML yorumuna saklanmış metin, uzun kodlanmış bloklar
- **Dışarıdan çekilenler:** çalışırken internetten kod ya da talimat indirme
- **Kaynak:** yıldız, son commit, lisans, arşiv ve fork durumu, resmi ada benzeyen sahte ad

Symlink içeren, 25 MB'ı ya da 1.000 dosyayı aşan skill'ler baştan reddedilir.

### 3. Risk düzeyi verir

| Düzey | Ne demek | Ne yapar |
|---|---|---|
| **Düşük** | Yalnızca talimat ya da zararsız yerel script | Normal akış |
| **Orta** | Ağ çağrısı, dosya silme, `hooks` gibi meşru olabilen ama dikkat isteyen şeyler | Kanıtıyla listeler, kararı sana bırakır |
| **Yüksek** | Gizli bilgiyi dışarı gönderme, uzaktan kod çalıştırma, onay atlatma, saklanmış talimat | Kurmayı önermez; yine de istersen açık uyarıyla sorar |

### 4. Onaylatır ve kurar

- Önce hiçbir şeye dokunmadan plan çıkarır: hangi dosya nereye gidecek, hangi ayar değişecek. Onaylarsan aynı planı uygular, sonra sonucu denetler.
- İncelediği dosyalarla kurduğu dosyaların aynı olduğunu parmak iziyle (SHA-256) denetler; arada değişen skill kurulmaz.

### 5. Yedekler ve takip eder

- Kaldırma, taşıma ve güncellemeden önce yedek alır. Yedeğin geri açıldığını ve aslıyla aynı olduğunu görmeden eskisini silmez.
- Güncellemede yeni sürümü kurulu olanla karşılaştırır, farkı ve risk değişimini anlatır. Kendiliğinden güncelleme yapmaz.
- Kullanım raporunu Claude Code'un bilgisayarındaki oturum kayıtlarından çıkarır.

## Güvenlik ve gizlilik

**Neyi kod sağlar, neyi Claude?** Parmak izi denetimi, yedek denetimi ve silinecek yolun sınırlanması script'lerin içindedir. Dosyaları okumak, riski değerlendirmek ve sana sormak ise Claude'un uyduğu talimatlardır. Claude bir şeyi gözden kaçırabilir: inceleme riski azaltır, garanti vermez. Emin olmadığın bir skill'i kurma.

**Neyi senden onay almadan yapar?**

- Kurulu skill'leri, açılış ayarlarını ve oturum kayıtlarını okur.
- Kurulu skill'lerin kaynağında yeni sürüm var mı diye her skill için günde bir kez bakar (yeni kurulana hemen, sen "güncellemelere bak" deyince hepsine).
- Kendi kaydını ve önbelleğini tutar.
- Sen arama istediğinde arar. Bunun için `skills` npm aracını çalıştırır (ilk seferde npm indirir) ve kısa listedeki depoların yalnızca `SKILL.md` dosyalarını geçici olarak okuyup siler.

Skill indirme, kurma, kapatma, taşıma, güncelleme ve kaldırma her zaman onayını ister. Bunlara ek olarak Claude Code kendi izin sorularını da gösterebilir.

**İncelediği skill'in sözünü dinler mi?** Hayır. İçinde Claude'a yönelik bir talimat görürse uygulamaz, yerini sana gösterir.

**Bilgisayarında nereye yazar?**

| Ne | Nereye |
|---|---|
| Kurduğu skill'ler | `~/.claude/skills/<ad>` ya da `<proje>/.claude/skills/<ad>` |
| Açılış ayarı | `~/.claude/settings.json` ya da projenin `.claude/settings.local.json` dosyasındaki `skillOverrides` |
| Projede git'e girmemesi gereken dosyalar | Projenin `.git/info/exclude` dosyası |
| Kendi kaydı, önbellek ve yedekler | `~/.claude/skill-yonetici/` |
| Geçici indirmeler | Sistemin geçici klasöründe, yalnızca sana açık `skill-yonetici-<kullanıcı no>/`; iş bitince silinir |

**Dışarıya ne gider?**

- Arama sorguların: skills.sh'ye (telemetri kapalı), GitHub'a (kimliksiz) ve web aramasına. Popüler listelerde yalnızca GitHub ve skills.sh sayfaları açılır, aradığın kelime gönderilmez.
- Depo bilgisi istekleri: GitHub'a, kimliksiz. Özel bir depoda git, kendi kayıtlı kimliğini kullanabilir.
- Script'ler dosya içeriğini ya da konuşmanı bir yere göndermez. İncelenen dosyaları Claude okuduğu için içerikleri, Claude Code'da okunan her dosya gibi kullandığın Claude servisine gider.

İndirmeler yalnızca `https` adreslerinden yapılır.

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
| Popüler liste okunamadı | GitHub ya da skills.sh sayfası değişmiş olabilir; plugin'i güncelle, sürüyorsa issue aç |
| "npx bulunamadı" | Node.js kur. Kurmazsan skills.sh'de aranmaz; GitHub ve web araması yine çalışır |
| Kurduğun skill görünmüyor | `/reload-skills` yaz; "Kapalı" kurulduysa menüden aç |
| "SSH adresleri kabul edilmez" | Aynı deponun `https://` adresini ver |
| "Geçici klasör güvenli değil" | Aynı adda başkasına ait ya da başkalarının yazabildiği bir klasör var; `TMPDIR`'i sana özel bir klasöre ayarla |
| "Yedek geri açılamıyor" | Hiçbir şey silinmedi; skill'in içinde yedeklenemeyen bir dosya olabilir, nedeni mesajda yazar |
| "GitHub arama sınırı doldu" | Kimliksiz sınır dakikada 10 aramadır; bir dakika sonra yeniden dene |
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
