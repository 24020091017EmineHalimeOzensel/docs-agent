# Sürekli Dokümantasyon Ajanı

Bir deponun mimari belgelerini kaynak kodla birlikte üreten, sapmayı denetleyen ve yayınlayan hat.

```text
pip install -r requirements.txt
python -m docsagent panel
```

Panel hattı çalıştırır. Uygunluk bulguları, değişen belgeler, süre ve yayın aynı ekrandadır. Depo yolu panelden verilir; deponun `docs/` klasöründe Markdown veya AsciiDoc, kaynakta Python bulunur.

Aynı hat komut satırından ve CI üzerinde de koşar:

```text
python -m docsagent run
```

`ornek/atolyem` ikinci depodur. Panelde Atölye'yi açıp hattı çalıştırınca belge ile kod arasındaki sapma listelenir. Programın kendisi o deponun kökünden `python -m atolyem` ile yürür.

Diyagramlar `docs/diyagramlar/` altındadır. Sunum `sunum/index.html` dosyasındadır.
