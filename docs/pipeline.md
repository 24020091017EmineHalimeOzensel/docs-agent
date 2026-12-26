# Pipeline Tasarımı

Araç, belgeleri kod gibi ele alan bir **pipeline** mimarisine sahiptir. Her aşama bağımsızdır ve `Stage` şablonunu kullanır.

## Aşamalar

| Aşama | Görev | Çıktı |
|---|---|---|
| `collect` | Markdown ve AsciiDoc dosyalarını okur | belge ağacı |
| `extract` | Koddan bağımlılık ve sınıf bilgisi çıkarır | grafik |
| `fitness` | Belgedeki adı kodda, koddaki public sınıfı belgede arar | bulgu listesi |
| `diagrams` | Bileşen ve sınıf diyagramı üretir | SVG |
| `merge` | Belge, diyagram ve kod bilgisini birleştirir | site modeli |
| `publish` | HTML ve PDF olarak yayınlar | site klasörü |
| `gate` | Eşik aşılırsa çalıştırmayı başarısız sayar | geçti veya durdu |

## Tasarım kalıpları

- **Adapter:** `MarkdownAdapter` ve `AsciiDocAdapter` kaynakları ortak belge modeline çevirir.
- **Composite:** `Section` ve `Paragraph` aynı `DocComponent` arayüzünü kullanır.
- **Template Method:** `Stage.run()` iskeleti sabittir, aşamalar yalnızca `execute()` yazar.
- **Strategy:** `HtmlPublisher` ve `PdfPublisher` aynı `Publisher` arayüzünü uygular.

## Artımlı üretim

Girdi dosyalarının SHA-256 parmak izi saklanır. Yalnızca değişen girdiler yeniden üretilir.

```text
python -m docsagent panel
python -m docsagent run
```

Panel ile komut satırı aynı hattı çalıştırır.
