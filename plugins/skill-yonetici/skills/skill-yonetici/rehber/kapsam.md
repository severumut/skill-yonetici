# Nerede çalışsın, nasıl açılsın?

## Nerede çalışsın? (dosya nerede durur, kimde çalışır)

| Seçenek | `--kapsam` | Dosya | Nerede çalışır | Ne zaman |
|---|---|---|---|---|
| **Her yerde** | `global` | `~/.claude/skills/<ad>` | Bu bilgisayardaki bütün projeler (Code sekmesi, terminal). Cowork ve bulut oturumlarında çalışmaz. | Birden çok projede işe yarayan genel işler |
| **Sadece bu projede (yalnız ben)** | `proje-kisisel` | `<proje>/.claude/skills/<ad>`; `.git/info/exclude` ile git dışında | Yalnızca o proje, yalnızca kullanıcı | Tek bir repoya ya da teknolojiye özgü işler |
| **Bu projede, ekiple** | `proje-ekip` | `<proje>/.claude/skills/<ad>`; git'e girebilir | O projeyi açan herkes | Ekibin ortak kullanacağı kurallar. Commit/PR ayrı adımdır, kullanıcının işidir. |
| **Her yerde, bazı projelerde kapalı** | `global` + `--kapali-proje <klasör>` | Global kopya; kapalı projelerin `.claude/settings.local.json` dosyasında kapatma ayarı | Seçilen projeler dışında her yer | Genelde lazım ama belli projelerde araya girmesin |

## Nasıl açılsın?

Yeni bir şey yaratmaz; kurulu bir skill'in nasıl açılacağını belirler.

| Seçenek | `--acilis` | Ne olur | Context'te yer | Ayar değeri |
|---|---|---|---|---|
| **Ben çağırınca** (varsayılan) | `ben-cagirinca` | Yalnızca `/ad` yazınca çalışır | Kaplamaz | `"user-invocable-only"` |
| **Claude gerektiğinde** | `claude-gerektiginde` | İsteğin konusuna uyunca Claude kendisi açar; `/ad` da çalışır | Açıklaması her oturumda yüklenir (skill başına en çok 1.536 karakter) | `"on"` ya da girdi yok |
| **Kapalı** | `kapali` | Silinmez ama ne menüde ne Claude'un listesinde görünür | Kaplamaz | `"off"` |

**Mekanizma:** `islem.py`, Claude Code'un ayar dosyasına tek satır yazar, ör. `"skillOverrides": {"find-skills": "off"}`.
- Her yer için `~/.claude/settings.json`.
- Tek proje için o projenin `.claude/settings.local.json` dosyası; git'e girmemesi için gerekirse `.git/info/exclude`'a eklenir.
- Skill güncellense de ayar kaybolmaz. Skill dosyalarına dokunulmaz.
- "Ekiple" kurulan skill'in açılış ayarı da kullanıcının kendi `settings.local.json` dosyasına yazılır; ekip arkadaşları skill'in kendi varsayılanını görür. Ekip için ortak ayar gerekiyorsa bunu kullanıcıya söyle (paylaşılan `.claude/settings.json` değişikliği commit'e girer, ayrı karar).

**Doğrulanmamış nokta:** Bir projedeki ayarın, aynı skill için global ayarı ezdiği varsayılıyor (Claude Code'da proje ayarları kullanıcı ayarlarını ezer), ama `skillOverrides` için belgelenmedi. "Her yerde Ben çağırınca" + "bu projede Kapalı" gibi bir karışım kuruluyorsa bunu belirt ve kullanıcıdan o projede `/` menüsünde kontrol etmesini iste. Ezmediği görülürse "Ben çağırınca" ayarı skill dosyasına `disable-model-invocation: true` eklenerek uygulanmalı; bu ayrı bir karar, kullanıcıya sor.

## Öneri yaparken sor

1. Belirli bir projeye ya da teknolojiye mi özgü? → **Sadece bu projede**.
2. Birden çok projede işe yarar mı? → **Her yerde**.
3. Ekip arkadaşları da kullanmalı mı? → **Bu projede, ekiple**.
4. Belli projelerde araya girmesi sorun mu? → **Her yerde, bazı projelerde kapalı**.
5. Claude kendiliğinden açsın mı?
   - Açıklaması geniş, ağır ya da dışarıya iş yapan skill'ler (deploy, mesaj gönderme, veri silme) → **Ben çağırınca**.
   - Her zaman uyulması gereken bir kural ya da stil → **Claude gerektiğinde**.
6. Oturum klasörsüz, geçiciyse (`proje.gecici_oturum`) proje seçeneklerini gösterme ve nedenini söyle: oturum silinince klasörü de silinir. "Her yerde" kurmayı ya da projeyi açıp orada çağırmayı öner.
7. Proje git deposu değilse "ekiple" seçeneğini gösterme; "yalnız ben" için exclude gerekmez.

## Özel durumlar

- **Aynı ad başka yerde de varsa:** kişisel (her yerde) skill proje skill'inin önüne geçer. `islem.py` planındaki uyarıyı ilet; gerekirse diğerini kaldırmayı ya da kapsamı değiştirmeyi öner.
- **Kapsam dışı:** diğer ajanlar (Cursor, Codex vb.); Cowork, bulut oturumları ve claude.ai sohbeti `~/.claude/skills`'i okumaz, oradaki skill'ler claude.ai'den yönetilir.
