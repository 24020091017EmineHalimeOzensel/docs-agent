class FaturaTaslagi:
    def __init__(self, emir):
        self.emir = emir
        self.kalemler: list[tuple[str, int]] = []

    def kalem(self, ad: str, tutar: int) -> None:
        if tutar < 0:
            raise ValueError("tutar negatif olamaz")
        self.kalemler.append((ad, tutar))

    def toplam(self) -> int:
        return sum(t for _, t in self.kalemler)
