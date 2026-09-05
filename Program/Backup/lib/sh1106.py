import framebuf

SET_CONTRAST = 0x81
SET_NORM_INV = 0xA6
SET_DISP = 0xAE


class SH1106(framebuf.FrameBuffer):

    def __init__(self, width, height, external_vcc=False):
        self.width = width
        self.height = height
        self.external_vcc = external_vcc
        self.pages = self.height // 8

        self.buffer = bytearray(self.pages * self.width)

        super().__init__(
            self.buffer,
            self.width,
            self.height,
            framebuf.MONO_VLSB
        )

    def init_display(self):
        for cmd in (
            SET_DISP | 0x00,       # display off
            0xD5, 0x80,            # clock divide
            0xA8, self.height - 1, # multiplex
            0xD3, 0x00,            # display offset
            0x40,                  # start line
            0xAD, 0x8B,            # DC-DC control
            0xA1,                  # segment remap
            0xC8,                  # COM scan direction
            0xDA, 0x12,            # COM pins
            SET_CONTRAST, 0x80,
            0xD9, 0x22,
            0xDB, 0x35,
            0xA4,                  # display RAM
            SET_NORM_INV,
            SET_DISP | 0x01        # display on
        ):
            self.write_cmd(cmd)

        self.fill(0)
        self.show()

    def poweroff(self):
        self.write_cmd(SET_DISP | 0x00)

    def poweron(self):
        self.write_cmd(SET_DISP | 0x01)

    def contrast(self, contrast):
        self.write_cmd(SET_CONTRAST)
        self.write_cmd(contrast)

    def invert(self, invert):
        self.write_cmd(SET_NORM_INV | (invert & 1))


class SH1106_I2C(SH1106):

    def __init__(self, width, height, i2c, addr=0x3C):
        self.i2c = i2c
        self.addr = addr
        self.temp = bytearray(2)

        super().__init__(width, height)

        self.init_display()

    def write_cmd(self, cmd):
        self.temp[0] = 0x80
        self.temp[1] = cmd
        self.i2c.writeto(self.addr, self.temp)

    def show(self):
        for page in range(self.pages):

            # SH1106 has 132 columns internally.
            # 128 pixel display is offset by 2 columns.
            column = 2

            self.write_cmd(0xB0 + page)
            self.write_cmd(0x00 + (column & 0x0F))
            self.write_cmd(0x10 + ((column >> 4) & 0x0F))

            start = page * self.width
            end = start + self.width

            self.i2c.writeto(
                self.addr,
                b'\x40' + self.buffer[start:end]
            )