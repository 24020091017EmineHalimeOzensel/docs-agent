# Diyagramlar

Hattın aktörleri, bir çalıştırma senaryosu, üretim akışı ve sınıf ilişkileri.

## Kullanım durumu

<img src="diyagramlar/kullanim.svg" alt="Kullanım durumu diyagramı">

Geliştirici belgeyi depoya yazar. CI `Pipeline` ile hattı çalıştırır. Okuyucu yayınlanan siteyi okur.

## Sıra

<img src="diyagramlar/sira.svg" alt="Sıra diyagramı">

Belge değişince hat `FitnessStage` ile sapmayı arar. Yayın kapıdan önce üretilir. Eşik aşılırsa `GateStage` çalıştırmayı başarısız bitirir.

## Akış

<img src="diyagramlar/akis.svg" alt="Akış diyagramı">

`Stage` girdi değişmediyse aşamayı atlar. Diyagram ve yayın bu kurala bakar; toplama, çıkarım ve uygunluk her seferinde çalışır.

## Sınıf

<img src="diyagramlar/sinif.svg" alt="Sınıf diyagramı">

Kaynak biçimleri `SourceAdapter`, belge ağacı `DocComponent`, aşama iskeleti `Stage`, çıktı biçimleri `Publisher` üzerinden ayrılır. Ayrıntılı sınıf ve bileşen diyagramı koddan da üretilir.
