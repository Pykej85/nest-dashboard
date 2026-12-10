# Nastavení hlídače na telefonu. Po změně: restartuj telefon, nebo spusť ~/.termux/boot/nest-dashboard-boot.sh
HUB_IP="192.168.4.113"            # Nest Hub „Kuchyně“ (z watch.log). Ideálně ho zarezervuj v routeru.
WALK="5"
# Kdy má dashboard běžet. Dny: po út st čt pá so ne, rozsahy po-pa / so-ne, časy H:MM-H:MM, víc pravidel oddělit ;
ROZVRH="po-pa 5:30-8:00 17:00-22:00; so-ne 9:00-22:00"
# Po registraci vlastní Cast aplikace (NAVOD-BEZ-PC.md, krok 1–2) sem dej:  APP_ID_ARG="--app-id 1A2B3C4D"
# Bez něj hlídač používá DashCast (funguje hned, jen ho musí každých ~10 min znovu poslat).
APP_ID_ARG=""
# Časy nízkého tarifu (HDO) pro záložku HDO – bere je z mostu pro 3D model na tomhle telefonu. Prázdné = bez záložky.
HDO_URL="http://127.0.0.1:8765/api/plan"
