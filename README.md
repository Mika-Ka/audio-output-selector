# Äänilähdön vaihtaja

[English](README.en.md)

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

## Asennus .deb-paketista (suositus)

Ubuntulle on valmis asennuspaketti, jonka voi ladata ja asentaa ilman hakemiston kloonausta:

```bash
sudo apt install ./audio-output-selector_1.0.0_all.deb
```

`apt` asentaa tarvittavat riippuvuudet (`python3-gi`, `gir1.2-gtk-4.0`, `pulseaudio-utils`) automaattisesti. Asennuksen jälkeen ohjelma löytyy sovellusvalikosta ja komennolla `audio-output-selector`. Mukana tulee myös systemd-palvelu, joka ei ole oletuksena päällä: `systemctl --user enable --now audio-output-selector`. Poisto: `sudo apt remove audio-output-selector`. Asetukset (`~/.config/audio-output-selector/`) jäävät poistossa paikoilleen.

### Paketin rakentaminen

```bash
./packaging/build-deb.sh
```

Skripti tuottaa tiedoston `dist/audio-output-selector_<versio>_all.deb`. Versio luetaan tiedostosta `audio_output_selector/__init__.py`. Uuden version julkaisu: nosta `__version__`, aja skripti ja liitä `.deb` GitHubin julkaisuun (Releases).

## Käynnistys ilman pakettia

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

Tämän jälkeen ohjelma löytyy sovellusvalikosta nimellä "Äänilähdön vaihtaja" (englanniksi "Audio Output Switcher"). Asennus tallentaa pikakuvakkeen ja ohjelman oman kuvakkeen (kuulokkeet) hakemistoon `~/.local/share`. Poisto: `./install.sh --uninstall`.

**Ikonipalkin kuvake:** ilman asennusta GNOME ei tunnista ikkunaa ja näyttää ikonipalkissa yleisen hammasratasikonin. Aja siksi `./install.sh` kerran ja käynnistä ohjelma uudelleen. Jos kuvake ei vaihdu heti, kirjaudu ulos ja takaisin sisään. Kuvake on tiedostossa `data/icons/hicolor/scalable/apps/fi.mika.AudioOutputSelector.svg`, ja sen voi vaihtaa omaksi (säilytä tiedoston nimi).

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
- **Kieli** – valitse käyttöliittymän kieli: *Automaattinen (järjestelmän kieli)*, *Suomi* tai *English*. Kieli vaihtuu heti ilman uudelleenkäynnistystä, ja valinta tallennetaan.
- **Prioriteettijärjestys** – ylin laite on ensisijainen. Kullakin rivillä näkyy, onko laite *käytössä*, *kytkettynä* vai *ei kytkettynä*.
  - Nuolipainikkeilla siirrät laitetta ylös tai alas, miinuspainikkeella poistat sen listalta.
  - Alapuolen valikosta ja napista **Lisää listalle** lisäät laitteen. Valinnassa on myös "Bluetooth-laitteet (kaikki)", joka vastaa mitä tahansa BT-kuuloketta.
- **Käytä prioriteettia nyt** – valitsee listan parhaan saatavilla olevan laitteen heti, vaikka olisit valinnut toisen käsin.
- **Lopeta ohjelma** (otsikkopalkissa) – sulkee ohjelman kokonaan. Ikkunan sulkeminen vain piilottaa ikkunan, ja ohjelma jää taustalle.

Tray-ikonia ei ole, koska GNOME vaatisi sitä varten erillisen laajennuksen.

## Kieli

Käyttöliittymä on suomeksi ja englanniksi. Oletuksena (`auto`) kieli päätellään järjestelmän kielestä (`LANGUAGE`, `LC_ALL`, `LC_MESSAGES`, `LANG`): suomenkielisellä järjestelmällä käyttöliittymä on suomeksi, muuten englanniksi. Kielen voi vaihtaa ikkunan "Kieli"-valinnasta tai asetustiedoston `language`-kentästä. Se vaikuttaa myös komentorivin `--help`-tekstiin.

Lokiviestit ja virheilmoitukset terminaalissa ovat aina englanniksi.

### Uuden kielen lisääminen

1. Lisää kielikoodi ja kielen oma nimi `LANGUAGES`-sanakirjaan tiedostossa `audio_output_selector/i18n.py`.
2. Kopioi `STRINGS["en"]` uudeksi kielelle samalla koodilla ja käännä tekstit. Älä muuta avaimia tai `{paikkamerkkejä}`.
3. Aja testit. Ne varmistavat, että kaikilla kielillä on samat avaimet ja paikkamerkit.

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
  ],
  "language": "auto"
}
```

- `enabled` – automaattinen vaihto päällä (`true`) tai pois (`false`).
- `language` – käyttöliittymän kieli: `auto` (järjestelmän kieli), `fi` tai `en`. Puuttuva tai virheellinen arvo tarkoittaa `auto`.
- `priority` – laitteet prioriteettijärjestyksessä, ylin ensin. Nimi, joka päättyy pisteeseen (esim. `bluez_output.`), vastaa kaikkia laitteita, joiden nimi alkaa sillä. Muut nimet vastaavat vain täsmälleen samannimistä laitetta.

Laitteiden nimet näet komennolla `pactl list short sinks`. Muutokset tiedostoon tulevat voimaan ohjelman uudelleenkäynnistyksen jälkeen.

## Vianetsintä

- **Vaihto ei tapahdu:** tarkista, että kytkin "Vaihda äänilähtö automaattisesti" on päällä ja että kuulokkeet ovat listalla (tai "Bluetooth-laitteet (kaikki)" on lisätty). Aja `./audio-output-selector -v` ja katso lokista, näkyykö vaihtoja.
- **Kuulokkeet eivät näy laitteina:** varmista, että kuulokkeet käyttävät A2DP-profiilia (`pactl list short sinks` näyttää `bluez_output.`-alkuisen laitteen).
- **Ääni vaihtuu mutta jokin sovellus jää vanhaan laitteeseen:** paina "Käytä prioriteettia nyt". Jotkin sovellukset voivat muistaa oman laitevalintansa.
- **`pactl-komentoa ei löydy` (`pactl not found`):** asenna `pulseaudio-utils`.
- **Kuulokkeiden nimenä näkyy tekninen nimi (`bluez_output.…`):** jotkin kuulokkeet ilmoittavat PipeWirelle nimekseen `(null)`. Ohjelma käyttää silloin laitteen teknistä nimeä. Toiminta ei muutu.

## Kehitys

Testit (ei vaadi äänipalvelua):

```bash
python3 -m unittest discover -s tests -t .
```

Rakenne:

- `audio_output_selector/core.py` – pactl-kääre, asetukset ja vaihtologiikka (ei GTK-riippuvuutta)
- `audio_output_selector/gui.py` – GTK4-käyttöliittymä
- `audio_output_selector/i18n.py` – kielet ja käännökset
- `audio_output_selector/__main__.py` – komentorivi
- `data/` – pikakuvakkeen ja systemd-palvelun mallit sekä kuvake (SVG), joita `install.sh` ja paketti käyttävät
- `packaging/build-deb.sh` – rakentaa `.deb`-paketin
- `tests/` – yksikkötestit

## Lisenssi

Tämä ohjelma on vapaa ohjelmisto: voit levittää ja muokata sitä [GNU General Public License](https://www.gnu.org/licenses/gpl-3.0.html) -lisenssin version 3 ehdoilla (`GPL-3.0-only`). Ohjelmaa jaetaan siinä toivossa, että se on hyödyllinen, mutta ilman mitään takuuta. Lisenssin koko teksti on tiedostossa [LICENSE](LICENSE).

Copyright (C) 2026 Mika Kaukolinna
