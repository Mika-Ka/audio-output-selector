# Äänilähdön vaihtaja

Vaihtaa äänilähdön automaattisesti BT-kuulokkeisiin, kun ne kytketään, ja takaisin esimerkiksi HDMI:hin, kun ne sammutetaan. Tehty Ubuntu 26.04:lle (PipeWire/WirePlumber), jossa tämä ei enää tapahdu automaattisesti.

## Kokeile ensin nopeaa korjausta

PipeWire/WirePlumber muistaa käsin valitun oletuslaitteen. Jos HDMI on joskus valittu käsin asetuksista, se voi ohittaa kuulokkeet. Palauta oletukset:

```bash
rm ~/.local/state/wireplumber/default-nodes
systemctl --user restart wireplumber
```

Jos tämä auttaa, ohjelmaa ei tarvita.

## Vaatimukset

- Ubuntu, jossa PipeWire (tai PulseAudio) ja `pactl` (paketti `pulseaudio-utils`)
- Python 3 ja GTK4 PyGObject-sidokset (`python3-gi`, `gir1.2-gtk-4.0`) – löytyvät Ubuntusta yleensä valmiina. Pelkkä `--headless`-tila ei vaadi GTK:ta.

Muita asennettavia riippuvuuksia ei ole.

## Käynnistys

Aja projektin hakemistosta:

```bash
./audio-output-selector              # avaa asetusikkunan
./audio-output-selector --background # käynnistyy taustalle ilman ikkunaa
./audio-output-selector --headless   # ei käyttöliittymää (esim. systemd-palveluna)
./audio-output-selector -v           # tulostaa lisätietoja (lokitus)
./audio-output-selector --help
```

Ohjelma on yksi taustaprosessi. Jos se on jo käynnissä, uusi käynnistys avaa vain olemassa olevan ikkunan.

### Sovellusvalikon pikakuvake

```bash
./install.sh
```

Tämän jälkeen ohjelma löytyy sovellusvalikosta nimellä "Äänilähdön vaihtaja". Poisto: `./install.sh --uninstall`.

### Käynnistys kirjautuessa

Vaihtoehtoja on kaksi. Älä käytä molempia yhtä aikaa.

1. **Ikkunan asetus (suositus):** laita ikkunassa päälle "Käynnistä kirjautuessa taustalle". Ohjelma käynnistyy kirjautuessa ilman ikkunaa, ja ikkunan saa auki käynnistämällä ohjelman uudelleen.
2. **systemd-palvelu (ei käyttöliittymää):**
   ```bash
   ./install.sh --service
   ```
   Palvelun lokit: `journalctl --user -u audio-output-selector -f`. Asetuksia muutetaan tällöin suoraan tiedostosta `~/.config/audio-output-selector/config.json`.

## Ikkunan käyttö

- **Nykyinen äänilähtö** – näyttää, mikä laite on juuri nyt oletuksena.
- **Vaihda äänilähtö automaattisesti** – päälle/pois-kytkin. Kun kytkin laitetaan päälle, prioriteettilistan paras laite valitaan heti.
- **Käynnistä kirjautuessa taustalle** – lisää tai poistaa automaattikäynnistyksen.
- **Prioriteettijärjestys** – ylin laite on ensisijainen. Kullakin rivillä näkyy, onko laite *käytössä*, *kytkettynä* vai *ei kytkettynä*.
  - Nuolipainikkeilla siirrät laitetta ylös tai alas, miinuspainikkeella poistat sen listalta.
  - Alapuolen valikosta ja napista **Lisää listalle** lisäät laitteen. Valinnassa on myös "Bluetooth-laitteet (kaikki)", joka vastaa mitä tahansa BT-kuuloketta.
- **Käytä prioriteettia nyt** – valitsee listan parhaan saatavilla olevan laitteen heti, vaikka olisit valinnut toisen käsin.
- **Lopeta ohjelma** (otsikkopalkissa) – sulkee ohjelman kokonaan. Ikkunan sulkeminen vain piilottaa ikkunan, ja ohjelma jää taustalle.

Tray-ikonia ei ole, koska GNOME vaatisi sitä varten erillisen laajennuksen.

## Miten vaihto toimii

Ohjelma kuuntelee `pactl subscribe` -komennolla äänilaitteiden lisäyksiä ja poistoja.

- **Käynnistyessä** valitaan prioriteetiltaan paras saatavilla oleva laite.
- **Uusi laite ilmestyy:** jos se on prioriteettilistalla nykyistä oletuslaitetta ylempänä, siirrytään siihen.
- **Käytössä ollut laite katoaa** (esim. kuulokkeet sammutetaan): palataan parhaaseen jäljellä olevaan laitteeseen, esim. HDMI:hin.
- **Soivat äänet** siirretään uuteen laitteeseen (`pactl move-sink-input`).
- **Käsin tehtyä valintaa ei muuteta**, ellei laitejoukko muutu.
- **Unesta herätessä** tilanne tarkistetaan hetken kuluttua, kun BT-laite on ehtinyt yhdistyä.

Ensimmäisellä käynnistyksellä nykyinen oletuslaite (esim. HDMI) lisätään prioriteettilistalle varalaitteeksi. Jos kuulokkeet ovat tällöin jo oletuksena, lisää varalaite ikkunasta itse.

## Asetukset

Tallennetaan tiedostoon `~/.config/audio-output-selector/config.json`:

```json
{
  "enabled": true,
  "priority": [
    "bluez_output.",
    "alsa_output.pci-0000_01_00.1.hdmi-stereo"
  ]
}
```

- `enabled` – automaattinen vaihto päällä (`true`) tai pois (`false`).
- `priority` – laitteet prioriteettijärjestyksessä, ylin ensin. Nimi, joka päättyy pisteeseen (esim. `bluez_output.`), vastaa kaikkia laitteita, joiden nimi alkaa sillä. Muut nimet vastaavat vain täsmälleen samannimistä laitetta.

Laitteiden nimet näet komennolla `pactl list short sinks`. Muutokset tiedostoon tulevat voimaan ohjelman uudelleenkäynnistyksen jälkeen.

## Vianetsintä

- **Vaihto ei tapahdu:** tarkista, että kytkin "Vaihda äänilähtö automaattisesti" on päällä ja että kuulokkeet ovat listalla (tai "Bluetooth-laitteet (kaikki)" on lisätty). Aja `./audio-output-selector -v` ja katso lokista, näkyykö vaihtoja.
- **Kuulokkeet eivät näy laitteina:** varmista, että kuulokkeet käyttävät A2DP-profiilia (`pactl list short sinks` näyttää `bluez_output.`-alkuisen laitteen).
- **Ääni vaihtuu mutta jokin sovellus jää vanhaan laitteeseen:** paina "Käytä prioriteettia nyt". Jotkin sovellukset voivat muistaa oman laitevalintansa.
- **`pactl-komentoa ei löydy`:** asenna `pulseaudio-utils`.

## Kehitys

Testit (ei vaadi äänipalvelua):

```bash
python3 -m unittest discover -s tests -t .
```

Rakenne:

- `audio_output_selector/core.py` – pactl-kääre, asetukset ja vaihtologiikka (ei GTK-riippuvuutta)
- `audio_output_selector/gui.py` – GTK4-käyttöliittymä
- `audio_output_selector/__main__.py` – komentorivi
- `data/` – pikakuvakkeen ja systemd-palvelun mallit, joita `install.sh` käyttää
- `tests/` – yksikkötestit
- `PLAN.md` – alkuperäinen suunnitelma
