import tts_controller

_KOMMANDOER = ["hva ser du", "skann", "hva er dette", "beskriv"]

_SONE_TEKST = {
    "venstre": "til venstre",
    "midt":    "i midten",
    "hoyre":   "til høyre",
}


def tolk(tekst: str, deteksjoner: list[tuple[str, str]]) -> None:
    tekst = tekst.lower().strip()
    if not any(k in tekst for k in _KOMMANDOER):
        return
    svar = _beskriv(deteksjoner)
    tts_controller.speak(svar)


def _beskriv(deteksjoner: list[tuple[str, str]]) -> str:
    if not deteksjoner:
        return "jeg ser ingenting"
    deler = [f"{frukt} {_SONE_TEKST.get(sone, sone)}" for frukt, sone in deteksjoner]
    return "jeg ser " + " og ".join(deler)
