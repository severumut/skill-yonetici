# Oturum raporu

Yalnızca kullanıcı isteyince çalışır. `$S`, `$P`, `$O` SKILL.md'deki kısaltmalardır.

## Rapor

- Bu oturum: `python3 -I "$S/oturum.py" --oturum "$O" --proje "$P"`
- Son N gün (bu projedeki bütün oturumlar): aynı komuta `--gun N` ekle.
- Kısa tablo gerekiyorsa `--tablo`.

Script, Claude Code'un oturum kaydından (`~/.claude/projects/<proje>/<oturum>.jsonl` ve alt ajan kayıtları) yalnızca skill adlarını, sayıları ve zamanları okur. Konuşma içeriğini sen de gösterme.

## Nasıl sunulur

1. **Kullanılanlar:** ad · kaç kez · kim açtı (sen `/ad` ile, Claude kendisi, alt ajan) · nerede çalışıyor · son kullanım. `skill-yonetici`'nin kendisi de listede çıkar; bu normaldir.
   - `yerlesik-ya-da-bilinmiyor`: Claude Code'un kendi içinde gelen ya da artık kurulu olmayan skill'ler. Bunlar bu skill'le açılıp kapatılamaz.
2. **Hazırda bekleyip kullanılmayanlar:** Claude'un kendiliğinden açabileceği ama bu kapsamda hiç açılmamış skill'ler ve her oturumda context'e yüklenen açıklama uzunlukları (`bekleyen_aciklama_toplami`).
3. **Diğer komutlar:** `/compact`, `/model` gibi skill olmayan komutlar; yalnızca bilgi.
4. `uyarilar` varsa ilet (ör. oturum kimliği bulunamadıysa en son kaydın kullanıldığı).

## Öneriler

Kısa ve somut ol. Örnekler:
- "X bu projede hiç kullanılmadı ama her oturumda ~N karakter yer kaplıyor; bu projede kapatalım mı?"
- "Y'yi hep sen `/Y` ile çağırıyorsun; 'Ben çağırınca'ya alırsak context'te yer kaplamaz."
- "Z'yi Claude sık açıyor; böyle kalması mantıklı."

Kesin sonuç gibi sunma: tek bir oturum az veridir. "Son 30 gün" seçeneğini öner.

## Rapordan aç/kapa

1. Çoklu seçim: hangi skill'ler değişsin.
2. Her biri için: ne olsun (Kapalı · Ben çağırınca · Claude gerektiğinde) ve nerede (bu projede · her yerde).
3. Her biri için `islem.py ayar --ad <ad> --acilis <…> --hedef <proje|global>`, onay protokolüyle. Birden çoksa `--kuru` planlarını tek listede göster, tek onay al, sonra sırayla uygula.
4. Plugin skill'leri bu yolla değişmez: plugin'in tamamını `/plugin` ile kapatmayı öner.

## Sınırlar (kullanıcıya söyle)

- Claude Code'da "yalnızca bu oturum için kapat" ayarı yok. Kapatma bu projeye ya da her yere uygulanır ve istenince geri açılır.
- Değişikliğin aynı oturuma yansıması için `/reload-skills` gerekebilir.
- Bu rapor skill bazında öneri verir ve aç/kapa yapar; veriyi oturum kaydından alır.
