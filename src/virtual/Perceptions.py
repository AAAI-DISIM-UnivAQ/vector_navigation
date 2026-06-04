
from typing import List
import numpy as np



class Perceptions: 
    def __init__(self):
        self._ema = []
        self._median = []
        self.MAX_RANGE = 0.30  
        self.MIN_RANGE = 0.05
        self.ALPHA = 0.4  # ↑ Più reattivo (meno lag)

    def clamp(self, distances):
        distances = np.array(distances, copy=True)
        #print(distances)
        c = 0
        for distance in distances:
            if distance == 0.0 :
                c+=1
                        
        if c == len(distances):
            return  [0.0,0.0,0.0,self.MAX_RANGE,0.0,0.0,0.0]
            
        for idx,distance in enumerate(distances):
            if distance == 0.0:
                distances[idx] = self.MAX_RANGE
            elif distance < self.MIN_RANGE :
                distances[idx] = self.MIN_RANGE        
        return distances        
         
        
    
    def median3(self, current, prev, prev_2):
        return (
            current
            + prev
            + prev_2
            - min(current, prev, prev_2)
            - max(current, prev, prev_2)
        )


    def ema_filter(self, distances):
        if not self._median:
            self._median = [[d, d, d] for d in distances]
            self._ema = [d for d in distances]
        
        for i, d in enumerate(distances):
            self._median[i].append(d)
            self._median[i].pop(0)
        
        # FIX: EMA diretta su mediana, no double-smoothing
        for i in range(len(self._median)):
            m = self.median3(self._median[i][2], self._median[i][1], self._median[i][0])
            if self._ema:  # Fix init
                self._ema[i] = self.ALPHA * m + (1 - self.ALPHA) * self._ema[i]
            else:
                self._ema[i] = m
        
        return np.array(self._ema)
