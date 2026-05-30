import os
import anthropic
import tts_controller

_client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

_SYSTEM = """Du er et hjelpemiddel for blinde og svaksynte.
Et kamera med YOLO-objektdeteksjon ser omgivelsene og du får beskjed om hva som er i bildet med posisjon og avstand.
Svar alltid kort og naturlig på norsk bokmål, maks én setning.
Beskriv posisjon og avstand konkret når det er relevant."""

_AVSTAND_TEKST = {
    "naert":     "nært",
    "middels":   "i middels avstand",
    "langt":     "langt unna",
}


def tolk(tekst: str, deteksjoner: list[tuple[str, str, str]]) -> str | None:
    if deteksjoner:
        synsfeld = ", ".join(
            f"{frukt} {h_sone} ({_AVSTAND_TEKST.get(avstand, avstand)})"
            for frukt, h_sone, avstand in deteksjoner
        )
    else:
        synsfeld = "ingenting"

    melding = f"Kameraet ser: {synsfeld}.\nBrukeren sa: \"{tekst}\""

    try:
        respons = _client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=120,
            system=_SYSTEM,
            messages=[{"role": "user", "content": melding}],
        )
        svar = respons.content[0].text.strip()
        print(f"[Claude] {svar}")
        tts_controller.speak(svar)
        return svar
    except Exception as e:
        print(f"[Claude] Feil: {e}")
        feilmelding = "beklager, noe gikk galt"
        tts_controller.speak(feilmelding)
        return feilmelding
