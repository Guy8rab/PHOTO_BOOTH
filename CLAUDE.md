# Photo Booth Project - CLAUDE.md

## Project Overview
תחנת Photo Booth על Raspberry Pi — מבוסס על Adafruit Selfie Bot, מותאם למסך HDMI רגיל ומדפסת WiFi ביתית.
לחיצה על כפתור → ספירה לאחור → צילום → עיבוד → הדפסה אוטומטית.

## Hardware
- **Controller:** Raspberry Pi 3 Model B+
- **OS:** Linux Debian 13 (Trixie)
- **Camera:** Raspberry Pi Camera Module (חיישן OV5647)
- **Button:** כפתור טקטילי 4 פינים — מחובר GPIO 17 ← → 3.3V (PULLDOWN)
- **Display:** מסך PC רגיל via HDMI
- **Printer:** Canon Pixma TS5353 via WiFi

## SSH — חיבור ל-Pi
**חובה להשתמש ב-plink (PuTTY CLI) — לא ssh רגיל מ-Windows:**
```bash
plink -l kiki -pw 1234 192.168.1.150 "הפקודה כאן"
```
- **Host:** 192.168.1.150
- **User:** kiki / **Password:** 1234

## GPIO Button — מחובר ומאומת
- **פין:** GPIO 17 (פין פיזי 11)
- **חיבור:** GPIO 17 → כפתור → 3.3V (פין פיזי 1)
- **מצב:** PULLDOWN — `Button(17, pull_up=False)`
- **לא** לשנות ל-pull_up=True — הכפתור מחובר ל-3.3V ולא GND

## Camera — מחובר ומאומת
- **ספרייה:** `picamera2` (עובד על Debian 13 Trixie — **לא** pygame.camera)
- **חובה** לקרוא `picam2.close()` אחרי `picam2.stop()` אחרת המצלמה נשארת תפוסה
```python
from picamera2 import Picamera2
picam2 = Picamera2()
config = picam2.create_still_configuration(main={"size": (1920, 1080)})
picam2.configure(config)
picam2.start()
picam2.capture_file("photo.jpg")
picam2.stop()
picam2.close()  # חובה!
```

## Printer — מחובר ומאומת
- **Model:** Canon Pixma TS5353
- **IP:** 192.168.1.118 | **MAC:** F8:A2:6D:7D:ED:92
- **CUPS Name:** `Canon_TS5353`
- **`pycups` לא מותקן** — להשתמש תמיד ב-`lp` דרך subprocess:
```python
import subprocess
subprocess.run(['lp', '-d', 'Canon_TS5353', 'path/to/image.jpg'])
```
- להוסיף מחדש אם נדרש:
```bash
sudo lpadmin -p Canon_TS5353 -E -v ipp://192.168.1.118/ipp/print -m everywhere
sudo lpadmin -d Canon_TS5353
```

## קבצי הפרויקט על ה-Pi
```
/home/kiki/photo-booth/
├── SelfieBot.py          ← הקובץ הראשי (מעודכן)
├── CapturedImages/       ← תמונות שצולמו
├── ProcessedImages/      ← תמונות מעובדות לפני הדפסה
├── PrintingTemp/         ← קובץ זמני לפני שליחה למדפסת
├── FaceImages/           ← תמונות placeholder (נוצרו בקוד)
└── Sounds/               ← קבצי WAV placeholder (נוצרו בקוד)
```

## SelfieBot.py — סטטוס עדכני
הקובץ עודכן לחלוטין ונבדק. שינויים מהמקור:
- `picamera2` במקום `pygame.camera` (שלא עובד עם libcamera)
- `Button(17, pull_up=False)` — PULLDOWN
- `subprocess lp` במקום `cups` (pycups לא מותקן)
- `adxl345` עטוף ב-try/except (לא מחובר, לא קורס)
- מסך פשוט עם טקסט "PHOTO BOOTH" במקום אנימציות פנים
- ספירה לאחור 3-2-1 לפני צילום

### הרצה:
```bash
cd /home/kiki/photo-booth && DISPLAY=:0 nohup python3 SelfieBot.py > /tmp/selfiebot.log 2>&1 &
```
### בדיקת לוג:
```bash
cat /tmp/selfiebot.log
```

## עיצוב מסך — בתהליך
יש לייצר תמונת רקע 1920×1080 בסגנון אפקה (ראה DESIGN.md) ולהעלות ל-Pi כ:
`/home/kiki/photo-booth/background.jpg`

לאחר מכן לעדכן ב-SelfieBot.py את `draw_screen()` לטעון את התמונה במקום מילוי צבע.

## Development Guidelines
- **Camera:** `picamera2` בלבד — לא pygame.camera, לא libcamera-still
- **Printing:** `subprocess lp` בלבד — לא pycups
- **Button:** `pull_up=False` תמיד
- **SSH מ-Windows:** `plink` בלבד
