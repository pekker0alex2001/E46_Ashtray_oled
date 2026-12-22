from machine import Pin, ADC
import uasyncio as asyncio
from global_variables import state
   
import math_lib
from debug_log import add_log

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
        return (self.total / self.size)
        
oilPressure_Pin = ADC(Pin(27))
AFR_Pin = ADC(Pin(26))

oilPressure = get_average(size=10)
AFR = get_average(size=2)

async def adc_handler():
    add_log("ADC sampling started", "adc")
    while not state.sleep_requested:
        # Update adc values
        #print(oilPressure_Pin.read_u16())

        # 0.5V on oil pressure input = adc value: 7003.162162
        # 4.5V on oil pressure input = adc value: 51942.37838

        l_oilPressure = math_lib.map(oilPressure.get_new_average(oilPressure_Pin.read_u16()), 7003.162162, 51942.37838, 0.5, 10.3421)
        if (l_oilPressure <= 0.55):
            state.oil_pressure = 0.0
        else:
            state.oil_pressure = l_oilPressure


        #print(AFR_Pin.read_u16())

        # 0.0V on wideband input = adc value: 1418
        # 5.0V on wideband input = adc value: 57000

        state.afr = math_lib.map(AFR.get_new_average(AFR_Pin.read_u16()), 1418, 57000, 10, 20)
        state.lambda_value = state.afr / 14.700
        
        await asyncio.sleep_ms(100)
        
