# Kurulum akışları

`$S`, `$P`, `$O` SKILL.md'deki kısaltmalardır; komutu yazarken yerlerine tam değerlerini koy.

## Hangi arama?

| İstek | Yol |
|---|---|
| Bir iş tarif ediyor ("PR'ları gözden geçiren bir skill bul") | Yol A |
| Koşullu, ayrıntılı bir istek ("Next.js projemde Playwright ile uçtan uca test yazsın, TypeScript olsun") | Yol A + "Ayrıntılı istek" |
| "En popüler", "bu hafta en çok yıldız alan", "yeni çıkan" | Yol D |
| Popülerlik + konu ("bu hafta öne çıkan tasarım skill'leri") | Yol D, `--kelime` ile; az sonuç çıkarsa Yol A |
| Belli bir yayıncı ("yalnızca anthropics'inkiler") | Yol A, `ara.py`'ye `--owner <sahip>` ekle; ya da `getir.py <sahip/depo> --liste` |

### Ayrıntılı istek

1. İsteği koşullara ayır: iş, teknoloji (dil, framework, araç), kısıt (ör. "ağ kullanmasın", "Türkçe çıktı"). Koşulları kullanıcıya tek satırda yaz ve doğrulat.
2. En ayırt edici terimlerle 2-3 farklı sorgu dene (ör. "playwright nextjs", "e2e testing typescript"). Uzun tek sorgu daha az sonuç verir.
3. Kısa listedeki adayların açıklamasını `getir.py --liste` ile oku ve koşullara göre işaretle. Aday tablosuna "Uygunluk" sütunu ekle: karşılanan, karşılanmayan ve açıklamadan anlaşılmayan koşullar. Anlaşılmayanı karşılanmış sayma; kesin cevap inceleme adımında çıkar.
4. Hiçbiri bütün koşulları karşılamıyorsa bunu açıkça söyle, en yakınını eksikleriyle öner.

## Yol A: Skill bul (find-skills + kendi araştırman)

1. **İhtiyacı netleştir.** Ne istendiğini bir cümleyle doğrula; belirsizse en çok iki soru sor (dil ya da araç, ne üretecek). Sorguyu İngilizce, genel teknik terimlerle kur (ör. "pull request review"). Şirket içi proje, müşteri ya da kişi adı yazma.
2. **find-skills'in durumu:** `python3 -I "$S/islem.py" onay-kontrol --ad find-skills`
   - `onayli`: `~/.claude/skills/find-skills/SKILL.md`'yi Read ile oku; 3. adımdaki gibi uygula.
   - `degismis`: farkı (`fark.diffler`) Türkçe özetle; `fark.kesildi` true ise `fark.kesilen_dosyalar` ve `fark.gosterilmeyen_dosyalar`'daki her dosyayı kurulu klasörden Read ile tam oku. `fark.yeni_risk_kategorileri`'ni söyle, "Yeni talimatları uygulayayım mı?" diye sor. Evet → onay protokolüyle `islem.py onayla --ad find-skills`. Hayır → onaylı kopyayı kullan: `~/.claude/skill-yonetici/onayli/find-skills/SKILL.md`.
   - `onay-yok` ya da `kurulu-degil`: find-skills'i kurmayı öner (aşağıdaki "find-skills kurulumu"). İstemezse 3. adımı yine uygula, yalnızca dosyayı okumadan: `populer.py` ve `ara.py` find-skills'e ihtiyaç duymaz, eşik olarak aşağıda parantez içinde yazanları kullan. İz satırında `find-skills <…>` yerine "find-skills kullanılmadı" yaz.
3. **find-skills'in adımlarını uygula, kurulum adımı hariç.** Dosyadaki adımları sırayla izle. Bugünkü sürümde bunlar:
   - İhtiyacı netleştirme (1. adımda yaptın).
   - Popülerlik listesi: `python3 -I "$S/populer.py" kurulum --sirala toplam --kelime <konu>`; konuyla ilgili olanları not et. `hata` dönerse `https://skills.sh/` sayfasını web-fetch ile oku.
   - Arama: `python3 -I "$S/ara.py" "<sorgu>"`. Bu, find-skills'teki `npx skills find` adımıdır; telemetri kapalı ve sürüm sabittir. Gerekirse 2-3 farklı sorgu dene. `uyarilar` doluysa (bağlantı sayısı sonuç sayısını tutmuyor ya da tanınmayan satır var) kullanıcıya söyle. `hata` dönerse (ör. npx yok) 4. adımla devam et ve skills.sh'ye bakılamadığını söyle.
   - Kalite kontrolü: dosyada yazan eşikleri uygula (bugünkü sürümde 1.000+ kurulum, güvenilir kaynak, 100+ GitHub yıldızı). Sıra:
     - `kaynak_turu` `github` değilse (alan adı, yani well-known kaynak) ele: "GitHub dışı kaynak: yıldız kontrolü yapılamaz, skill-yonetici buradan indiremez".
     - Kurulum eşiğinin altındakileri ele.
     - Konuya uygunluk: arama çıktısında açıklama yoktur, önce ada göre karar ver. `eslesme: kismi` olanlar sorgunun yalnızca bir kısmına uyar; bunu belirt. Başka bir skill'in kopyası ya da çevirisi olduğu adından ya da deposundan anlaşılanları "kopya ya da çeviri" diye ele.
     - Kalanları resmi kaynaklar (`vercel-labs`, `anthropics`, `microsoft`) önce, sonra kurulum sayısına göre sırala. İlk 5 farklı depo için `python3 -I "$S/getir.py" <sahip/depo> --bilgi` çalıştır (yıldız, son push, arşiv; GitHub'ın kimliksiz sınırı saatte 60 istek). 100'den az yıldızlı ya da arşivlenmiş depoları ele. Yüksek kurulum sayısı tek başına güven göstergesi değildir.
     - "Ne yapar" için kısa listedeki depolarda `python3 -I "$S/getir.py" <sahip/depo> --liste` çalıştır; yalnızca SKILL.md başlıklarını okur, açıklamayı oradan al. Okuyamadıklarına "ada göre" yaz.
   - Adayları sunma (5. adım).
   - Dosya "`npx skills add … -g -y` ile kur" diyorsa **uygulama**. Onun yerine aşağıdaki "Ortak adımlar" gelir; bunu iz satırında belirt. "Bulunamazsa `npx skills init`" önerisini de uygulama; yerine aşağıdaki "Hiçbir şey bulunamazsa" bölümü gelir.
4. **Kendi araştırman (find-skills ile aynı anda), her aramada yap:** GitHub araması `python3 -I "$S/ara.py" "<sorgu>" --github` (kısa sorgu, 2-3 kelime; kimliksiz sınır dakikada 10 arama, her çağrı 3 arama yapar). `hata` dönerse bir dakika sonra bir kez daha dene; yine olmazsa WebSearch'te `site:github.com` ile ara ve GitHub aramasının yapılamadığını söyle. 100'den az yıldızlı, arşivlenmiş ve fork depoları ele; kalan ilk 5'in içinde konuya uyan bir skill olduğunu `getir.py <depo> --liste` ile gör, yoksa ele. skills.sh'de kurulumu olmayan depo bu yüzden elenmez, kurulum sütununa "skills.sh aramasında çıkmadı" yaz (arama yapılamadıysa "bakılamadı"). Ayrıca WebSearch; resmi depo için `python3 -I "$S/getir.py" anthropics/skills --liste`; topluluk listeleri. Bu sonuçları find-skills'inkilerden ayrı işaretle.
5. **Sonucu göster:**
   - **Aday tablosu** (en çok 8 satır): Ad · Ne yapar (Türkçe, tek cümle) · Kaynak (skills.sh / GitHub / web; birden çoksa hepsi) · Link · Kurulum · Yıldız ("kontrol edilmedi" olabilir) · İlk risk izlenimi.
   - **Link:** her satırda GitHub deposuna ya da skill'in depodaki klasörüne tıklanabilir link ver (`ara.py`'nin `github` alanı); skills.sh sayfası varsa yanına ikinci link olarak ekle. Yalnızca skills.sh linki verme. Görmediğin klasör yolunu tahmin etme, depo linkini ver.
   - **Elenenler:** `ara.py`'nin döndürdüğü her sonuç ya aday tablosunda ya da burada olmalı; 8 satıra sığmayan uygun adaylar da "tabloya sığmadı" grubunda. Nedene göre grupla, her grupta `kaynak@skill` adlarını virgülle yaz (ör. "1.000'den az kurulum (49): a, b, …"). GitHub aramasından elenenlerin yalnızca nedenini ve sayısını yaz. skills.sh için aday + elenen sayısı her sorgunun `sonuc_sayisi` toplamını vermeli; tutmuyorsa söyle. `taninmayan_satirlar` boş değilse onu da belirt.
   - **İz satırı:** `find-skills <onaylı parmak izinin ilk 12 karakteri> · uygulanan adımlar: netleştirme, skills.sh, npx skills find, kalite kontrolü, sunum · kurulum adımı skill-yonetici'ninkiyle değiştirildi · komut: <komut> · ham sonuç: N · aday: A · elenen: E`
6. Kullanıcı bir aday seçince "Ortak adımlar".

## Yol B: Elimdeki linkten kur

Kabul edilenler: GitHub deposu ya da `/tree/`, `/blob/`, raw linki; `sahip/depo` ya da `sahip/depo@skill`; skills.sh sayfası; GitLab linki; zip/tar adresi; SKILL.md adresi; yerel klasör ya da arşiv. Yalnızca https: `git@…` ve `ssh://` adresleri reddedilir, aynı deponun https adresini iste. Arşiv adresi `.zip`, `.tar.gz`, `.tgz` ya da `.tar` ile bitmeli.

1. GitHub ise `python3 -I "$S/getir.py" <kaynak> --bilgi`: yıldız, son push, lisans, arşivlenmiş mi, fork mu.
2. `python3 -I "$S/getir.py" <kaynak> --liste`. Kaynak zip/tar adresiyse önce sor: listelemek için arşivin tamamı geçici olarak iner. Birden çok skill varsa adları ve tek satırlık açıklamalarıyla sor (soru kartında en çok 4 seçenek; fazlaysa numaralı liste). Gizli klasörde duranları (`gizli_klasorde`) ve aynı adla tekrarlananları belirt.
3. "Ortak adımlar". İndirirken listedeki `kaynak.commit`'i `--ref` olarak ver; böylece incelenen ile kurulan aynı commit olur.

## Yol C: find-skills olmadan araştır

skills.sh araması (`ara.py "<sorgu>"`), GitHub araması (`ara.py "<sorgu>" --github`), WebSearch, resmi depo (`getir.py anthropics/skills --liste`) ve topluluk listeleriyle 3-5 aday bul. Her biri için artı/eksi, bakım durumu (son commit), yıldız. GitHub linkli tablo ve gerekçeli öneri, ardından "Ortak adımlar".

## Yol D: Popüler ve öne çıkanlar

`python3 -I "$S/populer.py" …` yalnızca herkese açık listeleri okur. Hangi ölçü olduğunu isteğe göre seç; belirsizse ikisini de göster:

| İstek | Komut |
|---|---|
| Bugün, bu hafta ya da bu ay en çok yıldız alanlar | `yildiz --donem <gun\|hafta\|ay>` |
| Son hafta en çok kurulanlar | `kurulum --sirala hafta` |
| Tüm zamanların en çok kurulanları | `kurulum --sirala toplam` |
| Yeni çıkıp yükselenler (son 8 hafta) | `kurulum --sirala yeni` |
| Yalnızca resmi kaynaklar | `kurulum … --resmi` |

1. Konu verildiyse `--kelime "<İngilizce terim>"` ekle; birden çok kelimede hepsi geçmeli. `kurulum` listesinde açıklama yoktur, yalnızca ada göre süzülür: boş dönerse daha genel tek kelime dene. `uyarilar` ve `kapsam`ı ilet: listeler bütün skill'leri değil, o sayfalara girenleri gösterir. "Bütün GitHub'da en çok" gibi kesin konuşma.
2. Yıldız depoya verilir, skill'e değil. `skill_depolari`'ndaki ilk 5 depo için `getir.py <depo> --liste` ile içinde gerçekten SKILL.md olduğunu ve hangi skill'lerin bulunduğunu gör; olmayanı ele. `diger_depolar`'da skill deposu olabilecek bir ad görürsen aynı yolla bak.
3. Tablo (en çok 10 satır): Ad ya da depo · Ne yapar (Türkçe, tek cümle) · Dönemde kazandığı yıldız ya da kurulum · Toplam · GitHub linki · Not. Rakamların kaynağını (GitHub trend / skills.sh) ve dönemini yaz.
4. Popüler olmak güvenli ya da işe yarar demek değildir; bunu bir cümleyle söyle. Kullanıcı birini seçerse "Ortak adımlar".
5. `hata` dönerse nedenini söyle, aynı sayfayı web-fetch ile oku ya da Yol C'ye geç. Rakam uydurma.

## Ortak adımlar (her yolda aynı)

1. **İnceleme izni** (soru kartı): "<ad>'ı geçici bir klasöre indirip okuyayım mı? Hiçbir şey kurulmaz." Kaynağı ve biliniyorsa boyutunu söyle.
2. **İndir:** `python3 -I "$S/getir.py" <kaynak> [--skill <ad> | --yol <alt/yol>] [--ref <commit>]`. `reddedildi` olanların nedenini söyle. `secim_gerekli` dönerse hangisini istediğini sor.
3. **İncele:** `skills[].dosyalar`'daki her dosyayı Read ile oku; `kesildi` true ise klasörü listeleyip kalanları da oku. İkili dosyaları açma, varlığını risk olarak yaz. `risk` alanı mekanik bir taramadır: yanlış alarm verebilir, bir şeyi kaçırabilir; okumanın yerine geçmez. `rehber/guvenlik.md`'deki listeyi uygula ve risk düzeyine kendin karar ver.
4. **Tanıtım kartı:** `guvenlik.md`'deki şablon.
5. **Nerede çalışsın, nasıl açılsın:** `rehber/kapsam.md`'ye göre öner, gerekçeyi bir cümleyle söyle, iki soru kartı göster. "Her yerde, bazı projelerde kapalı" seçilirse hangi projeler olduğunu sor (bu proje ve/veya kullanıcının verdiği klasörler).
6. **Onay protokolü:** `python3 -I "$S/islem.py" kur --kaynak-klasor <skills[].klasor> --kapsam <global|proje-kisisel|proje-ekip> --acilis <ben-cagirinca|claude-gerektiginde|kapali> [--kapali-proje <klasör>]… --neden "<kısa neden>" --proje "$P" --kuru`, planı göster, onay al, gerçeği çalıştır.
7. **Doğrula ve topla:** `dogrulama_tamam` true olmalı. Geçici indirmeyi `islem.py temizle --klasor <gecici_klasor>` ile sil.
8. **Kapanış:** "Kullanım: `/<ad> …`" ve "Kaldırmak için: `/skill-yonetici:skill-yonetici <ad>'ı kaldır`".

Kullanıcı vazgeçerse ya da yüksek risk yüzünden kurulmazsa da geçici klasörü sil.

## find-skills kurulumu

- Kaynak `vercel-labs/skills`, skill `find-skills`. Ortak adımları izle; öneri sabittir: **Her yerde + Kapalı**. Böylece yalnızca skill-yonetici kullanır: `/find-skills` çalışmaz, Claude kendiliğinden açmaz.
- Kurduktan sonra onay protokolüyle `python3 -I "$S/islem.py" onayla --ad find-skills`. Bu, onaylanan sürümün parmak izini ve kopyasını saklar. Dosya sonradan değişirse yeni talimatlar uygulanmadan önce fark gösterilip sorulur.

## Hiçbir şey bulunamazsa

Nerelere baktığını ve neden uygun aday çıkmadığını söyle. Kullanıcıda zaten olan `skill-creator` ile kendi skill'ini yazmayı öner. Yazdığı skill'i Yol B ile (yerel klasör) aynı sorularla kurarsın.

## Bağımlılıklar

Skill bir Python/Node paketi, API anahtarı ya da MCP sunucusu istiyorsa kartta yaz; kendin kurma.
