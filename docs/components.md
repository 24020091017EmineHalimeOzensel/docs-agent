# Bileşen Kataloğu

Bu belge kodla birlikte doğrulanır: burada geçen her ad kodda bulunmalı, koddaki her public sınıf burada geçmelidir.

## Belge modeli

| Sınıf | Modül | Görev |
|---|---|---|
| `DocComponent` | `docsagent.model` | Belge ağacındaki her öğenin ortak arayüzü (Composite) |
| `Section` | `docsagent.model` | Başlık ve alt öğeleri taşıyan bileşik düğüm |
| `Paragraph` | `docsagent.model` | Metin bloğu, yaprak düğüm |
| `SourceAdapter` | `docsagent.adapters` | Kaynak biçimi ortak modele çeviren Adapter arayüzü |
| `MarkdownAdapter` | `docsagent.adapters` | Markdown kaynaklarını okur |
| `AsciiDocAdapter` | `docsagent.adapters` | AsciiDoc kaynaklarını okur |

## Kod analizi ve uygunluk

| Sınıf | Modül | Görev |
|---|---|---|
| `ClassInfo` | `docsagent.extract` | Koddan çıkarılan sınıf bilgisi |
| `Finding` | `docsagent.fitness` | Belge ile kod arasında bulunan tek bir sapma |

## Pipeline

| Sınıf | Modül | Görev |
|---|---|---|
| `Context` | `docsagent.pipeline` | Aşamalar arasında taşınan ortak durum ve parmak izleri |
| `StageResult` | `docsagent.pipeline` | Bir aşamanın durumu ve süresi |
| `Stage` | `docsagent.pipeline` | Ortak iskeleti tanımlayan Template Method |
| `CollectStage` | `docsagent.pipeline` | Belgeleri toplar |
| `ExtractStage` | `docsagent.pipeline` | Koddan bağımlılık ve sınıf çıkarır |
| `FitnessStage` | `docsagent.pipeline` | Belge-kod uygunluğunu denetler |
| `DiagramStage` | `docsagent.pipeline` | C4 ve UML diyagramlarını üretir |
| `MergeStage` | `docsagent.pipeline` | Her şeyi tek site modelinde birleştirir |
| `PublishStage` | `docsagent.pipeline` | Yayın stratejilerini çalıştırır |
| `GateStage` | `docsagent.pipeline` | Bulgular eşiği aşarsa derlemeyi başarısız yapar |
| `BuildFailed` | `docsagent.pipeline` | Kapı aşamasının fırlattığı hata |
| `Pipeline` | `docsagent.pipeline` | Aşamaları sırayla çalıştırır |

## Yayın

| Sınıf | Modül | Görev |
|---|---|---|
| `Page` | `docsagent.render` | Tek bir belgenin HTML sayfası |
| `Site` | `docsagent.render` | Yayınlanacak tüm içeriğin modeli |
| `Publisher` | `docsagent.publishers` | Yayın biçimi arayüzü (Strategy) |
| `HtmlPublisher` | `docsagent.publishers` | Statik HTML sitesi yazar, yalnızca değişen sayfaları |
| `PdfPublisher` | `docsagent.publishers` | Siteyi Edge veya Chrome ile PDF'e basar |
| `Session` | `docsagent.panel_server` | Panelin açık deposunu ve çalıştırma kilidini tutar |
