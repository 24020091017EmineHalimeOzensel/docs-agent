class ParcaDeposu:
    def __init__(self):
        self._stok: dict[str, int] = {}

    def ekle(self, kod: str, adet: int) -> None:
        if adet < 1:
            raise ValueError("adet en az 1 olmalı")
        self._stok[kod] = self._stok.get(kod, 0) + adet

    def ayir(self, kod: str, adet: int) -> None:
        if self._stok.get(kod, 0) < adet:
            raise ValueError(f"{kod} stokta yok")
        self._stok[kod] -= adet

    def bakiye(self, kod: str) -> int:
        return self._stok.get(kod, 0)
