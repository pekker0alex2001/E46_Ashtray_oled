from machine import Pin, ADC
import uasyncio as asyncio
from global_variables import state

class get_average:
    def __init__(self, size=10):
        self.size = size
        self.history = [0] * size
        self.total = 0
    
    def get_new_average(self, new_value):
        #Shift data to make place for the new value
        for x in range(self.size-1):
            self.history[x+1] = self.history[x]
        
        #Save new value
        self.history[0] = new_value
        
        #Calculate new total value
        self.total = 0
        for x in range(self.size):
            self.total += self.history[x]
        
        # Calculate and return the new average
        return (self.total / self.size) *3.3 /65535
        
oilPressure_Pin = ADC(Pin(26))
batteryVolatage_Pin = ADC(Pin(27))

oilPressure = get_average(size=10)
batteryVoltage = get_average(size=10)

def map_variable(value, in_min, in_max, out_min, out_max):
    return (value - in_min) * (out_max - out_min) / (in_max - in_min) + out_min

async def data_Handler():
    while True:
        # Update adc values
        state.oil_pressure = map_variable(oilPressure.get_new_average(oilPressure_Pin.read_u16()), 0, 3.3, 0.5, 10.3421)
        state.Battery_voltage = map_variable(batteryVoltage.get_new_average(batteryVolatage_Pin.read_u16()), 0, 3.3, 0, 17)

        await asyncio.sleep_ms(100)
        