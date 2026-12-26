class Durum:
    ACIK = "acik"
    URETIMDE = "uretimde"
    TESLIM = "teslim"
    KAPALI = "kapali"
    SIRA = (ACIK, URETIMDE, TESLIM, KAPALI)

    @staticmethod
    def sonraki(simdi: str) -> str:
        i = Durum.SIRA.index(simdi)
        if i == len(Durum.SIRA) - 1:
            raise ValueError("iş emri zaten kapalı")
        return Durum.SIRA[i + 1]


class IsEmri:
    def __init__(self, no: str, musteri: str, is_tanimi: str):
        self.no = no
        self.musteri = musteri
        self.is_tanimi = is_tanimi
        self.durum = Durum.ACIK
        self.parcalar: list[tuple[str, int]] = []

    def parca(self, kod: str, adet: int) -> None:
        if adet < 1:
            raise ValueError("adet en az 1 olmalı")
        self.parcalar.append((kod, adet))

    def ilerlet(self) -> str:
        self.durum = Durum.sonraki(self.durum)
        return self.durum

    def kapat(self) -> None:
        if self.durum != Durum.TESLIM:
            raise ValueError("teslim edilmeden kapanmaz")
        self.durum = Durum.KAPALI
