from machine import Pin,I2C
import uasyncio as asyncio
import framebuf
from global_vars import state
from menu import MAIN_MENU,LIVE_DATA_MENU,SETTINGS_MENU,BRIGHTNESS_LEVELS
from sh1106 import SH1106_I2C

W=128; H=64
i2c=I2C(1,sda=Pin(2),scl=Pin(3),freq=400000)
oled=SH1106_I2C(W,H,i2c,addr=0x3C)
BRIGHTNESS_VALUES=[40,128,255]

def set_brightness(i):
    i=max(0,min(i,len(BRIGHTNESS_VALUES)-1))
    oled.write_cmd(0x81); oled.write_cmd(BRIGHTNESS_VALUES[i])

def centered(text,y):
    oled.text(text,max(0,(W-len(text)*8)//2),y,1)

def scaled(text,y,scale=2):
    width=len(text)*8*scale
    if width>W: return centered(text,y)
    sx=(W-width)//2
    for n,ch in enumerate(text):
        b=bytearray(8); fb=framebuf.FrameBuffer(b,8,8,framebuf.MONO_VLSB)
        fb.fill(0); fb.text(ch,0,0,1)
        for py in range(8):
            for px in range(8):
                if fb.pixel(px,py):
                    oled.fill_rect(sx+n*8*scale+px*scale,y+py*scale,scale,scale,1)

def indicators(selected,count):
    margin=2; spacing=2
    avail=W-margin*2-spacing*(count-1); bw=avail//count; extra=avail-bw*count; x=margin
    for i in range(count):
        w=bw+(extra if i==count-1 else 0)
        oled.fill_rect(x,2,w,4 if i==selected else 2,1); x+=w+spacing

def draw_main():
    indicators(state.menu_index,len(MAIN_MENU)); scaled(MAIN_MENU[state.menu_index],28,2)

def draw_live():
    indicators(state.live_data_index,len(LIVE_DATA_MENU))
    p=LIVE_DATA_MENU[state.live_data_index]; centered(p,16)
    vals={"Oil pressure":"{:.2f} bar".format(state.oil_pressure),"Oil temperature":"{:.1f} C".format(state.oil_temperature),"AFR":"{:.1f}".format(state.afr),"RPM":"{} rpm".format(int(state.rpm)),"Battery voltage":"{:.2f} V".format(state.battery_voltage)}
    scaled(vals.get(p,"--"),34,2)

def draw_settings():
    indicators(state.settings_index,len(SETTINGS_MENU))
    s=SETTINGS_MENU[state.settings_index]
    if s=="Turn Off": scaled("Turn Off",27,2)
    elif s=="K-Line":
        centered("K-Line",18); scaled("ON" if state.kline_enabled else "OFF",36,2)
    elif s=="Brightness":
        centered("Brightness",18); scaled(BRIGHTNESS_LEVELS[state.brightness_index],36,2)

def draw_boot():
    oled.fill(0); scaled("E46",18,3); centered("OLED DISPLAY",48); oled.show()

async def display_task():
    set_brightness(state.brightness_index)
    while True:
        if state.display_off:
            oled.fill(0); oled.show(); await asyncio.sleep_ms(100); continue
        if state.boot_screen:
            draw_boot(); await asyncio.sleep(3); state.boot_screen=False; state.input_locked=True; continue
        oled.fill(0)
        if state.current_menu=="MAIN": draw_main()
        elif state.current_menu=="LIVE_DATA": draw_live()
        elif state.current_menu=="SETTINGS": draw_settings()
        oled.show(); await asyncio.sleep_ms(50)
