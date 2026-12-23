# skill-yonetici: ajanlar için notlar

Bu depo, Claude Code skill'lerini bulan, inceleyen, kuran ve yöneten `skill-yonetici` plugin'ini taşır. Depo aynı zamanda kendi plugin marketplace'idir. Kullanıcıya yönelik anlatım [README.md](README.md)'de.

## Yapı

- `.claude-plugin/marketplace.json`: marketplace tanımı. `name` (`skill-yonetici`) kurulum komutundaki `@skill-yonetici` kısmıdır; değiştirirsen README'deki bütün komutları güncelle.
- `plugins/skill-yonetici/`: kullanıcının makinesine kopyalanan plugin. Bu klasörün dışındaki hiçbir dosya kullanıcıya gitmez; skill'in ihtiyaç duyduğu her şey burada durur.
  - `.claude-plugin/plugin.json`: plugin manifesti. **`version` buradadır** ve kullanıcılara güncelleme ancak bu değer değişince ulaşır.
  - `skills/skill-yonetici/SKILL.md`: Claude'un talimatları. Komut adı `/skill-yonetici:skill-yonetici`.
  - `skills/skill-yonetici/rehber/`: akışa göre okunan ayrıntılı talimatlar (`kur`, `yonet`, `kapsam`, `guvenlik`, `oturum`).
  - `skills/skill-yonetici/scripts/`: Python script'leri. `envanter.py`, `ara.py`, `populer.py`, `getir.py`, `islem.py`, `oturum.py` komut satırından çalışır; `ortak.py` ortak yardımcıları taşır.
- `tests/`: `unittest` testleri. Plugin klasörünün dışındadır, kullanıcıya gitmez.

## Kurallar

- **Dil.** Belgeler, kullanıcıya dönük metinler ve kod tanımlayıcıları Türkçedir; mevcut adlandırmaya uy. Claude Code'un, git'in ve Python'un kendi adları (komutlar, bayraklar, ayar anahtarları) olduğu gibi kalır.
- **Bağımlılık yok.** Script'ler yalnızca Python 3.12+ standart kütüphanesini kullanır. 3.12 alt sınırı `tarfile`'ın güvenli açma filtresi içindir (`ortak.py`). Plugin sistemi Python paketi kurmaz; paket ekleme.
- **Yollar.** SKILL.md'de yollar `${CLAUDE_SKILL_DIR}`, `${CLAUDE_PROJECT_DIR}`, `${CLAUDE_SESSION_ID}` ile verilir; Claude Code bunları SKILL.md yüklenirken yerine koyar. Mutlak ya da kişisel yol yazma. Script'ler birbirini kendi klasörlerinden içe aktarır ve `python3 -I` ile çalışır.
- **Çıktı biçimi.** Script'ler JSON yazar: hata `hata`, uyarılar `uyarilar` alanında. Değiştiren komutlar `--kuru` destekler ve `sonuc.dogrulama_tamam` döner. `main`, `o.json_ana(main)` ile çağrılır; beklenmeyen hata da JSON döner. Bu sözleşmeyi değiştirirsen SKILL.md'yi ve ilgili rehberi aynı değişiklikte güncelle.
- **Onay modeli bozulmaz.** Değiştiren her işlem `islem.py` üzerinden, önce `--kuru` sonra onayla gerçek çalıştırma olarak kalır. Onay adımını atlayan, sessizce indiren ya da kuran bir yol ekleme. SKILL.md'deki "Değişmez kurallar" bölümünü zayıflatma.
- **Ön izinler.** SKILL.md'deki `allowed-tools` yalnızca salt okunur script'leri (`envanter.py`, `oturum.py`) ve `rehber/` okumayı kapsar. `islem.py`, `getir.py`, `ara.py` ve `populer.py`'yi ekleme. `envanter.py` ve `oturum.py` izinsiz çalıştığı için bu ikisine başka bir klasördeki veriyi Claude klasörü yerine koyan parametre (ör. `--claude-dir`) ekleme. İzin kuralı tam yolla eşleştiği için komutlar kabuk değişkeniyle değil tam yolla yazılır.
- **Komut adı.** Kullanıcıya gösterilen komut `/skill-yonetici:skill-yonetici`'dir (SKILL.md, `rehber/kur.md`, `islem.py` hatırlatmaları). Plugin ya da skill adını değiştirirsen hepsini, README'yi ve `oturum.py`'deki `KENDI` karşılaştırmasını güncelle.
- **Birlikte güncelle.** Davranış değişirse SKILL.md, ilgili `rehber/` dosyası ve README aynı değişiklikte güncellenir. SKILL.md 500 satırın altında kalır.
- **Sürüm.** Kullanıcıya gidecek her değişiklikte `plugins/skill-yonetici/.claude-plugin/plugin.json` içindeki `version`'ı yükselt (semver) ve [CHANGELOG.md](CHANGELOG.md)'ye kısa bir girdi ekle. `marketplace.json`'a `version` yazma; iki yerde olursa doğrulayıcı uyarır.

## Güvenlik ve gizlilik

- **Dış komutlar.** git'i yalnızca `o.git` ile çağır: proje klasörünün kendi git ayarlarının komut çalıştırmasını engeller. `ag=True` yalnızca indirme ve uzak depoya sorma içindir; proje klasöründe çalışan çağrıda kullanma. Dışarıdan gelen depo ve ref değerlerini `o.depo_dogrula` ve `o.ref_dogrula`'dan geçir. npx'i yalnızca `o.npx_klasoru()` içinde çalıştır; proje klasöründe çalışırsa oradaki `node_modules` kodunu kullanır.
- **Dış sayfalar.** `populer.py` GitHub ve skills.sh sayfalarının HTML'ini çözer. Yapı değişirse ya da sıralama ölçüsü okunamazsa liste değil `hata` dönmeli; testlerdeki örnek sayfaları gerçek yapıyla birlikte güncelle.
- **Yol üreten değerler.** `--ad` yola eklenmeden önce `ad_dogrula`'dan, proje yolu `yer_dogrula` ya da `proje_dogrula`'dan geçer. Silme adımı `kok` alanıyla beklenen üst klasörü taşır.
- Testte ve geliştirmede gerçek skill kurma, kaldırma ya da `~/.claude/settings.json` değiştirme. `islem.py`'yi yalnızca `--kuru` ile ya da geçici bir `CLAUDE_CONFIG_DIR` altında çalıştır.
- `.env*` (şablonlar hariç), anahtar ve sertifika dosyalarını okuma.
- Depo yayımlanmaya hazır kalır:
  - kişisel veri, yerel mutlak yol, kişiye ya da kuruma özel ad, kullanıcının skill, bağlantı ya da eklenti listesi girmez;
  - örneklerde genel adlar kullan (`find-skills`, `anthropics/skills`).
- Commit, push ve PR yalnızca kullanıcı isteyince yapılır.

## Yararlı komutlar

```bash
claude plugin validate ./plugins/skill-yonetici
claude plugin validate .
python3 -m unittest discover -s tests
python3 -m py_compile plugins/skill-yonetici/skills/skill-yonetici/scripts/*.py
python3 -I plugins/skill-yonetici/skills/skill-yonetici/scripts/envanter.py --proje "$PWD" --ozet
```

Yerelde plugin olarak denemek için, bu klasörden:

```bash
claude plugin marketplace add ./
claude plugin install skill-yonetici@skill-yonetici
```

Davranış değiştiren her düzeltmeye test ekle. Testler ağa çıkmaz; ev, Claude ve geçici klasörleri kendileri kurup siler.

`CLAUDE_CONFIG_DIR` ortam değişkeni, script'lerin okuduğu ve yazdığı Claude klasörünü değiştirir; testte gerçek ayarlara dokunmamak için onu geçici bir klasöre ver.
