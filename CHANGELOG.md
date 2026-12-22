# Değişiklik geçmişi

Sürümler [semver](https://semver.org/lang/tr/) ile numaralanır. Sürüm `plugins/skill-yonetici/.claude-plugin/plugin.json` içindedir.

## 0.1.0 (22.12.2026)

- İlk paylaşılan sürüm: skill-yonetici, Claude Code plugin'i ve marketplace'i olarak paketlendi.
- Komut adı `/skill-yonetici:skill-yonetici` oldu; skill ve script'lerdeki göndermeler buna göre güncellendi.
- Oturum raporu, plugin adıyla çağrılan skill-yonetici'yi de kendi sayımından düşüyor.
- Kişiye ve kuruma özel örnekler ve göndermeler temizlendi.
- Salt okunur iki script (`envanter.py`, `oturum.py`) ve rehberler izin sormadan çalışır; indiren ve değiştiren script'ler sormaya devam eder.
- Eski Python'da çıkan hata mesajı kurulum yolunu söylüyor.
