#!/data/data/com.termux/files/usr/bin/sh
# Termux:Boot – po zapnutí telefonu spustí hlídač dashboardu pro Nest Hub.
# Patří do ~/.termux/boot/ (vedle skriptu pro most 3D modelu, navzájem se neovlivňují).
# Nastavení (IP Hubu, rozvrh, App ID) je v ~/nest-dashboard/nastaveni.sh
termux-wake-lock
cd ~/nest-dashboard || exit 1
sleep 20   # počkat na Wi-Fi
. ./nastaveni.sh
while true; do
  python watch.py --host "$HUB_IP" --walk "$WALK" --active "$ROZVRH" ${HDO_URL:+--hdo-url "$HDO_URL"} $APP_ID_ARG
  sleep 30   # kdyby hlídač spadl, za půl minuty naskočí znovu
done
