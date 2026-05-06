#!/usr/bin/env python

import os
import subprocess
from enum import Enum

from datetime import datetime, timezone
from time import sleep

from PIL import Image, ImageEnhance

from gpiozero import Button

import pygame
from pygame.locals import *

from picamera2 import Picamera2

try:
    from adxl345 import ADXL345
    adxl345 = ADXL345()
    imu_available = True
except Exception:
    imu_available = False
    adxl345 = None


##############################################################
#
# Setup
#
###############################################################

pygame.mixer.pre_init(44100, 16, 2, 4096)
pygame.init()

display = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
pygame.display.set_caption("Photo Booth")
pygame.mouse.set_visible(False)

W, H = display.get_size()

font_title  = pygame.font.Font(None, 180)
font_sub    = pygame.font.Font(None, 60)
font_status = pygame.font.Font(None, 80)
font_photo_booth = pygame.font.Font(None, 260)
font_cta_he = pygame.font.Font(None, 60)
font_cta_en = pygame.font.Font(None, 22)
font_logo_name = pygame.font.Font(None, 48)
font_logo_sub = pygame.font.Font(None, 16)
font_year = pygame.font.Font(None, 22)

shutterButton = Button(17, pull_up=False)

class BotMode(Enum):
    FACE = 1
    CAMERA = 2

botMode = BotMode.CAMERA

class Expression(Enum):
    AWAKE = 1
    PROCESSING = 2
    PRINTGOING = 3

photoFileName = ""
captureSoundSeq = 1
printSoundSeq = 1

shutterSound = pygame.mixer.Sound('Sounds/shutter.wav')
shutterSound.set_volume(0.7)

printBig  = pygame.mixer.Sound('Sounds/Printing/bigPoopPrint.wav');  printBig.set_volume(1.0)
printDot  = pygame.mixer.Sound('Sounds/Printing/DotMatPrint.wav');   printDot.set_volume(1.0)
printKon  = pygame.mixer.Sound('Sounds/Printing/KonataPrint.wav');   printKon.set_volume(1.0)
printPoop = pygame.mixer.Sound('Sounds/Printing/PoopPrint.wav');     printPoop.set_volume(1.0)

sdInit = pygame.mixer.Sound('Sounds/SelfDestruct/SD_initiated.wav'); sdInit.set_volume(1.0)
sdConf = pygame.mixer.Sound('Sounds/SelfDestruct/SD_confirmed.wav'); sdConf.set_volume(1.0)
sdBegin = pygame.mixer.Sound('Sounds/SelfDestruct/SD_begin.wav');    sdBegin.set_volume(1.0)


###############################################################
#
# DISPLAY HELPERS
#
###############################################################

def draw_afeka_design(cta_he="לחץ לצילום", cta_en="Press button to start"):
    display.fill((10, 10, 10))

    GREEN = (0, 200, 83)
    WHITE = (255, 255, 255)

    # ── Draw diagonal green stripes ──
    stripe_pts_1 = [(0, 190), (900, 190), (900, 218), (0, 218)]
    pygame.draw.polygon(display, GREEN, stripe_pts_1)

    stripe_pts_3 = [(W, H-210), (W-900, H-210), (W-900, H-210+28), (W, H-210+28)]
    pygame.draw.polygon(display, GREEN, stripe_pts_3)

    # ── Afeka K-mark logo (top-left) ──
    logo_x, logo_y = 72, 56
    pygame.draw.rect(display, GREEN, (logo_x, logo_y, 16, 54), border_radius=8)
    pygame.draw.rect(display, GREEN, (logo_x + 20, logo_y, 16, 36), border_radius=8)
    pygame.draw.rect(display, GREEN, (logo_x + 20, logo_y + 36, 16, 36), border_radius=8)

    logo_name = font_logo_name.render("אפקה", True, WHITE)
    display.blit(logo_name, (logo_x + 50, logo_y - 8))

    logo_sub = font_logo_sub.render("המכללה האקדמית להנדסה בתל אביב", True, (128, 128, 128))
    display.blit(logo_sub, (logo_x + 50, logo_y + 48))

    # ── Film perforations (top & bottom) ──
    hole_width, hole_height, hole_gap = 32, 28, 50
    for i in range(0, W, hole_gap):
        pygame.draw.rect(display, GREEN, (i, 0, hole_width, hole_height), 2, border_radius=4)
        pygame.draw.rect(display, GREEN, (i, H - hole_height, hole_width, hole_height), 2, border_radius=4)

    # ── Center stage: PHOTO BOOTH ──
    photo_txt = font_photo_booth.render("PHOTO", True, WHITE)
    photo_rect = photo_txt.get_rect(center=(W // 2, H // 2 - 80))

    booth_txt = font_photo_booth.render("BOOTH", True, WHITE)
    booth_rect = booth_txt.get_rect(center=(W // 2, H // 2 + 80))

    pygame.draw.rect(display, GREEN, (W // 2 - 450, booth_rect.centery - 8, 900, 20))

    display.blit(photo_txt, photo_rect)
    display.blit(booth_txt, booth_rect)

    # ── CTA text (Hebrew + English) ──
    cta_he_txt = font_cta_he.render(cta_he, True, GREEN)
    display.blit(cta_he_txt, cta_he_txt.get_rect(center=(W // 2, H // 2 + 200)))

    cta_en_txt = font_cta_en.render(cta_en, True, (128, 128, 128))
    display.blit(cta_en_txt, cta_en_txt.get_rect(center=(W // 2, H // 2 + 260)))

    # ── Year tag (bottom-left) ──
    year_txt = font_year.render("AFEKA · 2026", True, (64, 64, 64))
    display.blit(year_txt, (72, H - 68))

    # ── Scanlines overlay ──
    for y in range(0, H, 4):
        pygame.draw.line(display, (0, 0, 0), (0, y + 3), (W, y + 3), 1)
        pygame.draw.line(display, (0, 0, 0), (0, y + 4), (W, y + 4), 1)

    pygame.display.flip()


def draw_screen(title, subtitle="", bg=(0, 0, 0), title_color=(255, 255, 255), sub_color=(180, 180, 180)):
    display.fill(bg)
    t = font_title.render(title, True, title_color)
    display.blit(t, t.get_rect(center=(W // 2, H // 2 - 40)))
    if subtitle:
        s = font_sub.render(subtitle, True, sub_color)
        display.blit(s, s.get_rect(center=(W // 2, H // 2 + 80)))
    pygame.display.flip()


def draw_countdown(n):
    display.fill((0, 0, 0))
    num = font_title.render(str(n), True, (255, 220, 0))
    display.blit(num, num.get_rect(center=(W // 2, H // 2)))
    pygame.display.flip()


###############################################################
#
# CAMERA CAPTURE
#
###############################################################

def captureImage():
    global captureSoundSeq

    if captureSoundSeq == 1: sdInit.play()
    elif captureSoundSeq == 2: sdConf.play()
    elif captureSoundSeq == 3: sdBegin.play()
    captureSoundSeq = captureSoundSeq + 1
    if captureSoundSeq > 3:
        captureSoundSeq = 1

    picam2 = Picamera2()
    config = picam2.create_preview_configuration(main={"size": (800, 480), "format": "RGB888"})
    picam2.configure(config)
    picam2.start()
    sleep(0.5)

    draw_afeka_design(cta_he="לחץ לצילום", cta_en="Press button to capture")

    capture = True
    while capture:
        frame = picam2.capture_array()
        # picamera2 returns (height, width, channels), pygame needs (width, height, channels)
        surface = pygame.surfarray.make_surface(frame.swapaxes(0, 1))
        display.blit(surface, (0, 0))
        pygame.display.flip()

        if shutterButton.is_pressed:
            # Countdown 3-2-1
            picam2.stop()
            for i in [3, 2, 1]:
                draw_countdown(i)
                sleep(1)

            # Capture still
            picam2.capture_file("CapturedImages/" + photoFileName)
            picam2.close()

            shutterSound.play()
            display.fill((255, 255, 255))
            pygame.display.flip()
            sleep(0.3)
            capture = False

        for event in pygame.event.get():
            if event.type == QUIT:
                pygame.quit()
                capture = False
            if event.type == KEYDOWN and event.key == K_ESCAPE:
                pygame.quit()
                capture = False

    return


###############################################################
#
# IMAGE PROCESSING
#
###############################################################

def processImage():
    draw_screen("Processing...", bg=(20, 20, 20))

    photo = Image.open("CapturedImages/" + photoFileName)
    photo = photo.resize((512, 330))

    combinedImage = Image.new('RGB', (512, 330))
    enh = ImageEnhance.Brightness(photo)
    photo = enh.enhance(2.1)
    photo = photo.transpose(Image.FLIP_LEFT_RIGHT)
    combinedImage.paste(photo, (0, 0))
    combinedImage.save("ProcessedImages/Print" + photoFileName)


###############################################################
#
# PRINTING
#
###############################################################

def printSelfie():
    global printSoundSeq

    if printSoundSeq == 1:   printBig.play()
    elif printSoundSeq == 2: printDot.play()
    elif printSoundSeq == 3: printPoop.play()
    elif printSoundSeq == 4: printKon.play()
    printSoundSeq = printSoundSeq + 1
    if printSoundSeq > 4:
        printSoundSeq = 1

    imageToPrint = Image.open("ProcessedImages/Print" + photoFileName)
    imageToPrint = imageToPrint.transpose(Image.ROTATE_180)
    imageToPrint.save("PrintingTemp/printthis.jpg")
    subprocess.run(['lp', '-d', 'Canon_TS5353', 'PrintingTemp/printthis.jpg'])

    draw_screen("Printing...", "Please wait", bg=(0, 30, 60))
    sleep(13)


###############################################################
#
# MAIN LOOP
#
###############################################################

appRunning = True

while appRunning:
    try:
        draw_afeka_design()

        # Wait for button press
        shutterButton.wait_for_press()
        sleep(0.05)  # debounce

        photoFileName = "Selfie_" + datetime.now(timezone.utc).strftime('%Y_%m_%d_%H-%M-%S-%f')[:-3] + ".jpg"

        captureImage()
        processImage()
        printSelfie()

        draw_screen("Done!", "Photo sent to printer", bg=(0, 60, 0))
        sleep(3)

        # Wait for button to be released before next cycle
        shutterButton.wait_for_release()

    except KeyboardInterrupt:
        pygame.quit()
        break
