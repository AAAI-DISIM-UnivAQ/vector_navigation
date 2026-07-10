from typing import List
import numpy as np


class Perceptions: 
    def __init__(self):
        self._ema = []
        self._median = []
        self.MAX_RANGE = 0.30  
        self.MIN_RANGE = 0.05
        self.ALPHA = 0.4  # Higher value means more reactive (less lag)

    def clamp(self, distances):
        # Create a copy of the input array to avoid changing original reference data
        distances = np.array(distances, copy=True)
        
        for idx, distance in enumerate(distances):
            # If sensor returns 0.0, treat it as open path up to maximum range boundary
            if distance == 0.0:
                distances[idx] = self.MAX_RANGE
            # If distance drops below safety range threshold, clamp to safe minimum
            elif distance < self.MIN_RANGE:
                print("tara")
                distances[idx] = self.MIN_RANGE        
        return distances        
         
    def median3(self, current, prev, prev_2):
        # Quick computation of the median for three values without full sorting overhead
        return (
            current
            + prev
            + prev_2
            - min(current, prev, prev_2)
            - max(current, prev, prev_2)
        )

    def ema_filter(self, distances):
        # Initialize internal histories if running for the very first execution frame
        if not self._median:
            self._median = [[d, d, d] for d in distances]
            self._ema = [d for d in distances]
        
        # Append current reading and drop oldest step to keep window size at exactly 3
        for i, d in enumerate(distances):
            self._median[i].append(d)
            self._median[i].pop(0)
        
        # FIX: Compute EMA directly from median tracking window to avoid double smoothing issues
        for i in range(len(self._median)):
            m = self.median3(self._median[i][2], self._median[i][1], self._median[i][0])
            if self._ema:  # Fallback for dynamic array handling updates
                self._ema[i] = self.ALPHA * m + (1 - self.ALPHA) * self._ema[i]
            else:
                self._ema[i] = m
        
        return np.array(self._ema)