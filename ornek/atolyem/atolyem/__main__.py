from .fatura import FaturaTaslagi
from .is_emri import IsEmri
from .parca import ParcaDeposu
from .plan import Planlayici


def main() -> None:
    emir = IsEmri("IE-1042", "Kuzey Marangoz", "Mutfak dolabı, 240 cm")
    depo = ParcaDeposu()
    depo.ekle("mentese-35", 20)
    depo.ayir("mentese-35", 8)
    emir.parca("mentese-35", 8)
    emir.ilerlet()
    plan = Planlayici()
    plan.ekle(emir)
    fatura = FaturaTaslagi(emir)
    fatura.kalem("işçilik", 18000)
    print(f"{emir.no}  {emir.durum}  {fatura.toplam()} TL  planda {len(plan.bugun())}")


if __name__ == "__main__":
    main()
