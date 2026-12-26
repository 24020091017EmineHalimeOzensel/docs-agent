# Mimari Genel Bakış

Sürekli Dokümantasyon Ajanı, bir yazılım deposunun mimari dokümantasyonunu kaynak kod gibi ele alır: her sürümde otomatik üretir, kodla tutarlılığını doğrular ve yayınlar. Araç tek komutla çalışır ve CI hattında her değişiklikte koşar.

## Bağlam

| Aktör veya sistem | Rolü |
|---|---|
| Geliştirici | Belgeleri ve kodu depoya yazar |
| Git deposu | Markdown, AsciiDoc ve Python kaynaklarını tutar |
| CI hattı | Ajanı her değişiklikte çalıştırır |
| Okuyucu | Yayınlanan HTML sitesini ve PDF'i okur |

## Mimari karar: pipeline

Üretim; toplama, çıkarım, uygunluk denetimi, diyagram üretimi, birleştirme ve yayın aşamalarına ayrılmıştır. Her aşama tek iş yapar, ortak durumu `Context` üzerinden taşır ve bağımsız test edilir. Gerekçe: aşamalar ayrı ölçülebilir, girdisi değişmeyen aşama atlanabilir ve yeni bir aşama eklemek diğerlerini etkilemez.

## Kalite nitelikleri

| Nitelik | Nasıl sağlanıyor |
|---|---|
| Performans | Girdi parmak izi değişmeyen aşama atlanır, her aşamanın süresi ölçülür |
| Doğruluk | Belge ile kod arasındaki sapma derlemeyi durdurur |
| Genişletilebilirlik | Yeni belge biçimi için bir adapter, yeni çıktı biçimi için bir strateji yeterlidir |
| İzlenebilirlik | Her çalıştırma geçmişe, her içerik değişikliği sürümlenmiş siteye yazılır |

## Dağıtım

Ajan CI hattında koşar, siteyi ve PDF'i artifact olarak saklar, ana dalda GitHub Pages üzerinde yayınlar.
