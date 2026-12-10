# Dashboard na Nest Hubu bez zapnutého počítače

Dřív to fungovalo takhle: počítač doma spouštěl hlídač `watch.py`, ten přes cizí Cast aplikaci **DashCast**
poslal stránku na Hub a každou minutu kontroloval, jestli tam pořád je. Hub totiž castovanou stránku
po zhruba 10 minutách zavře, takže bez PC dashboard vydržel jen chvíli.

Nově má dashboard **vlastní Cast aplikaci** (`receiver.html`). Ta na Hubu zůstane sama, takže počítač
nepotřebuješ. Spustíš ji jednou z telefonu a pak telefon klidně vypneš.

## Jak to funguje

```
 telefon (Chrome)                     GitHub Pages                         Nest Hub
 spustit.html  ── „spusť App ID“ ──▶  receiver.html  ◀── Hub si stáhne ──  běží naše Cast aplikace
               ── token, walk ─────────────────────────────────────────▶   a v ní index.html (dashboard)
```

1. **Hosting.** Stránky už leží na GitHub Pages (`https://pykej85.github.io/nest-dashboard/`). Hub si je stahuje
   z internetu, počítač k tomu není potřeba.
2. **Cast aplikace (receiver).** V Google Cast Developer Console si zaregistruješ vlastní aplikaci, která ukazuje na
   `receiver.html`. Dostaneš její **App ID** (8 znaků). Hub ji umí spustit stejně jako YouTube nebo Spotify.
3. **Aby ji Hub nezavřel**, dělá `receiver.html` dvě věci:
   - zapne `disableIdleTimeout`, takže Cast framework aplikaci nezavře, ani když se telefon odpojí,
   - každých 9 minut nahraje do skrytého přehrávače malý obrázek. Hub pak aplikaci nebere jako nečinnou
     a nevrátí se na hodiny ani fotky. Stejný trik používá Home Assistant Cast.
4. **Dashboard** (`index.html`) běží uvnitř beze změny, v rámečku přes celou obrazovku. Jednou denně ve 4 ráno
   se načte znovu, takže se tvoje úpravy na Hub dostanou samy.
5. **Spouštěč** (`spustit.html`) otevřeš v telefonu: ťukneš, vybereš Hub, hotovo. Při tom Hubu předá token a nastavení.
   Token je uložený jen v telefonu a na Hubu, do repozitáře se nikdy nedostane.

**Co pořád nejde bez nějakého zařízení doma:** Hub si aplikaci neumí spustit sám. Pokud ji ukončíš
(„Hey Google, stop“, pustíš hudbu nebo YouTube) nebo se Hub restartuje (výpadek proudu, aktualizace), je potřeba
ji znovu spustit jedním ťuknutím v telefonu. Kdo chce i tohle úplně automaticky, potřebuje doma malé zařízení,
které je pořád zapnuté: starý Android telefon (krok 5) nebo Raspberry Pi (krok 6). Cloud to nezvládne: Cast funguje jen v rámci domácí Wi-Fi.

## 1. Zaregistruj Cast aplikaci (jednorázově, 5 USD)
1. Otevři **https://cast.google.com/publish** a přihlas se svým Google účtem.
2. Zaplať jednorázový registrační poplatek **5 USD** (Google ho vybírá za vývojářský účet a nevrací ho).
3. **Add new application** → **Custom Receiver**.
   - Name: `Nest dashboard`
   - Receiver Application URL: `https://pykej85.github.io/nest-dashboard/receiver.html?walk=5`
     (sem můžeš rovnou přidat i `&token=TVŮJ_TOKEN`. Tahle adresa je vidět jen v konzoli, ne veřejně.
     Pak bude token na Hubu, i když aplikaci spustí Raspberry Pi.)
4. Ulož a opiš si **App ID** (např. `1A2B3C4D`).

## 2. Zaregistruj svůj Hub jako testovací zařízení
Aplikace, kterou nezveřejníš, běží jen na zařízeních zapsaných v konzoli. Zveřejňovat ji nemusíš.
1. Sériové číslo Hubu najdeš v aplikaci Google Home: Hub → ozubené kolo → **Informace o zařízení**
   (případně na štítku zespodu Hubu).
2. V konzoli **Add new Device** → sériové číslo + popis (`Obývák`).
3. Počkej asi **15 minut**, než bude stav **Ready for Testing**.
4. **Odpoj Hub ze zásuvky a znovu zapoj.** Bez restartu aplikaci nepustí.

## 3. Spusť dashboard z telefonu
1. V **Chrome na Androidu** (na stejné Wi-Fi jako Hub) otevři
   `https://pykej85.github.io/nest-dashboard/spustit.html?app=TVOJE_APP_ID`
2. V **Nastavení** vlož Golemio token, nech `walk=5` a dej **Uložit**. Pamatuje si to.
3. Ťukni na **Spustit na Hubu** a vyber Hub. Dashboard naskočí a zůstane tam.
4. Tip: v Chrome přes ⋮ → **Přidat na plochu**. Pak máš na telefonu ikonu, kterou dashboard spustíš jedním ťuknutím.

Na iPhonu tohle nepůjde, protože Safari ani Chrome na iOS neumí Cast z webové stránky.
Funguje to ale v Chrome na jakémkoli PC (stačí jednou ťuknout a PC pak klidně vypnout).

## 4. Noc
Bez dalšího nastavení aplikace běží nonstop a od 23 do 6 je obrazovka černá (ztlumení řeší `index.html`, parametry `dim` a `off`).
Pokud chceš, aby Hub v noci přešel na své hodiny a zhasl podle vlastního nastavení, přidej do Nastavení `quit=23`.
Ve 23 h se aplikace sama ukončí. **Ráno ji ale musíš znovu spustit z telefonu** (nebo to udělá telefon s hlídačem, krok 5).

## 5. Automatika podle rozvrhu na starém Android telefonu (Galaxy J3)
Telefon, na kterém už běží most pro 3D model domu, je pořád zapnutý a na Wi-Fi, takže může dělat hlídače místo PC.
Hlídač (`watch.py`) v Termuxu každou minutu zkontroluje Hub:
- **v čase z rozvrhu** a Hub nic nedělá → pustí dashboard (hudbu nebo YouTube nechá doběhnout),
- **mimo rozvrh** → dashboard vypne a Hub se vrátí na své hodiny nebo zhasne.

Rozvrh se zapisuje třeba takhle: `po-pa 6:00-8:30 15:00-22:00; so-ne 7:30-22:00`. Jde i přes půlnoc (`pá 22:00-1:00`).
Hub se oslovuje přímo IP adresou (`--host`), protože hledání zařízení v síti na Androidu nefunguje spolehlivě.

Instalace v Termuxu (jednorázově, jde i přes ADB z PC):
```bash
pkg install -y python termux-api
SKIP_CYTHON=1 pip install pychromecast
mkdir -p ~/nest-dashboard ~/.termux/boot
# z repozitáře zkopíruj do ~/nest-dashboard: watch.py a android/nastaveni.sh, a do ~/.termux/boot: android/nest-dashboard-boot.sh
echo "TVŮJ_GOLEMIO_TOKEN" > ~/nest-dashboard/golemio-token.txt
chmod +x ~/.termux/boot/nest-dashboard-boot.sh
cd ~/nest-dashboard && . ./nastaveni.sh && python watch.py --host "$HUB_IP" --active "$ROZVRH" --once   # test
```
Pak telefon restartuj, nebo spusť `~/.termux/boot/nest-dashboard-boot.sh &`. Rozvrh, IP Hubu a App ID se mění v `~/nest-dashboard/nastaveni.sh`.
Funguje to hned i bez registrace Cast aplikace (přes DashCast). Po registraci stačí do `nastaveni.sh` doplnit App ID.

### Záložka HDO (nízký tarif)
Hlídač na telefonu si každou minutu, když posílá dashboard, vezme z mostu pro 3D model (`http://127.0.0.1:8765/api/plan`)
časy nízkého tarifu a přidá je do adresy dashboardu (`hdo`, `hdod`, `hdos`). Dashboard pak sám počítá, jestli teď platí
NT nebo VT, kdy se tarif změní, a kreslí pruhy na 6 dní dopředu (svátky jako neděle, stejně jako most).
Záložka **HDO** se v rotaci sama neukazuje. Na liště je u ní jen „NT“ nebo „VT“, a po klepnutí na ni zůstane 2 minuty.
Časy se mění v modelu domu v záložce ⚡ Tarif. Na Hub se dostanou při příštím poslání dashboardu.

## 6. Volitelně: úplná automatika přes Raspberry Pi
Pokud chceš, aby se dashboard vracel sám i po hudbě, YouTube nebo restartu Hubu, stačí malé zařízení, které je pořád
zapnuté, například Raspberry Pi Zero 2 W (asi 500 Kč, spotřeba kolem 1 W). Běží na něm stejný `watch.py` jako dřív na PC,
jen místo DashCastu spouští naši aplikaci.

```bash
sudo apt install -y python3-venv git
git clone https://github.com/Pykej85/nest-dashboard.git ~/nest-dashboard
cd ~/nest-dashboard
python3 -m venv venv && venv/bin/pip install pychromecast
echo "TVŮJ_GOLEMIO_TOKEN" > golemio-token.txt      # zůstane jen na Pi
venv/bin/python watch.py --app-id TVOJE_APP_ID --once    # test: dashboard by měl naskočit
```
Trvalé spuštění jako služba (v souboru přepiš `XXXXXXXX` na App ID):
```bash
sudo cp pi/nest-dashboard.service /etc/systemd/system/
sudo nano /etc/systemd/system/nest-dashboard.service
sudo systemctl enable --now nest-dashboard
journalctl -u nest-dashboard -f        # sledování
```
Totéž funguje na Windows PC: `pythonw watch.py --app-id TVOJE_APP_ID`. S vlastní aplikací stačí, aby hlídač
zasáhl jen občas (po hudbě nebo restartu), takže už není potřeba DashCast každou minutu znovu posílat.

## Soubory
| Soubor | Co dělá |
|---|---|
| `index.html` | samotný dashboard (beze změny) |
| `receiver.html` | vlastní Cast aplikace, drží dashboard na Hubu |
| `keepalive.png` | malý obrázek pro keep-alive (9minutový trik) |
| `spustit.html` | spouštěč pro telefon |
| `watch.py` | hlídač (PC, telefon nebo Raspberry Pi), nově s `--app-id`, `--active` (rozvrh) a `--host` |
| `pi/nest-dashboard.service` | služba pro Raspberry Pi |
| `android/nest-dashboard-boot.sh` | automatické spuštění hlídače na telefonu (Termux:Boot) |
| `android/nastaveni.sh` | IP Hubu, rozvrh a App ID pro telefon |

## Když něco nejde
- **Spouštěč píše „Cast tu nejde“:** otevři stránku v Chrome, ne v Samsung Internetu ani Safari.
- **Hub se v seznamu neukáže:** telefon musí být na stejné Wi-Fi jako Hub.
- **Spustí se, ale hned spadne nebo píše chybu:** Hub ještě není „Ready for Testing“, nebo jsi ho po registraci nerestartoval (krok 2).
- **Dashboard ukazuje ukázková data:** chybí token. Vlož ho ve spouštěči do Nastavení a dej „Obnovit dashboard“.
- **Po ~10 minutách Hub stejně skočí na hodiny:** dej vědět. Keep-alive trik funguje u Home Assistantu, ale na tvém Hubu
  ho ještě nikdo nevyzkoušel. Ověří se to až na skutečném zařízení.
