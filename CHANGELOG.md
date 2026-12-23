# Değişiklik geçmişi

Sürümler [semver](https://semver.org/lang/tr/) ile numaralanır. Sürüm `plugins/skill-yonetici/.claude-plugin/plugin.json` içindedir.

## 0.2.0 (23.12.2026)

- Popüler ve öne çıkan skill'ler: gün, hafta ya da ayda en çok yıldız alan depolar (GitHub trend), son haftada ya da toplamda en çok kurulanlar ve yeni yükselenler (skills.sh). Yeni script: `populer.py`.
- Arama artık GitHub depolarına da doğrudan bakıyor (`ara.py --github`) ve her aday GitHub linkiyle geliyor.
- Ayrıntılı istekler koşullara ayrılıyor, adaylar her koşula göre işaretleniyor. Arama belli bir yayıncıyla sınırlanabiliyor.
- "Sormadan hiçbir şey indirmez" sözü "sormadan skill indirmez" olarak düzeltildi: arama sırasında npm aracı ve aday SKILL.md dosyaları geçici olarak iniyor.
- README yeniden yazıldı: önce ne yaptığı, sonra yöntemi.
- Güvenlik: `.git` klasörüyle birlikte gelen (ör. zip'ten çıkan) kötü niyetli bir proje, skill açılınca git üzerinden komut çalıştırabiliyordu; 0.1.0'daki koruma bu yolu kapatmıyordu. Projede çalışan git artık ağa çıkmıyor ve eksik dosya indirmiyor.
- Güvenlik: depo açıklamaları ve arama sonuçları da "veri" sayılıyor, içlerindeki talimatlar uygulanmıyor; `temizle` başkasının koyduğu symlink'i izlemiyor; projenin git ayarı, symlink kontrolünü yanıltamıyor; script durdurulunca indirme de duruyor.
- Klasör adı `skills` olan skill artık kaldırılabiliyor ve taşınabiliyor. Klasör adı ile skill adı farklıysa kapatma doğru skill'e yazılıyor. `.claude/skills` klasörü proje dışına symlink olan projelerde "bu projede kapat" çalışıyor.
- `disable-model-invocation: true` satırının yanındaki ya da altındaki yorum, ayarın yanlış okunmasına yol açmıyor.

## 0.1.0 (22.12.2026)

- İlk paylaşılan sürüm: skill-yonetici, Claude Code plugin'i ve marketplace'i olarak paketlendi.
- Komut adı `/skill-yonetici:skill-yonetici` oldu; skill ve script'lerdeki göndermeler buna göre güncellendi.
- Oturum raporu, plugin adıyla çağrılan skill-yonetici'yi de kendi sayımından düşüyor.
- Kişiye ve kuruma özel örnekler ve göndermeler temizlendi.
- Salt okunur iki script (`envanter.py`, `oturum.py`) ve rehberler izin sormadan çalışır; indiren ve değiştiren script'ler sormaya devam eder.
- Eski Python'da çıkan hata mesajı kurulum yolunu söylüyor.
- Güvenlik: projedeki git ayarları, kayıttaki depo adresi ve projedeki `node_modules` komut çalıştıramıyor; skill adı skills klasörünün dışını gösteremiyor; geçici klasör kullanıcıya özel; arşivler sınırlı açılıyor; yalnızca https adresleri kabul ediliyor.
- Yedekler: silmeden önce geri açılıp kaynakla karşılaştırılıyor; güncelleme yedeği açılış ayarını da taşıyor; ada göre geri getirme doğru yerin en yeni yedeğini seçiyor.
- Yanlış proje yolu artık hata veriyor; taşıma, geçerli açılış ayarını koruyor; adında `[` olan klasörlerde git dışında tutma çalışıyor.
- İnceleme: farklı yazılmış ya da okunamayan ön bilgi alanları ve çok uzun satırlar bildiriliyor; kesilen farklar dosya adıyla yazılıyor.
- Oturum raporu "son N gün"ü her kullanımın kendi zamanına göre sayıyor; güncelleme kontrolü her skill için günde bir yapılıyor.
- `--claude-dir` parametresi kaldırıldı; testte `CLAUDE_CONFIG_DIR` kullanılır. `tests/` klasörü eklendi.
