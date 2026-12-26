class Planlayici:
    def __init__(self):
        self._sira = []

    def ekle(self, emir) -> None:
        self._sira.append(emir)

    def bugun(self) -> list:
        return [e for e in self._sira if e.durum != "kapali"]
