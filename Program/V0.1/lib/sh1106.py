import framebuf
class SH1106(framebuf.FrameBuffer):
    def __init__(self,width,height,external_vcc=False):
        self.width=width; self.height=height; self.pages=height//8
        self.buffer=bytearray(self.pages*width)
        super().__init__(self.buffer,width,height,framebuf.MONO_VLSB)
        self.init_display()
    def init_display(self):
        for c in (0xAE,0xD5,0x80,0xA8,self.height-1,0xD3,0,0x40,0xAD,0x8B,0xA1,0xC8,0xDA,0x12,0x81,0x80,0xD9,0xF1,0xDB,0x35,0xA6,0xA4,0xAF): self.write_cmd(c)
        self.fill(0); self.show()
    def poweroff(self): self.write_cmd(0xAE)
    def poweron(self): self.write_cmd(0xAF)
    def contrast(self,v): self.write_cmd(0x81); self.write_cmd(v)
class SH1106_I2C(SH1106):
    def __init__(self,width,height,i2c,addr=0x3C,external_vcc=False):
        self.i2c=i2c; self.addr=addr; self.temp=bytearray(2)
        super().__init__(width,height,external_vcc)
    def write_cmd(self,c):
        self.temp[0]=0x80; self.temp[1]=c; self.i2c.writeto(self.addr,self.temp)
    def show(self):
        for p in range(self.pages):
            self.write_cmd(0xB0|p); self.write_cmd(0x02); self.write_cmd(0x10)
            d=self.buffer[p*self.width:(p+1)*self.width]
            self.i2c.writeto(self.addr,b"\x40"+d)

