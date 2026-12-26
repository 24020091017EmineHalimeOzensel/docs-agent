# Atölye

Marangoz atölyesinde iş emrinin açılışından tahsilata kadar giden kayıt.

## Akış

Bir iş `IsEmri` olarak açılır. `Durum` sıradaki adımı bilir: açık, üretimde, teslim, kapalı. Günün işleri `Planlayici` listesindedir. Tahsilat için `FaturaTaslagi` kalemleri toplar.

Teslim sonrası kayıt `GarantiMasasi` tarafından tutulur: iş emri numarası, teslim tarihi, on iki ay.

## Stok

Kesilen parça iş emrine işlenir. Depo bakiyesi ayrı bir kayıtta durur; bu belge o kaydın sınıf adını vermez.
