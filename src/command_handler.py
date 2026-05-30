import os
import anthropic
import tts_controller

_client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

_SYSTEM = """Du er et hjelpemiddel for blinde og svaksynte.
Et kamera med YOLO-objektdeteksjon ser omgivelsene og du får beskjed om hva som er i bildet.
Svar alltid kort og naturlig på norsk bokmål, maks én setning.
Hvis brukeren spør hva du ser, beskriv det som er i bildet.
Hvis ingenting er i bildet, si at du ikke ser noe."""

_SONE_TEKST = {
    "venstre": "til venstre",
    "midt":    "i midten",
    "hoyre":   "til høyre",
}


def tolk(tekst: str, deteksjoner: list[tuple[str, str]]) -> None:
    if deteksjoner:
        synsfeld = ", ".join(
            f"{frukt} {_SONE_TEKST.get(sone, sone)}" for frukt, sone in deteksjoner
        )
    else:
        synsfeld = "ingenting"

    melding = f"Kameraet ser: {synsfeld}.\nBrukeren sa: \"{tekst}\""

    try:
        respons = _client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=100,
            system=_SYSTEM,
            messages=[{"role": "user", "content": melding}],
        )
        svar = respons.content[0].text.strip()
        print(f"[Claude] {svar}")
        tts_controller.speak(svar)
    except Exception as e:
        print(f"[Claude] Feil: {e}")
        tts_controller.speak("beklager, noe gikk galt")
