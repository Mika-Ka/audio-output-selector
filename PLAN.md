# BT-kuulokkeiden automaattinen äänilähdön vaihto (Ubuntu 26.04)

## Ongelma

- Ubuntu 24.04: äänilähtö vaihtui automaattisesti BT-kuulokkeisiin, kun ne kytkettiin, ja takaisin HDMI:hin, kun ne sammutettiin.
- Ubuntu 26.04: vaihto ei enää tapahdu automaattisesti.

## Kokeile ensin nopeaa korjausta

Äänipalvelu PipeWire/WirePlumber muistaa käsin valitun oletuslaitteen. Jos HDMI on joskus valittu käsin asetuksista, se todennäköisesti ohittaa kuulokkeet. Palauta oletukset:

```bash
rm ~/.local/state/wireplumber/default-nodes
systemctl --user restart wireplumber
```

Jos tämä auttaa, ohjelmaa ei tarvita.

## Suunnitelma GUI-ohjelmalle

1. **Teknologia:** Python ja GTK4 (PyGObject), jotka löytyvät Ubuntusta valmiina. Äänilaitteita ohjataan `pactl`-komennolla.
2. **Tapahtumien kuuntelu:** Taustasäie ajaa `pactl subscribe` -komentoa ja reagoi, kun äänilaite (sink) lisätään tai poistetaan.
3. **Vaihtologiikka:**
   - Kun uuden laitteen nimi alkaa `bluez_output.`, aja `pactl set-default-sink <nimi>`.
   - Kun kuulokkeet katoavat, palaa valittuun varalaitteeseen (HDMI).
   - Siirrä tarvittaessa soivat äänet uuteen laitteeseen komennolla `pactl move-sink-input`.
4. **Käyttöliittymä:**
   - Päälle/pois-kytkin automaattiselle vaihdolle.
   - Laitteiden prioriteettilista (BT ensin, HDMI varalla).
   - Tieto nykyisestä äänilähdöstä.
   - Asetukset tallennetaan JSON-tiedostoon `~/.config/`-hakemistoon.
5. **Käynnistys:** Ohjelma käynnistyy kirjautuessa (`~/.config/autostart/*.desktop`) taustalle. Ikkuna avataan vain asetuksia varten. Tray-ikoni vaatisi GNOMEssa erillisen laajennuksen, joten se jätetään pois.
6. **Testaus:**
   - Kuulokkeiden kytkentä ja irrotus.
   - Uudelleenyhdistys.
   - Koneen unitila ja herääminen.

## Kevyempi vaihtoehto

Sama logiikka ilman käyttöliittymää pienenä skriptinä, joka ajetaan `systemd --user` -palveluna.
