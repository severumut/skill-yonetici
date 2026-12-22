# Değişiklik geçmişi

Sürümler [semver](https://semver.org/lang/tr/) ile numaralanır. Sürüm `plugins/skill-yonetici/.claude-plugin/plugin.json` içindedir.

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
